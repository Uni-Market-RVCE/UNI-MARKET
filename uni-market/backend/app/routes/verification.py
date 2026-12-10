
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.ai.verification_engine import verify_product


router = APIRouter(
    prefix="/verification",
    tags=["AI Verification"]
)


BACKEND_DIR = Path(__file__).resolve().parents[2]

from app.storage_config import UPLOAD_DIR


class VerificationRequest(BaseModel):

    filename: str
    category: str


@router.post("/check")
def verify_uploaded_product(request: VerificationRequest):

    filename = request.filename

    # Prevent access to files outside uploads

    if (
        Path(filename).name != filename
        or "/" in filename
        or "\\" in filename
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid filename."
        )

    image_path = (UPLOAD_DIR / filename).resolve()

    if image_path.parent != UPLOAD_DIR.resolve():
        raise HTTPException(
            status_code=400,
            detail="Invalid image path."
        )

    if not image_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Uploaded image not found."
        )

    if image_path.suffix.lower() not in [
        ".jpg", ".jpeg", ".png", ".webp"
    ]:
        raise HTTPException(
            status_code=400,
            detail="Unsupported image format."
        )

    result = verify_product(
        image_path,
        request.category
    )

    return result
