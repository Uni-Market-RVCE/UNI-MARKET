from fastapi import APIRouter, Depends, HTTPException

from firebase_admin import firestore
from google.cloud.firestore_v1.base_query import FieldFilter

from app.firebase_admin_config import db
from app.services.auth_service import verify_student


router = APIRouter(
    prefix="/transactions",
    tags=["Student Transactions"]
)


# Resolve anonymous usernames

def get_username(uid):

    if not uid:
        return "RVCE Student"

    snapshot = db.collection("users").document(uid).get()

    if not snapshot.exists:
        return "RVCE Student"

    profile = snapshot.to_dict() or {}

    return profile.get("username") or "RVCE Student"


# Return only permitted transaction information

def serialize_order(snapshot, uid):

    data = snapshot.to_dict() or {}

    if uid not in (
        data.get("buyerId"),
        data.get("sellerId")
    ):
        raise HTTPException(
            403,
            "Access to this transaction is not permitted."
        )

    created_at = data.get("createdAt")

    return {
        "id": snapshot.id,
        "productId": data.get("productId"),
        "productName": data.get(
            "productName",
            "Unknown product"
        ),
        "buyerUsername": get_username(
            data.get("buyerId")
        ),
        "sellerUsername": get_username(
            data.get("sellerId")
        ),
        "amount": data.get("amount", 0),
        "currency": data.get("currency", "INR"),
        "status": data.get("status", "UNKNOWN"),
        "paymentId": data.get("paymentId"),
        "createdAt": (
            created_at.isoformat()
            if created_at else None
        ),
        "testMode": True
    }


# Retrieve completed transactions

def get_student_orders(uid, field):

    snapshots = db.collection("orders").where(
        filter=FieldFilter(field, "==", uid)
    ).stream()

    orders = []

    for snapshot in snapshots:

        data = snapshot.to_dict() or {}

        if data.get("status") != "PAID":
            continue

        orders.append(
            serialize_order(snapshot, uid)
        )

    orders.sort(
        key=lambda item: item.get("createdAt") or "",
        reverse=True
    )

    return {
        "total": len(orders),
        "totalAmount": sum(
            order["amount"]
            for order in orders
        ),
        "currency": "INR",
        "testMode": True,
        "orders": orders
    }


# Buyer's purchase history

@router.get("/purchases")
def get_purchases(
    student: dict = Depends(verify_student)
):

    return get_student_orders(
        student["uid"],
        "buyerId"
    )


# Seller's sales history

@router.get("/sales")
def get_sales(
    student: dict = Depends(verify_student)
):

    return get_student_orders(
        student["uid"],
        "sellerId"
    )


# Retrieve an individual payment receipt

@router.get("/receipt/{order_id}")
def get_receipt(
    order_id: str,
    student: dict = Depends(verify_student)
):

    snapshot = db.collection(
        "orders"
    ).document(order_id).get()

    if not snapshot.exists:

        raise HTTPException(
            404,
            "Receipt not found."
        )

    data = snapshot.to_dict() or {}

    uid = student["uid"]

    if uid not in (
        data.get("buyerId"),
        data.get("sellerId")
    ):

        raise HTTPException(
            404,
            "Receipt not found."
        )

    if data.get("status") != "PAID":

        raise HTTPException(
            409,
            "Payment has not been confirmed."
        )

    payment_id = data.get("paymentId")

    if not payment_id:

        raise HTTPException(
            409,
            "Payment record is unavailable."
        )

    payment_snapshot = db.collection(
        "payments"
    ).document(payment_id).get()

    payment = payment_snapshot.to_dict() or {}

    if (
        not payment_snapshot.exists
        or payment.get("status") != "captured"
        or payment.get("orderId") != order_id
        or payment.get("amount") != data.get("amount")
        or payment.get("testMode") is not True
    ):

        raise HTTPException(
            409,
            "Payment record requires reconciliation."
        )

    receipt = serialize_order(snapshot, uid)

    return {
        **receipt,
        "receiptNumber": snapshot.id,
        "gateway": "Razorpay",
        "gatewayOrder": payment.get("gatewayOrder"),
        "paymentStatus": "CAPTURED",
        "receiptType": "TEST_PAYMENT_RECEIPT",
        "disclaimer": (
            "Razorpay Test Mode transaction. "
            "No real money was transferred."
        )
    }