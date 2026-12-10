from pathlib import Path

from app.environment import IS_HARDWARE_DEVELOPMENT


BACKEND_DIR = Path(__file__).resolve().parents[1]


if IS_HARDWARE_DEVELOPMENT:

    STORAGE_ROOT = (
        BACKEND_DIR / "development_storage"
    )

else:

    STORAGE_ROOT = BACKEND_DIR


UPLOAD_DIR = STORAGE_ROOT / "uploads"

DATA_DIR = STORAGE_ROOT / "data"

IMAGE_HASH_DATABASE = (
    DATA_DIR / "image_hashes.db"
)


UPLOAD_DIR.mkdir(
    parents=True,
    exist_ok=True
)

DATA_DIR.mkdir(
    parents=True,
    exist_ok=True
)
