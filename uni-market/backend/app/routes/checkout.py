import os
import logging

logger = logging.getLogger(__name__)
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import razorpay
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from firebase_admin import firestore
from app.firebase_admin_config import db
from app.services.auth_service import verify_student

router = APIRouter(prefix='/checkout', tags=['Test checkout'])

def client():
    key = os.getenv('RAZORPAY_KEY_ID', '')
    secret = os.getenv('RAZORPAY_KEY_SECRET', '')
    if not key.startswith('rzp_test_') or not secret:
        raise HTTPException(503, 'Test gateway not configured.')
    return razorpay.Client(auth=(key, secret))

def refs(pid):
    return db.collection('products').document(pid), db.collection('checkoutSessions').document(pid)

def public(s):
    return {'state': s['state'], 'orderId': s.get('gatewayOrder'), 'amount': s['amount'], 'expiresAt': s['expiresAt'].isoformat(), 'key': os.environ['RAZORPAY_KEY_ID']}

class Start(BaseModel):
    at_locker: bool

class Proof(BaseModel):
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str

@router.post('/{pid}/start')
def start(pid: str, body: Start, student: dict = Depends(verify_student)):
    gateway = client()
    uid = student['uid']
    now = datetime.now(timezone.utc)
    local = now.astimezone(ZoneInfo('Asia/Kolkata'))
    if not body.at_locker or not (8 <= local.hour < 18):
        raise HTTPException(
            400,
            'Confirm locker presence during 8 AM–6 PM IST.'
        )
    p, s = refs(pid)
    @firestore.transactional
    def reserve(tx):
        product = p.get(transaction=tx).to_dict() or {}
        prior = s.get(transaction=tx).to_dict() or {}
        if product.get('sellerId') == uid:
            raise HTTPException(403, 'Cannot buy your own listing.')
        if product.get('verificationStatus') != 'APPROVED':
            raise HTTPException(409, 'Listing is not approved.')
        if product.get('availabilityStatus') == 'PAYMENT_PENDING' and prior.get('buyerId') == uid:
            return prior, False
        if product.get('availabilityStatus') != 'AVAILABLE' or (prior and prior.get('state') != 'CLOSED'):
            raise HTTPException(409, 'Product unavailable.')
        price = product.get('price')
        if type(price) is not int or price <= 0:
            raise HTTPException(400, 'Invalid price.')
        data = {'buyerId': uid, 'sellerId': product['sellerId'], 'productId': pid, 'productName': product['name'], 'amount': price * 100, 'state': 'CREATING', 'expiresAt': now + timedelta(minutes=10), 'receipt': db.collection('orders').document().id}
        tx.set(s, data)
        tx.update(p, {'availabilityStatus': 'PAYMENT_PENDING'})
        return data, True
    data, fresh = reserve(db.transaction())
    if fresh:
        try:
            order = gateway.order.create({'amount': data['amount'], 'currency': 'INR', 'receipt': data['receipt']})
            s.update({'gatewayOrder': order['id'], 'state': 'OPEN'})
            data.update(gatewayOrder=order['id'], state='OPEN')
        except Exception as exc:
            logger.error(
                "Razorpay order creation failed: %s; receipt=%s",
                type(exc).__name__,
                data["receipt"]
            )

            raise HTTPException(
                503,
                "Order creation uncertain; lock retained for administrator reconciliation."
            ) from exc
    if data['state'] != 'OPEN' or datetime.now(timezone.utc) >= data['expiresAt']:
        raise HTTPException(409, 'Checkout unavailable or expired; check payment status.')
    return public(data)

def owned(pid, uid):
    p, s = refs(pid)
    data = s.get().to_dict() or {}
    if data.get('buyerId') != uid:
        raise HTTPException(404, 'No checkout for this account.')
    return p, s, data

def finalize(p, s, data, payment):
    if payment.get('order_id') != data.get('gatewayOrder') or payment.get('amount') != data['amount'] or payment.get('currency') != 'INR' or payment.get('status') != 'captured':
        raise HTTPException(409, 'Payment not confirmed as captured.')
    payment_id = payment['id']
    @firestore.transactional
    def commit(tx):
        current = s.get(transaction=tx).to_dict() or {}
        product = p.get(transaction=tx).to_dict() or {}
        if current.get('state') == 'PAID' and current.get('paymentId') == payment_id:
            return
        if current.get('gatewayOrder') != data['gatewayOrder'] or current.get('state') != 'OPEN' or product.get('availabilityStatus') != 'PAYMENT_PENDING':
            raise HTTPException(409, 'Payment needs administrator reconciliation.')
        tx.set(db.collection('orders').document(data['receipt']), {'buyerId': data['buyerId'], 'sellerId': data['sellerId'], 'productId': data['productId'], 'productName': data['productName'], 'amount': data['amount'], 'currency': 'INR', 'status': 'PAID', 'paymentId': payment_id, 'createdAt': firestore.SERVER_TIMESTAMP})
        tx.set(db.collection('payments').document(payment_id), {'orderId': data['receipt'], 'gatewayOrder': data['gatewayOrder'], 'amount': data['amount'], 'status': 'captured', 'testMode': True})
        tx.update(s, {'state': 'PAID', 'paymentId': payment_id})
        tx.update(p, {'availabilityStatus': 'SOLD'})
    commit(db.transaction())
    return {'state': 'PAID'}

@router.post('/{pid}/verify')
def verify(pid: str, proof: Proof, student: dict = Depends(verify_student)):
    p, s, data = owned(pid, student['uid'])
    gateway = client()
    if proof.razorpay_order_id != data.get('gatewayOrder'):
        raise HTTPException(400, 'Order mismatch.')
    try:
        gateway.utility.verify_payment_signature(proof.model_dump())
        payment = gateway.payment.fetch(proof.razorpay_payment_id)
    except Exception:
        raise HTTPException(400, 'Payment verification failed; check status again.')
    return finalize(p, s, data, payment)

@router.get('/{pid}/status')
def status(pid: str, student: dict = Depends(verify_student)):
    gateway = client()
    p, s, data = owned(pid, student['uid'])
    if data['state'] == 'PAID':
        return {'state': 'PAID'}
    if not data.get('gatewayOrder'):
        return {'state': 'REVIEW_REQUIRED'}
    try:
        payments = gateway.order.payments(data['gatewayOrder']).get('items', [])
    except Exception as exc:
        logger.error(
            "Razorpay order initialization failed: %s; receipt=%s",
            type(exc).__name__,
            data["receipt"]
        )
        raise HTTPException(
            503,
            "Order creation failed. Checkout requires reconciliation."
        ) from exc
    for payment in payments:
        if payment.get('status') == 'captured':
            return finalize(p, s, data, payment)
    if datetime.now(timezone.utc) >= data['expiresAt']:
        return {'state': 'REVIEW_REQUIRED'}
    return public(data)
