
from pathlib import Path
from threading import Lock
import uuid
import logging

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    UploadFile,
    File,
    Form
)

from PIL import Image, ImageOps
from firebase_admin import firestore

from app.firebase_admin_config import db
from app.services.auth_service import verify_student
from app.ai.verification_engine import verify_product
from app.ai.duplicate_detection import (
    register_image,
    unregister_image
)

router = APIRouter(
    prefix="/products",
    tags=["Products"]
)

logger = logging.getLogger(__name__)

BACKEND_DIR = Path(__file__).resolve().parents[2]
from app.storage_config import UPLOAD_DIR

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

MAX_IMAGE_SIZE = 5 * 1024 * 1024

submission_lock = Lock()

ALLOWED_CATEGORIES = [
    "Books",
    "Electronics",
    "Lab Equipment",
    "Stationery",
    "Accessories"
]

ALLOWED_CONDITIONS = [
    "New",
    "Like New",
    "Very Good",
    "Good",
    "Fair"
]


def public_verification_report(verification):

    duplicate = verification.get(
        "duplicate_report"
    ) or {}

    condition = verification.get(
        "condition_report"
    ) or {}

    quality = verification.get(
        "image_quality"
    ) or {}

    return {
        "final_decision": verification.get(
            "final_decision"
        ),
        "predicted_product": verification.get(
            "predicted_product"
        ),
        "predicted_category": verification.get(
            "predicted_category"
        ),
        "category_match": verification.get(
            "category_match"
        ),
        "image_quality": {
            "status": quality.get("status")
        },
        "duplicate_report": {
            "duplicate_found": duplicate.get(
                "duplicate_found",
                False
            )
        },
        "condition_report": {
            "predicted_condition": condition.get(
                "predicted_condition"
            )
        },
        "issues": verification.get("issues", []),
        "message": verification.get("message")
    }

@router.post("/submit")
def submit_product(
    name: str = Form(...),
    category: str = Form(...),
    price: int = Form(...),
    condition: str = Form(...),
    description: str = Form(...),
    file: UploadFile = File(...),
    student: dict = Depends(verify_student)
):

    # Validate product details

    name = name.strip()
    description = description.strip()

    if not name or not description:
        raise HTTPException(
            status_code=400,
            detail="Please complete all product details."
        )

    if len(name) > 150 or len(description) > 3000:
        raise HTTPException(
            status_code=400,
            detail="Product details are too long."
        )

    if category not in ALLOWED_CATEGORIES:
        raise HTTPException(
            status_code=400,
            detail="Invalid product category."
        )

    if condition not in ALLOWED_CONDITIONS:
        raise HTTPException(
            status_code=400,
            detail="Invalid product condition."
        )

    if price <= 0:
        raise HTTPException(
            status_code=400,
            detail="Price must be greater than zero."
        )

    # Validate uploaded image

    allowed_types = [
        "image/jpeg",
        "image/png",
        "image/webp"
    ]

    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail="Only JPG, PNG and WEBP images are allowed."
        )

    contents = file.file.read(MAX_IMAGE_SIZE + 1)

    if not contents or len(contents) > MAX_IMAGE_SIZE:
        raise HTTPException(
            status_code=400,
            detail="Upload a valid image smaller than 5 MB."
        )

    # Generate a unique image filename

    filename = f"{uuid.uuid4().hex}.jpeg"
    image_path = UPLOAD_DIR / filename

    saved = False
    hash_registered = False
    preserve_file = False
    product_ref = None

    try:

        # Decode image and remove unnecessary metadata

        from io import BytesIO

        try:
            with Image.open(BytesIO(contents)) as source:

                if source.format not in ["JPEG", "PNG", "WEBP"]:
                    raise ValueError("Unsupported image format")

                if source.width * source.height > 25000000:
                    raise ValueError("Image dimensions too large")

                image = ImageOps.exif_transpose(source)
                image = image.convert("RGB")
                image.save(image_path, format="JPEG", quality=95)

        except Exception:
            raise HTTPException(
                status_code=400,
                detail="Invalid or unsupported product image."
            )

        # Prevent simultaneous submissions from bypassing
        # the historical duplicate check in this process

        with submission_lock:

            verification = verify_product(
                image_path,
                category
            )

            ai_decision = verification["final_decision"]

            # Reject incorrect product listings

            if ai_decision == "REJECTED":
                return {
                    "status": "REJECTED",
                    "listed": False,
                    "verification": public_verification_report(verification),
                    "message": verification["message"]
                }

            # Determine marketplace visibility

            if ai_decision == "APPROVED":

                verification_status = "APPROVED"

            elif ai_decision == "MANUAL_REVIEW":

                verification_status = "PENDING_REVIEW"

            else:
                raise RuntimeError("Unknown AI decision")

            # Use authenticated student identity

            seller_id = student["uid"]

            product_data = {
                "name": name,
                "category": category,
                "price": price,
                "condition": condition,
                "description": description,

                "image": (
                    f"http://localhost:8000/uploads/{filename}"
                ),

                "imageFilename": filename,

                "sellerId": seller_id,

                "verificationStatus": verification_status,

                "aiDecision": ai_decision,

                "aiIssues": verification.get("issues", []),

                "availabilityStatus": "AVAILABLE",

                "createdAt": firestore.SERVER_TIMESTAMP
            }

            
            # Prepare a unique Firestore document

            product_ref = db.collection("products").document()

            # Register the historical image fingerprint

            registration = register_image(image_path)

            hash_registered = (
                registration["status"] == "REGISTERED"
            )

            # Attempt to save the product

            try:

                report_ref = db.collection(
                    "verificationReports"
                ).document(product_ref.id)

                batch = db.batch()

                batch.set(
                    product_ref,
                    product_data
                )

                batch.set(
                    report_ref,
                    {
                        "productId": product_ref.id,
                        "sellerId": seller_id,
                        "report": verification,
                        "createdAt": firestore.SERVER_TIMESTAMP
                    }
                )

                batch.commit()

                saved = True

            except Exception:

                logger.exception(
                    "Firestore write returned an error"
                )

                # Preserve files until the write outcome
                # can be confirmed

                preserve_files = True

                try:

                    snapshot = product_ref.get()

                    if snapshot.exists:

                        saved = True

                        logger.info(
                            "Product was saved despite write error: %s",
                            product_ref.id
                        )

                except Exception:

                    logger.exception(
                        "Unable to confirm Firestore write outcome"
                    )

                if not saved:

                    logger.warning(
                        "Submission requires reconciliation: "
                        "product=%s image=%s",
                        product_ref.id,
                        filename
                    )

                    raise HTTPException(
                        status_code=503,
                        detail=(
                            "Submission status could not be confirmed. "
                            "Please contact the administrator "
                            "before submitting this product again."
                        )
                    )


        if verification_status == "APPROVED":

            message = "Your product passed AI verification and was listed successfully."

        else:

            message = "Your product has been submitted for manual verification."

        return {
            "product_id": product_ref.id,
            "status": verification_status,
            "listed": verification_status == "APPROVED",
            "verification": public_verification_report(verification),
            "message": message
        }

    except HTTPException:
        raise

    except Exception:
        logger.exception("Product submission failed")

        raise HTTPException(
            status_code=500,
            detail="Product submission failed. Please try again."
        )

    
    finally:

        if not saved and not preserve_files:

            cleanup_successful = True

            # Remove a newly registered historical hash

            if hash_registered:

                try:

                    unregister_image(filename)

                    logger.info(
                        "Removed failed submission hash: %s",
                        filename
                    )

                except Exception:

                    cleanup_successful = False

                    logger.exception(
                        "Historical hash cleanup failed"
                    )

            # Remove the unsuccessful image upload

            if cleanup_successful:

                try:

                    image_path.unlink(missing_ok=True)

                except Exception:

                    logger.exception(
                        "Image cleanup failed"
                    )
