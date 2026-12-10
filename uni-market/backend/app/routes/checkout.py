import os
import logging

logger = logging.getLogger(__name__)
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import razorpay
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from firebase_admin import firestore
from app.firebase_admin_config import db
from app.services.auth_service import verify_student
from app.services.audit_service import build_audit_record
from app.environment import PAYMENTS_ENABLED
from app.hardware_config import HARDWARE_INTEGRATION_ENABLED
from app.services.locker_payment_service import (
    validate_inspection,
    mark_payment_pending,
    validate_payment_allocation,
    mark_paid_awaiting_collection,
)
router = APIRouter(prefix='/checkout', tags=['Test checkout'])

def client():
    if not PAYMENTS_ENABLED:
        raise HTTPException(
            503,
            "Payments are disabled in this environment."
        )

    key = os.getenv("RAZORPAY_KEY_ID", "")
    secret = os.getenv("RAZORPAY_KEY_SECRET", "")

    if not key.startswith("rzp_test_") or not secret:
        raise HTTPException(
            503,
            "Test gateway not configured."
        )

    return razorpay.Client(auth=(key, secret))

def refs(pid):
    return db.collection('products').document(pid), db.collection('checkoutSessions').document(pid)

def public(s):

    now = datetime.now(timezone.utc)

    remaining = max(
        0,
        int((s["expiresAt"] - now).total_seconds())
    )

    return {
        "state": s["state"],
        "orderId": s.get("gatewayOrder"),
        "amount": s["amount"],
        "expiresAt": s["expiresAt"].isoformat(),
        "serverTime": now.isoformat(),
        "remainingSeconds": remaining,
        "expired": remaining == 0,
        "key": os.environ["RAZORPAY_KEY_ID"]
    }

class Start(BaseModel):
    at_locker: bool = Field(strict=True)
    inspection_id: str | None = Field(
        default=None,
        min_length=1,
        max_length=128,
        pattern=r"^[A-Za-z0-9_-]+$",
    )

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
            if (
                HARDWARE_INTEGRATION_ENABLED
                or prior.get("lockerRequired")
                or product.get("lockerId")
            ):
                if (
                    prior.get("lockerRequired") is not True
                    or not body.inspection_id
                    or prior.get("inspectionId") != body.inspection_id
                ):
                    raise HTTPException(
                        409, "Inspection allocation mismatch."
                    )

                validate_payment_allocation(
                    tx, prior, product
                )

            return prior, False
        if product.get('availabilityStatus') != 'AVAILABLE' or (prior and prior.get('state') != 'CLOSED'):
            raise HTTPException(409, 'Product unavailable.')
        price = product.get('price')
        if type(price) is not int or price <= 0:
            raise HTTPException(400, 'Invalid price.')
        data = {'buyerId': uid, 'sellerId': product['sellerId'], 'productId': pid, 'productName': product['name'], 'amount': price * 100, 'state': 'CREATING', 'expiresAt': now + timedelta(minutes=15), 'receipt': db.collection('orders').document().id}
        locker_required = (
            HARDWARE_INTEGRATION_ENABLED
            or bool(product.get("lockerId"))
        )

        locker_ref = None

        if locker_required:
            locker_ref = validate_inspection(
                tx,
                pid,
                product,
                uid,
                body.inspection_id,
            )

            data.update({
                "lockerRequired": True,
                "inspectionId": body.inspection_id,
                "lockerId": product["lockerId"],
            })
        else:
            data["lockerRequired"] = False

        tx.set(s, data)

        if locker_required:
            mark_payment_pending(
                tx,
                locker_ref,
                p,
                data["receipt"],
            )
        else:
            tx.update(
                p,
                {"availabilityStatus": "PAYMENT_PENDING"}
            )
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
    if (
        data['state'] != 'OPEN'
        or datetime.now(timezone.utc) >= data['expiresAt']
    ):
        raise HTTPException(
            409,
            'Checkout unavailable or expired; check payment status.'
        )

    # Check existing payment attempts before resuming
    if not fresh:

        try:

            payments = gateway.order.payments(
                data['gatewayOrder']
            ).get('items', [])

        except Exception as exc:

            raise HTTPException(
                503,
                'Unable to verify existing payment status. '
                'Please try checking payment status again.'
            ) from exc

        if any(
            payment.get('status') != 'failed'
            for payment in payments
        ):

            raise HTTPException(
                409,
                'An existing payment requires confirmation. '
                'Please check your payment status.'
            )

    # Recheck expiry after contacting the gateway
    result = public(data)

    if result['expired']:

        raise HTTPException(
            409,
            'Checkout has expired.'
        )

    return result

def owned(pid, uid):
    p, s = refs(pid)
    data = s.get().to_dict() or {}
    if data.get('buyerId') != uid:
        raise HTTPException(404, 'No checkout for this account.')
    return p, s, data

def finalize(
    p,
    s,
    data,
    payment,
    *,
    actor_type="SYSTEM",
    actor_id=None,
    audit_action="PAYMENT_FINALIZED"
):

    if (
        payment.get("order_id") != data.get("gatewayOrder")
        or payment.get("amount") != data["amount"]
        or payment.get("currency") != "INR"
        or payment.get("status") != "captured"
    ):
        raise HTTPException(
            409,
            "Payment not confirmed as captured."
        )

    payment_id = payment["id"]

    audit_ref = db.collection(
        "auditLogs"
    ).document()

    @firestore.transactional
    def commit(tx):

        current = s.get(
            transaction=tx
        ).to_dict() or {}

        product = p.get(
            transaction=tx
        ).to_dict() or {}

        # Prevent duplicate payment records and audit logs

        if (
            current.get("state") == "PAID"
            and current.get("paymentId") == payment_id
        ):
            return False

        if (
            current.get("gatewayOrder") != data["gatewayOrder"]
            or current.get("receipt") != data["receipt"]
            or current.get("state") != "OPEN"
            or product.get("availabilityStatus") != "PAYMENT_PENDING"
        ):
            raise HTTPException(
                409,
                "Payment needs administrator reconciliation."
            )

        for field in (
            "buyerId",
            "sellerId",
            "productId",
            "amount",
            "inspectionId",
            "lockerRequired",
            "lockerId",
        ):
            if current.get(field) != data.get(field):
                raise HTTPException(
                    409, "Checkout allocation changed."
                )

        locker_required = (
            HARDWARE_INTEGRATION_ENABLED
            or current.get("lockerRequired") is True
            or bool(product.get("lockerId"))
        )

        locker_ref = None

        if locker_required:
            if (
                current.get("lockerRequired") is not True
                or not current.get("inspectionId")
            ):
                raise HTTPException(
                    409,
                    "Locker payment requires reconciliation."
                )

            locker_ref = validate_payment_allocation(
                tx, current, product
            )

        # Create order record

        tx.set(
            db.collection("orders").document(data["receipt"]),
            {
                "buyerId": data["buyerId"],
                "sellerId": data["sellerId"],
                "productId": data["productId"],
                "productName": data["productName"],
                "amount": data["amount"],
                "currency": "INR",
                "status": "PAID",
                "paymentId": payment_id,
                "createdAt": firestore.SERVER_TIMESTAMP
            }
        )

        # Create payment record

        tx.set(
            db.collection("payments").document(payment_id),
            {
                "orderId": data["receipt"],
                "gatewayOrder": data["gatewayOrder"],
                "amount": data["amount"],
                "status": "captured",
                "testMode": True
            }
        )

        # Update checkout session

        tx.update(s, {
            "state": "PAID",
            "paymentId": payment_id
        })

        # Mark product as sold and authorize collection

        if locker_required:
            mark_paid_awaiting_collection(
                tx,
                locker_ref,
                p,
                payment_id,
            )
        else:
            tx.update(p, {
                "availabilityStatus": "SOLD"
            })

        # Build audit record

        audit_record = build_audit_record(
            action=audit_action,
            actor_type=actor_type,
            actor_id=actor_id,
            outcome="SUCCESS",
            product_id=data["productId"],
            product_name=data["productName"],
            checkout_id=data["receipt"],
            message="Captured Razorpay payment finalized successfully."
        )

        audit_record.update({
            "paymentId": payment_id,
            "gatewayOrder": data["gatewayOrder"],
            "amount": data["amount"],
            "currency": "INR",
            "testMode": True
        })

        # Save audit record within the same transaction

        tx.set(audit_ref, audit_record)

        return True

    commit(db.transaction())

    return {"state": "PAID"}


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
def status(
    pid: str,
    student: dict = Depends(verify_student)
):

    p, s, data = owned(pid, student['uid'])

    if data['state'] == 'PAID':
        return {
            'state': 'PAID',
            'canRetry': False
        }

    if data['state'] == 'CLOSED':
        return {
            'state': 'CLOSED',
            'canRetry': False
        }

    expires_at = data.get('expiresAt')

    if not expires_at:
        return {
            'state': 'REVIEW_REQUIRED',
            'canRetry': False
        }

    if not data.get('gatewayOrder'):
        return {
            'state': 'REVIEW_REQUIRED',
            'reason': 'MISSING_GATEWAY_ORDER',
            'expiresAt': expires_at.isoformat(),
            'canRetry': False
        }

    gateway = client()

    try:

        payments = gateway.order.payments(
            data['gatewayOrder']
        ).get('items', [])

    except Exception as exc:

        logger.error(
            "Payment status check failed: %s; receipt=%s",
            type(exc).__name__,
            data.get("receipt")
        )

        raise HTTPException(
            503,
            "Payment status temporarily unavailable. "
            "Reservation remains protected."
        ) from exc

    captured = [
        payment for payment in payments
        if payment.get('status') == 'captured'
    ]

    if len(captured) > 1:
        return {
            'state': 'REVIEW_REQUIRED',
            'reason': 'MULTIPLE_CAPTURED_PAYMENTS',
            'canRetry': False
        }

    if len(captured) == 1:

        return finalize(
            p,
            s,
            data,
            captured[0]
        )

    result = public(data)

    authorized = any(
        payment.get('status') == 'authorized'
        for payment in payments
    )

    if authorized:

        return {
            **result,
            'state': 'PROCESSING',
            'reason': 'AWAITING_CAPTURE',
            'canRetry': False
        }

    if result['expired']:

        return {
            **result,
            'state': 'REVIEW_REQUIRED',
            'reason': 'CHECKOUT_EXPIRED',
            'canRetry': False
        }

    if data['state'] != 'OPEN':

        return {
            **result,
            'state': 'REVIEW_REQUIRED',
            'canRetry': False
        }

    if payments and all(
        payment.get('status') == 'failed'
        for payment in payments
    ):

        return {
            **result,
            'state': 'OPEN',
            'lastPaymentStatus': 'FAILED',
            'canRetry': True
        }

    if payments:

        return {
            **result,
            'state': 'PROCESSING',
            'reason': 'PAYMENT_PENDING_CONFIRMATION',
            'canRetry': False
        }

    return {
        **result,
        'state': 'OPEN',
        'lastPaymentStatus': 'AWAITING_PAYMENT',
        'canRetry': True
    }
