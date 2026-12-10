from app.environment import IS_HARDWARE_DEVELOPMENT
from pathlib import Path
from io import BytesIO
import logging

import requests

from dotenv import dotenv_values
from PIL import Image, ImageOps


logger = logging.getLogger(__name__)

CONFIG_PATH = (
    Path.home()
    / ".config"
    / "uni-market"
    / "serpapi.env"
)

UPLOAD_URL = "https://serpapi.com/image"
SEARCH_URL = "https://serpapi.com/search.json"

MAX_IMAGE_BYTES = 490000


# Retrieve API key securely

def get_api_key():

    if IS_HARDWARE_DEVELOPMENT:
        return None

    config = dotenv_values(CONFIG_PATH)

    return config.get("SERPAPI_API_KEY")


# Prepare an image for SerpAPI

def prepare_image(image_path):

    with Image.open(image_path) as source:

        image = ImageOps.exif_transpose(source)
        image = image.convert("RGB")

        image.thumbnail((1600, 1600))

        for size in (1600, 1200, 900, 640, 480):

            image.thumbnail((size, size))

            for quality in (90, 80, 70, 60, 50):

                buffer = BytesIO()

                image.save(
                    buffer,
                    format="JPEG",
                    quality=quality,
                    optimize=True
                )

                contents = buffer.getvalue()

                if len(contents) <= MAX_IMAGE_BYTES:

                    return contents

    raise ValueError("Unable to compress image.")


# Standard error report

def unavailable_report(reason):

    return {
        "provider": "SERPAPI_GOOGLE_LENS",
        "status": "WEB_CHECK_UNAVAILABLE",
        "web_match_found": None,
        "exact_match_count": 0,
        "matches": [],
        "reason": reason,
        "decision": "MANUAL_REVIEW"
    }


# Check whether an image appears on the web

def check_web_images(image_path):

    api_key = get_api_key()

    if not api_key:

        return unavailable_report(
            "API_KEY_NOT_CONFIGURED"
        )

    try:

        # 1. Compress a temporary image copy

        image_bytes = prepare_image(image_path)

        # 2. Upload image to SerpAPI

        upload_response = requests.post(
            UPLOAD_URL,
            data={
                "api_key": api_key
            },
            files={
                "image": (
                    "product.jpg",
                    image_bytes,
                    "image/jpeg"
                )
            },
            timeout=30
        )

        if upload_response.status_code != 200:

            return unavailable_report(
                "IMAGE_UPLOAD_HTTP_"
                + str(upload_response.status_code)
            )

        upload_data = upload_response.json()

        if upload_data.get("error"):

            return unavailable_report(
                "IMAGE_UPLOAD_FAILED"
            )

        image_id = upload_data.get("image_id")

        if not image_id:

            return unavailable_report(
                "IMAGE_ID_MISSING"
            )

        # 3. Search Google Lens exact matches

        search_response = requests.get(
            SEARCH_URL,
            params={
                "engine": "google_lens",
                "image_id": image_id,
                "type": "exact_matches",
                "hl": "en",
                "country": "in",
                "api_key": api_key
            },
            timeout=60
        )

        if search_response.status_code != 200:

            return unavailable_report(
                "SEARCH_HTTP_"
                + str(search_response.status_code)
            )

        search_data = search_response.json()

        metadata = search_data.get(
            "search_metadata", {}
        )


        # Interpret the actual SerpAPI search response

        search_status = metadata.get("status")

        error_message = str(
            search_data.get("error") or ""
        )

        exact_matches = search_data.get(
            "exact_matches"
        )

        # Temporary diagnostic output

        print("SerpAPI search status:", search_status)
        print("SerpAPI message:", error_message or "None")
        print("Response fields:", list(search_data.keys()))

        # Genuine API or search failure

        if search_status != "Success":

            return unavailable_report(
                "SEARCH_NOT_SUCCESSFUL"
            )

        # Recognized successful search with no results

        no_results_messages = {
            "google hasn't returned any results for this query.",
            "google lens hasn't returned any results for this query."
        }

        if (
            error_message.strip().lower()
            in no_results_messages
            and (exact_matches is None or exact_matches == [])
        ):

            exact_matches = []

        elif error_message:

            return unavailable_report(
                "UNRECOGNIZED_SEARCH_MESSAGE"
            )

        # Ensure the result is valid

        if not isinstance(exact_matches, list):

            return unavailable_report(
                "EXACT_MATCH_RESULTS_UNCONFIRMED"
            )


        matches = []

        for match in exact_matches[:10]:

            matches.append({
                "title": match.get("title"),
                "source": match.get("source"),
                "link": match.get("link"),
                "thumbnail": match.get("thumbnail")
            })

        # 5. Return the verification report

        if exact_matches:

            return {
                "provider": "SERPAPI_GOOGLE_LENS",
                "status": "POSSIBLE_WEB_IMAGE_MATCH",
                "web_match_found": True,
                "exact_match_count": len(exact_matches),
                "matches": matches,
                "decision": "MANUAL_REVIEW"
            }

        return {
            "provider": "SERPAPI_GOOGLE_LENS",
            "status": "NO_WEB_MATCH_FOUND",
            "web_match_found": False,
            "exact_match_count": 0,
            "matches": [],
            "decision": "PASSED"
        }

    except Exception as exc:

        logger.warning(
            "Web image verification failed: %s",
            type(exc).__name__
        )

        return unavailable_report(
            "WEB_DETECTION_FAILED"
        )
