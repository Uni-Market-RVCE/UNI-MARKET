
from pathlib import Path

from .clip_model import classify_product
from .image_quality import check_image_quality
from .condition_detection import assess_product_condition
from .duplicate_detection import check_historical_duplicates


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


MISMATCH_THRESHOLD = 0.90
MATCH_THRESHOLD = 0.60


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

    # 5. Determine final verification decision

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

    # 6. Return complete verification report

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

        "issues": rejection_reasons + issues,

        "final_decision": final_decision,

        "message": message
    }
