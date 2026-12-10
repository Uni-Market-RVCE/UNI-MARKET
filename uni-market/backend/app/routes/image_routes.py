import re
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from google.cloud.firestore_v1 import FieldFilter

from app.firebase_admin_config import db
from app.services.auth_service import verify_student

router = APIRouter(prefix="/uploads", tags=["Product Images"])
BACKEND_DIR = Path(__file__).resolve().parents[2]
from app.storage_config import UPLOAD_DIR
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


@router.get("/{filename}")
def get_product_image(filename: str, student: dict = Depends(verify_student)):
    # Validate filename and prevent directory traversal.
    if not re.fullmatch(r"[a-fA-F0-9]{32}\.(jpg|jpeg|png|webp)", filename):
        raise HTTPException(status_code=404, detail="Image not found.")

    image_path = (UPLOAD_DIR / filename).resolve()
    if image_path.parent != UPLOAD_DIR.resolve() or not image_path.is_file():
        raise HTTPException(status_code=404, detail="Image not found.")

    products = db.collection("products")
    matching_products = list(products.where(
        filter=FieldFilter("imageFilename", "==", filename)
    ).stream())

    # Support older marketplace listings.
    if not matching_products:
        legacy_url = f"http://localhost:8000/uploads/{filename}"
        matching_products = list(products.where(
            filter=FieldFilter("image", "==", legacy_url)
        ).stream())

    if not matching_products:
        raise HTTPException(status_code=404, detail="Image not found.")
    if len(matching_products) != 1:
        raise HTTPException(status_code=403, detail="Image access denied.")

    product = matching_products[0].to_dict()
    is_owner = product.get("sellerId") == student["uid"]
    is_admin = (
        student.get("admin") is True
        and student.get("email", "").lower() == "aditigupta.cy26@rvce.edu.in"
    )
    # Approved products remain visible throughout their marketplace lifecycle.
    is_marketplace_visible = (
        product.get("verificationStatus") == "APPROVED"
        and product.get("availabilityStatus") in (
            "AVAILABLE", "PAYMENT_PENDING", "SOLD"
        )
    )

    if not (is_owner or is_admin or is_marketplace_visible):
        raise HTTPException(status_code=403, detail="Image access denied.")

    return FileResponse(
        path=str(image_path),
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
