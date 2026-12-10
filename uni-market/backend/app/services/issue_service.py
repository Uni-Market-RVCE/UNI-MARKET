from app.runtime_policy import get_execution_policy

from fastapi import HTTPException
from firebase_admin import firestore
from app.firebase_admin_config import db
from app.models.locker import LOCKER_ID
from app.services.hardware_service import ensure_execution_mode


def report_issue(product_id, buyer_id, inspection_id, category, description):
    policy = ensure_execution_mode()
    description = description.strip()
    if not description or len(description) > 1000:
        raise HTTPException(400, "Provide a description of 1–1000 characters.")
    lref = db.collection("lockers").document(LOCKER_ID)
    pref = db.collection("products").document(product_id)
    sref = db.collection("checkoutSessions").document(product_id)
    cref = db.collection("hardwareCommands").document(inspection_id)
    rref = db.collection("issueReports").document(inspection_id)

    @firestore.transactional
    def run(tx):
        locker = lref.get(transaction=tx).to_dict() or {}
        product = pref.get(transaction=tx).to_dict() or {}
        session = sref.get(transaction=tx).to_dict() or {}
        command = cref.get(transaction=tx).to_dict() or {}
        prior = rref.get(transaction=tx).to_dict() or {}
        if prior:
            if prior.get("buyerId") == buyer_id and prior.get("productId") == product_id:
                return {"reportId": inspection_id, "status": prior["status"], "alreadyReported": True}
            raise HTTPException(403, "Unauthorized report.")
        if locker.get("buyerId") != buyer_id or product.get("sellerId") == buyer_id:
            raise HTTPException(403, "Unauthorized inspection.")
        if (not product or locker.get("productId") != product_id
            or locker.get("inspectionId") != inspection_id
            or locker.get("sellerId") != product.get("sellerId")
            or locker.get("status") not in ("INSPECTION_PENDING", "INSPECTION_ACTIVE")
            or product.get("lockerStatus") != locker.get("status")
            or product.get("lockerId") != LOCKER_ID
            or product.get("depositConfirmed") is not True
            or product.get("verificationStatus") != "APPROVED"
            or product.get("availabilityStatus") != "AVAILABLE"
            or locker.get("orderId") or locker.get("paymentId")
            or (session and session.get("state") != "CLOSED")
            or command.get("status") != "COMPLETED"
            or command.get("purpose") != "BUYER_INSPECTION"
            or command.get("requestedBy") != buyer_id
            or command.get("productId") != product_id
            or command.get("lockerId") != LOCKER_ID
            or command.get("lockNumber") != 1
            or not policy.matches_command(command)
            or command.get("simulated") is not (not policy.physical_actuation)
            or not command.get("completedAt")):
            raise HTTPException(409, "No eligible unpaid inspection.")
        expected = inspection_id if locker["status"] == "INSPECTION_PENDING" else None
        if locker.get("activeCommandId") != expected:
            raise HTTPException(409, "Command mismatch.")
        tx.set(rref, {"reportId": inspection_id, "inspectionId": inspection_id,
            "productId": product_id, "productName": product.get("name"),
            "sellerId": product.get("sellerId"), "buyerId": buyer_id,
            "lockerId": LOCKER_ID, "category": category, "description": description,
            "status": "OPEN", "createdAt": firestore.SERVER_TIMESTAMP})
        tx.update(lref, {"status": "REVIEW_REQUIRED", "activeCommandId": None,
            "issueReportId": inspection_id, "updatedAt": firestore.SERVER_TIMESTAMP})
        tx.update(pref, {"lockerStatus": "REVIEW_REQUIRED", "availabilityStatus": "UNAVAILABLE",
            "issueReportId": inspection_id})
        return {"reportId": inspection_id, "status": "OPEN", "alreadyReported": False}
    return run(db.transaction())
