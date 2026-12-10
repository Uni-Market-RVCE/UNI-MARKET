from app.environment import IS_HARDWARE_DEVELOPMENT
from pathlib import Path

from .clip_model import classify_product
from .image_quality import check_image_quality
from .condition_detection import assess_product_condition
from .duplicate_detection import check_historical_duplicates
from .web_detection import check_web_images


# Configuration

ENABLE_WEB_VERIFICATION = False
if IS_HARDWARE_DEVELOPMENT:
    ENABLE_WEB_VERIFICATION = False

MISMATCH_THRESHOLD = 0.90
MATCH_THRESHOLD = 0.60


# Map AI predictions to website categories

CATEGORY_MAPPING = {
    "calculator": "Electronics",
    "textbook": "Books",
    "notebook": "Stationery",
    "geometry box": "Stationery",
    "engineering drawing tools": "Stationery",
    "laboratory coat": "Lab Equipment",
    "scientific instrument": "Lab Equipment",
    "yoga mat": "Lab Equipment",
    "backpack": "Accessories",
    "water bottle": "Accessories",
    "other miscellaneous product": None
}


def verify_product(image_path, declared_category):

    image_path = Path(image_path)

    issues = []
    rejection_reasons = []

    declared_category = declared_category.strip()

    valid_categories = {
        category
        for category in CATEGORY_MAPPING.values()
        if category is not None
    }

    # Validate input category

    if declared_category not in valid_categories:

        return {
            "final_decision": "REJECTED",
            "issues": ["INVALID_CATEGORY"],
            "message": "Please select a valid product category."
        }

    # 1. Image quality verification

    quality_report = check_image_quality(image_path)

    if quality_report["status"] == "INVALID_IMAGE":

        return {
            "final_decision": "REJECTED",
            "issues": ["INVALID_IMAGE"],
            "image_quality": quality_report,
            "message": "Please upload a valid product image."
        }

    if quality_report["status"] != "QUALITY_CHECK_PASSED":

        issues.append("IMAGE_QUALITY_REQUIRES_REVIEW")

    # 2. Product category verification

    classification_report = classify_product(image_path)

    predicted_product = classification_report[
        "predicted_category"
    ]

    category_score = classification_report[
        "similarity_score"
    ]

    predicted_category = CATEGORY_MAPPING.get(
        predicted_product
    )

    category_match = (
        predicted_category == declared_category
    )

    if predicted_category is None:

        issues.append("UNKNOWN_PRODUCT_CATEGORY")

    elif not category_match:

        if category_score >= MISMATCH_THRESHOLD:

            rejection_reasons.append(
                "PRODUCT_CATEGORY_MISMATCH"
            )

        else:

            issues.append(
                "UNCERTAIN_PRODUCT_CATEGORY"
            )

    elif category_score < MATCH_THRESHOLD:

        issues.append(
            "LOW_CATEGORY_CONFIDENCE"
        )

    # 3. Historical duplicate detection

    duplicate_report = check_historical_duplicates(
        image_path
    )

    if duplicate_report["duplicate_found"]:

        issues.append("POSSIBLE_DUPLICATE_IMAGE")

    # 4. Product condition verification

    condition_report = assess_product_condition(
        image_path
    )

    if condition_report["decision"] == "MANUAL_REVIEW":

        issues.append(
            "CONDITION_REQUIRES_HUMAN_REVIEW"
        )

    # 5. Internet image verification
    # Temporarily disabled using configuration flag.

    web_report = {
        "provider": "SERPAPI_GOOGLE_LENS",
        "status": (
            "WEB_CHECK_SKIPPED"
            if ENABLE_WEB_VERIFICATION
            else "WEB_CHECK_DISABLED"
        ),
        "web_match_found": None,
        "exact_match_count": 0,
        "matches": [],
        "decision": "SKIPPED"
    }

    if (
        ENABLE_WEB_VERIFICATION
        and not rejection_reasons
        and not duplicate_report["duplicate_found"]
    ):

        web_report = check_web_images(image_path)

        web_status = web_report.get("status")

        if web_status == "POSSIBLE_WEB_IMAGE_MATCH":

            issues.append("POSSIBLE_WEB_IMAGE_MATCH")

        elif web_status != "NO_WEB_MATCH_FOUND":

            issues.append("WEB_VERIFICATION_UNAVAILABLE")

    # 6. Determine final verification decision

    if rejection_reasons:

        final_decision = "REJECTED"

        message = (
            "The uploaded product does not match "
            "the selected category. Please select "
            "the correct category or upload "
            "a suitable image."
        )

    elif issues:

        final_decision = "MANUAL_REVIEW"

        message = (
            "Your product requires additional "
            "verification before it can be listed."
        )

    else:

        final_decision = "APPROVED"

        message = (
            "Product successfully passed "
            "AI verification."
        )

    # 7. Return complete verification report

    return {
        "filename": image_path.name,

        "declared_category": declared_category,

        "predicted_product": predicted_product,

        "predicted_category": predicted_category,

        "category_match": category_match,

        "category_score": category_score,

        "classification_report": classification_report,

        "image_quality": quality_report,

        "duplicate_report": duplicate_report,

        "condition_report": condition_report,

        "web_report": web_report,

        "issues": rejection_reasons + issues,

        "final_decision": final_decision,

        "message": message
    }
