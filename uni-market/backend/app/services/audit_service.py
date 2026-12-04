import logging

from firebase_admin import firestore
from app.firebase_admin_config import db


logger = logging.getLogger(__name__)


ALLOWED_ACTOR_TYPES = {
    "ADMIN",
    "SYSTEM"
}

ALLOWED_OUTCOMES = {
    "SUCCESS",
    "WARNING",
    "ERROR",
    "INFO"
}


def build_audit_record(
    *,
    action,
    actor_type,
    outcome,
    actor_id=None,
    product_id=None,
    product_name=None,
    checkout_id=None,
    message=""
):

    if actor_type not in ALLOWED_ACTOR_TYPES:
        raise ValueError("Invalid audit actor type.")

    if outcome not in ALLOWED_OUTCOMES:
        raise ValueError("Invalid audit outcome.")

    return {
        "action": action,
        "actorType": actor_type,
        "actorId": actor_id,
        "outcome": outcome,
        "productId": product_id,
        "productName": product_name,
        "checkoutId": checkout_id,
        "message": message[:1000],
        "createdAt": firestore.SERVER_TIMESTAMP
    }


def write_audit_log(**kwargs):

    record = build_audit_record(**kwargs)

    reference = db.collection(
        "auditLogs"
    ).document()

    reference.set(record)

    return reference.id


def update_reconciliation_status(summary):

    allowed_fields = (
        "checked",
        "reconciled",
        "requires_attention",
        "processing",
        "errors"
    )

    safe_summary = {
        field: int(summary.get(field, 0))
        for field in allowed_fields
    }

    db.collection(
        "systemStatus"
    ).document(
        "paymentReconciliation"
    ).set({

        "summary": safe_summary,
        "intervalSeconds": 60,
        "lastRunAt": firestore.SERVER_TIMESTAMP,
        "testMode": True

    }, merge=True)