
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from firebase_admin import firestore
from google.cloud.firestore_v1 import FieldFilter

from app.firebase_admin_config import db
from app.services.auth_service import verify_admin
from app.services.audit_service import build_audit_record


router = APIRouter(
    prefix="/admin",
    tags=["Administration"]
)


# Moderation request structure

class ReviewRequest(BaseModel):

    action: Literal[
        "APPROVE",
        "REJECT",
        "REQUEST_CHANGES"
    ]

    remarks: str = Field(
        min_length=1,
        max_length=1000
    )


# Confirm administrator identity

@router.get("/me")
def get_admin_profile(
    admin: dict = Depends(verify_admin)
):

    return {
        "authorized": True,
        "role": "ADMIN",
        "email": admin["email"]
    }


# Retrieve product listings

@router.get("/products")
def get_admin_products(
    status: Literal[
        "ALL",
        "APPROVED",
        "PENDING_REVIEW",
        "REJECTED",
        "CHANGES_REQUESTED"
    ] = "PENDING_REVIEW",

    admin: dict = Depends(verify_admin)
):

    products_ref = db.collection("products")

    if status == "ALL":

        snapshots = products_ref.stream()

    else:

        snapshots = products_ref.where(
            filter=FieldFilter(
                "verificationStatus",
                "==",
                status
            )
        ).stream()

    products = []

    for snapshot in snapshots:

        product = snapshot.to_dict()

        product["id"] = snapshot.id
        
        report_snapshot = db.collection(
            "verificationReports"
        ).document(snapshot.id).get()

        if report_snapshot.exists:

            product["aiReport"] = (
                report_snapshot.to_dict().get("report")
            )

        seller_id = product.get("sellerId")

        product["sellerUsername"] = "RVCE Student"

        if seller_id:

            seller = db.collection(
                "users"
            ).document(seller_id).get()

            if seller.exists:

                profile = seller.to_dict()

                product["sellerUsername"] = (
                    profile.get("username")
                    or "RVCE Student"
                )

        products.append(product)

    products.sort(
        key=lambda product: (
            product["createdAt"].timestamp()
            if product.get("createdAt")
            else 0
        ),
        reverse=True
    )

    return {
        "count": len(products),
        "products": products
    }


# Dashboard statistics

@router.get("/stats")
def get_admin_stats(
    admin: dict = Depends(verify_admin)
):

    stats = {
        "total": 0,
        "approved": 0,
        "pending": 0,
        "rejected": 0,
        "changesRequested": 0
    }

    for snapshot in db.collection("products").stream():

        product = snapshot.to_dict()

        status = product.get("verificationStatus")

        stats["total"] += 1

        if status == "APPROVED":
            stats["approved"] += 1

        elif status == "PENDING_REVIEW":
            stats["pending"] += 1

        elif status == "REJECTED":
            stats["rejected"] += 1

        elif status == "CHANGES_REQUESTED":
            stats["changesRequested"] += 1

    return stats



# Review a pending product

@router.patch("/products/{product_id}/review")
def review_product(
    product_id: str,
    review: ReviewRequest,
    admin: dict = Depends(verify_admin)
):

    remarks = review.remarks.strip()

    if not remarks:
        raise HTTPException(
            status_code=400,
            detail="Please provide review remarks."
        )

    product_ref = db.collection(
        "products"
    ).document(product_id)

    audit_ref = db.collection(
        "auditLogs"
    ).document()

    transaction = db.transaction()

    @firestore.transactional
    def apply_review(transaction):

        snapshot = product_ref.get(
            transaction=transaction
        )

        if not snapshot.exists:
            raise HTTPException(
                status_code=404,
                detail="Product not found."
            )

        product = snapshot.to_dict()

        if product.get(
            "verificationStatus"
        ) != "PENDING_REVIEW":

            raise HTTPException(
                status_code=409,
                detail="This product is no longer pending review."
            )

        # Prevent administrators from reviewing
        # their own product submissions

        if product.get("sellerId") == admin["uid"]:

            raise HTTPException(
                status_code=403,
                detail="You cannot moderate your own listing."
            )

        if review.action == "APPROVE":

            # Duplicate warnings need separate resolution

            if "POSSIBLE_DUPLICATE_IMAGE" in (
                product.get("aiIssues") or []
            ):

                raise HTTPException(
                    status_code=409,
                    detail=(
                        "Possible duplicate images must be "
                        "resolved before approval."
                    )
                )

            new_status = "APPROVED"
            availability = "AVAILABLE"

        elif review.action == "REJECT":

            new_status = "REJECTED"
            availability = "UNAVAILABLE"

        else:

            new_status = "CHANGES_REQUESTED"
            availability = "UNAVAILABLE"

        # Update product moderation status

        transaction.update(
            product_ref,
            {
                "verificationStatus": new_status,
                "availabilityStatus": availability,
                "adminRemarks": remarks,
                "reviewedBy": admin["uid"],
                "reviewedAt": firestore.SERVER_TIMESTAMP,
                "reviewAction": review.action
            }
        )

        # Create administrator audit record

        audit_record = build_audit_record(
            action=f"PRODUCT_{new_status}",
            actor_type="ADMIN",
            actor_id=admin["uid"],
            outcome="SUCCESS",
            product_id=product_id,
            product_name=product.get("name"),
            message=remarks
        )

        audit_record.update({
            "previousStatus": "PENDING_REVIEW",
            "newStatus": new_status,
            "reviewAction": review.action,
            "availabilityStatus": availability
        })

        # Save audit record in the same transaction

        transaction.set(
            audit_ref,
            audit_record
        )

        return new_status

    # Execute the Firestore transaction

    new_status = apply_review(transaction)

    return {
        "success": True,
        "product_id": product_id,
        "verificationStatus": new_status,
        "message": "Product review recorded successfully."
    }

@router.get("/issue-reports")
def get_issue_reports(admin: dict = Depends(verify_admin)):
    from app.services.hardware_service import ensure_execution_mode
    ensure_execution_mode()
    reports = [snap.to_dict() for snap in db.collection("issueReports")
               .order_by("createdAt", direction="DESCENDING").limit(100).stream()]
    return {"count": len(reports), "reports": reports}

