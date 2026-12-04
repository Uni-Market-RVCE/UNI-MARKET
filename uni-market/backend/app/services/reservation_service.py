import asyncio
import logging

from datetime import datetime, timezone

from firebase_admin import firestore
from google.cloud.firestore_v1.base_query import FieldFilter

from app.firebase_admin_config import db

from app.services.payment_service import (
    inspect_checkout,
    reconcile_checkout
)

from app.services.audit_service import (
    build_audit_record,
    update_reconciliation_status
)


logger = logging.getLogger(__name__)

RECONCILIATION_INTERVAL = 60


# Record significant assessment changes only

def record_assessment(snapshot, assessment, outcome):

    session_ref = snapshot.reference

    audit_ref = db.collection(
        "auditLogs"
    ).document()

    original = snapshot.to_dict() or {}

    @firestore.transactional
    def commit(transaction):

        current = session_ref.get(
            transaction=transaction
        ).to_dict() or {}

        # Do not attach an old assessment to a new checkout

        if (
            not original.get("receipt")
            or current.get("receipt") != original.get("receipt")
        ):
            return False

        if current.get("state") in {"PAID", "CLOSED"}:
            return False

        # Prevent duplicate audit logs

        if current.get("lastAuditAssessment") == assessment:
            return False

        record = build_audit_record(
            action="RESERVATION_ASSESSMENT_CHANGED",
            actor_type="SYSTEM",
            outcome=outcome,
            product_id=snapshot.id,
            product_name=current.get("productName"),
            checkout_id=current.get("receipt"),
            message=assessment
        )

        transaction.set(audit_ref, record)

        transaction.update(session_ref, {
            "lastAuditAssessment": assessment,
            "lastAssessmentAt": firestore.SERVER_TIMESTAMP
        })

        return True

    return commit(db.transaction())


# Inspect expired checkout sessions

def reconcile_expired_sessions():

    summary = {
        "checked": 0,
        "reconciled": 0,
        "requires_attention": 0,
        "processing": 0,
        "errors": 0
    }

    now = datetime.now(timezone.utc)

    sessions = db.collection(
        "checkoutSessions"
    ).where(
        filter=FieldFilter(
            "expiresAt",
            "<=",
            now
        )
    ).stream()

    for snapshot in sessions:

        data = snapshot.to_dict() or {}

        if data.get("state") in {"PAID", "CLOSED"}:
            continue

        summary["checked"] += 1

        try:

            inspection = inspect_checkout(
                snapshot.id
            )

            assessment = inspection.get(
                "assessment",
                "UNKNOWN_ASSESSMENT"
            )

            if assessment in {
                "ALREADY_PAID",
                "ALREADY_CLOSED"
            }:
                continue

            if inspection.get("canReconcile") is True:

                result = reconcile_checkout(
                    snapshot.id
                )

                if result.get("state") == "PAID":

                    summary["reconciled"] += 1

                    logger.info(
                        "Expired checkout reconciled: %s",
                        snapshot.id
                    )

                else:

                    summary["requires_attention"] += 1

            elif assessment == "AUTHORIZED_NOT_CAPTURED":

                summary["processing"] += 1

                record_assessment(
                    snapshot,
                    assessment,
                    "INFO"
                )

            else:

                summary["requires_attention"] += 1

                record_assessment(
                    snapshot,
                    assessment,
                    "WARNING"
                )

        except Exception as exc:

            summary["errors"] += 1

            logger.warning(
                "Reservation reconciliation failed: "
                "%s; error=%s",
                snapshot.id,
                type(exc).__name__
            )

            try:

                record_assessment(
                    snapshot,
                    "RECONCILIATION_ERROR",
                    "ERROR"
                )

            except Exception:

                logger.exception(
                    "Unable to persist reconciliation error."
                )

    return summary


# Background reconciliation worker

async def reservation_worker():

    logger.info(
        "Reservation reconciliation worker started."
    )

    try:

        while True:

            try:

                summary = await asyncio.to_thread(
                    reconcile_expired_sessions
                )

                await asyncio.to_thread(
                    update_reconciliation_status,
                    summary
                )

                logger.info(
                    "Reservation reconciliation: %s",
                    summary
                )

            except Exception as exc:

                logger.error(
                    "Reservation worker error: %s",
                    type(exc).__name__
                )

            await asyncio.sleep(
                RECONCILIATION_INTERVAL
            )

    except asyncio.CancelledError:

        logger.info(
            "Reservation reconciliation worker stopped."
        )

        raise