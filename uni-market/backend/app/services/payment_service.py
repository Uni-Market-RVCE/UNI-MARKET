import logging
from datetime import datetime, timezone

from fastapi import HTTPException

from app.firebase_admin_config import db
from app.routes.checkout import client, finalize


logger = logging.getLogger(__name__)


# Checkout sessions that require attention
ATTENTION_STATES = {
    "CREATING",
    "REVIEW_REQUIRED"
}


def serialize_session(snapshot):

    data = snapshot.to_dict() or {}

    expires_at = data.get("expiresAt")

    expired = (
        expires_at is not None
        and datetime.now(timezone.utc) >= expires_at
    )

    return {
        "id": snapshot.id,
        "productId": data.get("productId", snapshot.id),
        "productName": data.get("productName", "Unknown product"),
        "buyerId": data.get("buyerId"),
        "sellerId": data.get("sellerId"),
        "amount": data.get("amount", 0),
        "currency": "INR",
        "state": data.get("state", "UNKNOWN"),
        "gatewayOrder": data.get("gatewayOrder"),
        "paymentId": data.get("paymentId"),
        "receipt": data.get("receipt"),
        "expiresAt": (
            expires_at.isoformat()
            if expires_at else None
        ),
        "expired": expired,
        "testMode": True
    }


# Retrieve checkout sessions for administrators

def list_checkout_sessions(state="ALL"):

    allowed_states = {
        "ALL",
        "ATTENTION",
        "CREATING",
        "OPEN",
        "PAID",
        "CLOSED",
        "REVIEW_REQUIRED"
    }

    if state not in allowed_states:
        raise HTTPException(
            400,
            "Invalid checkout status filter."
        )

    sessions = []

    for snapshot in db.collection(
        "checkoutSessions"
    ).stream():

        session = serialize_session(snapshot)

        if state == "ATTENTION":

            needs_attention = (
                session["state"] in ATTENTION_STATES
                or (
                    session["state"] == "OPEN"
                    and session["expired"]
                )
            )

            if not needs_attention:
                continue
        elif state != "ALL":

            if session["state"] != state:
                continue

        sessions.append(session)

    sessions.sort(
        key=lambda item: item.get("expiresAt") or "",
        reverse=True
    )

    return sessions


# Retrieve checkout session and product references

def get_checkout_session(product_id):

    session_ref = db.collection(
        "checkoutSessions"
    ).document(product_id)

    product_ref = db.collection(
        "products"
    ).document(product_id)

    snapshot = session_ref.get()

    if not snapshot.exists:

        raise HTTPException(
            404,
            "Checkout session not found."
        )

    return product_ref, session_ref, snapshot.to_dict()


# Inspect Razorpay payment information

def inspect_checkout(product_id):

    product_ref, session_ref, data = (
        get_checkout_session(product_id)
    )

    result = serialize_session(session_ref.get())

    result["payments"] = []
    result["gatewayStatus"] = None
    result["canReconcile"] = False
    result["canRelease"] = False

    if data.get("state") == "PAID":

        result["assessment"] = "ALREADY_PAID"

        return result

    if data.get("state") == "CLOSED":

        result["assessment"] = "ALREADY_CLOSED"

        return result

    gateway_order = data.get("gatewayOrder")

    if not gateway_order:

        result["assessment"] = "MISSING_GATEWAY_ORDER"

        return result

    try:

        gateway = client()

        order = gateway.order.fetch(gateway_order)

        payment_response = gateway.order.payments(
            gateway_order
        )

        payments = payment_response.get("items", [])

    except Exception as exc:

        logger.warning(
            "Payment inspection failed: %s",
            type(exc).__name__
        )

        raise HTTPException(
            503,
            "Unable to inspect Razorpay payment status."
        ) from exc

    result["gatewayStatus"] = order.get("status")

    for payment in payments:

        result["payments"].append({
            "id": payment.get("id"),
            "status": payment.get("status"),
            "amount": payment.get("amount"),
            "currency": payment.get("currency"),
            "method": payment.get("method")
        })

    captured = [
        payment for payment in payments
        if payment.get("status") == "captured"
    ]

    authorized = [
        payment for payment in payments
        if payment.get("status") == "authorized"
    ]

    if captured:

        valid_capture = (
            len(captured) == 1
            and captured[0].get("order_id") == gateway_order
            and captured[0].get("amount") == data.get("amount")
            and captured[0].get("currency") == "INR"
        )

        if valid_capture and data.get("state") == "OPEN":

            result["assessment"] = "CAPTURED_PAYMENT_FOUND"
            result["canReconcile"] = True

        else:

            result["assessment"] = "CAPTURE_REQUIRES_REVIEW"

    elif authorized:

        result["assessment"] = "AUTHORIZED_NOT_CAPTURED"

    elif result["expired"]:

        result["assessment"] = "EXPIRED_REQUIRES_REVIEW"

    elif payments and all(
        payment.get("status") == "failed"
        for payment in payments
    ):

        result["assessment"] = "PAYMENT_FAILED"

    else:

        result["assessment"] = "AWAITING_PAYMENT"

    return result


# Reconcile a confirmed captured payment

def reconcile_checkout(
    product_id,
    *,
    actor_type="SYSTEM",
    actor_id=None
):

    product_ref, session_ref, data = (
        get_checkout_session(product_id)
    )

    if data.get("state") == "PAID":

        return {
            "state": "PAID",
            "message": "Payment has already been finalized."
        }

    if data.get("state") != "OPEN":

        raise HTTPException(
            409,
            "Checkout requires further investigation."
        )

    gateway_order = data.get("gatewayOrder")

    if not gateway_order:

        raise HTTPException(
            409,
            "No gateway order is associated with this checkout."
        )

    try:

        gateway = client()

        payments = gateway.order.payments(
            gateway_order
        ).get("items", [])

    except Exception as exc:

        logger.warning(
            "Payment reconciliation failed: %s",
            type(exc).__name__
        )

        raise HTTPException(
            503,
            "Unable to retrieve payment information."
        ) from exc

    captured = [
        payment for payment in payments
        if payment.get("status") == "captured"
    ]

    if len(captured) != 1:

        raise HTTPException(
            409,
            "Exactly one captured payment is required."
        )

    payment = captured[0]

    if (
        payment.get("order_id") != gateway_order
        or payment.get("amount") != data.get("amount")
        or payment.get("currency") != "INR"
    ):

        raise HTTPException(
            409,
            "Payment details do not match the checkout."
        )

    # Reuse the existing secure transaction logic
    result = finalize(
    product_ref,
    session_ref,
    data,
    payment,
    actor_type=actor_type,
    actor_id=actor_id,
    audit_action=(
        "PAYMENT_ADMIN_RECONCILED"
        if actor_type == "ADMIN"
        else "PAYMENT_AUTO_RECONCILED"
    )
)

    return {
        **result,
        "message": "Captured payment reconciled successfully."
    }