
import sqlite3
import imagehash

from pathlib import Path
from PIL import Image, ImageOps
from contextlib import closing


BACKEND_DIR = Path(__file__).resolve().parents[2]

from app.storage_config import IMAGE_HASH_DATABASE

DATABASE_PATH = IMAGE_HASH_DATABASE

DUPLICATE_THRESHOLD = 5


# Create persistent database

def initialize_database():

    DATABASE_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with closing(sqlite3.connect(DATABASE_PATH)) as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS image_hashes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT UNIQUE NOT NULL,
                image_hash TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.commit()


# Generate perceptual image fingerprint

def generate_image_hash(image_path):

    with Image.open(image_path) as source:

        image = ImageOps.exif_transpose(
            source
        ).convert("RGB")

        return str(imagehash.phash(image))


# Register a historical listing image

def register_image(image_path):

    initialize_database()

    image_path = Path(image_path)

    image_hash = generate_image_hash(image_path)

    with closing(sqlite3.connect(DATABASE_PATH)) as conn:

        cursor = conn.execute("""
            INSERT OR IGNORE INTO image_hashes
                (filename, image_hash)
            VALUES (?, ?)
        """, (
            image_path.name,
            image_hash
        ))

        inserted = cursor.rowcount == 1

        conn.commit()

    return {
        "filename": image_path.name,
        "image_hash": image_hash,
        "status": (
            "REGISTERED"
            if inserted
            else "ALREADY_REGISTERED"
        )
    }


# Remove a historical image registration
# Used for confirmed failed product submissions

def unregister_image(filename):

    initialize_database()

    filename = Path(filename).name

    with closing(sqlite3.connect(DATABASE_PATH)) as conn:

        cursor = conn.execute("""
            DELETE FROM image_hashes
            WHERE filename = ?
        """, (filename,))

        removed = cursor.rowcount > 0

        conn.commit()

    return {
        "filename": filename,
        "removed": removed,
        "status": (
            "REMOVED"
            if removed
            else "NOT_FOUND"
        )
    }


# Count registered historical images

def count_registered_images():

    initialize_database()

    with closing(sqlite3.connect(DATABASE_PATH)) as conn:

        count = conn.execute("""
            SELECT COUNT(*)
            FROM image_hashes
        """).fetchone()[0]

    return count


# Compare a new image against historical images

def check_historical_duplicates(image_path):

    initialize_database()

    new_hash_string = generate_image_hash(
        image_path
    )

    new_hash = imagehash.hex_to_hash(
        new_hash_string
    )

    matches = []

    with closing(sqlite3.connect(DATABASE_PATH)) as conn:

        records = conn.execute("""
            SELECT filename, image_hash
            FROM image_hashes
        """).fetchall()

    for filename, stored_hash_string in records:

        stored_hash = imagehash.hex_to_hash(
            stored_hash_string
        )

        distance = int(new_hash - stored_hash)

        if distance <= DUPLICATE_THRESHOLD:

            matches.append({
                "filename": filename,
                "hamming_distance": distance,
                "exact_hash_match": distance == 0
            })

    matches.sort(
        key=lambda match: match["hamming_distance"]
    )

    return {
        "image_hash": new_hash_string,
        "historical_images_checked": len(records),
        "duplicate_found": bool(matches),
        "total_matches": len(matches),
        "matched_images": matches,
        "decision": (
            "MANUAL_REVIEW"
            if matches
            else "DUPLICATE_CHECK_PASSED"
        )
    }
