
import torch

from PIL import Image
from .clip_model import load_clip_model, DEVICE


CONDITION_LABELS = [
    "a product in excellent condition, looking new",
    "a product in good condition with minor signs of use",
    "a used product with visible scratches and wear",
    "a damaged product with cracks or broken parts",
    "a product with stains, dirt or discoloration",
    "a severely damaged and unusable product"
]


CONDITION_NAMES = [
    "Excellent",
    "Good",
    "Visible Wear",
    "Damaged",
    "Stains or Discoloration",
    "Severely Damaged"
]


def assess_product_condition(image_path):

    model, processor = load_clip_model()

    with Image.open(image_path) as source:
        image = source.convert("RGB")

    inputs = processor(
        text=CONDITION_LABELS,
        images=image,
        return_tensors="pt",
        padding=True
    ).to(DEVICE)

    with torch.inference_mode():
        outputs = model(**inputs)

    scores = outputs.logits_per_image.softmax(
        dim=1
    )[0]

    ranked_indices = torch.argsort(
        scores,
        descending=True
    ).tolist()

    predictions = []

    for index in ranked_indices:

        predictions.append({
            "condition": CONDITION_NAMES[index],
            "description": CONDITION_LABELS[index],
            "score": round(scores[index].item(), 4)
        })

    best_index = ranked_indices[0]

    predicted_condition = CONDITION_NAMES[best_index]

    confidence = scores[best_index].item()

    # Combine similar condition categories

    favourable_score = (
        scores[0].item()
        + scores[1].item()
    )

    wear_score = scores[2].item()

    damage_score = (
        scores[3].item()
        + scores[5].item()
    )

    stain_score = scores[4].item()

    issues = []
    advisories = []

    # Significant visible damage

    if damage_score >= 0.35 or best_index in [3, 5]:

        decision = "MANUAL_REVIEW"

        issues.append(
            "POSSIBLE_SIGNIFICANT_DAMAGE"
        )

    # Good or excellent condition

    elif favourable_score >= 0.65:

        decision = "CONDITION_CHECK_PASSED"

    # Normal wear is acceptable for used products

    elif best_index == 2:

        decision = "CONDITION_CHECK_PASSED"

        advisories.append(
            "PRODUCT_SHOWS_VISIBLE_WEAR"
        )

    # Possible stains or discoloration

    elif best_index == 4:

        decision = "MANUAL_REVIEW"

        issues.append(
            "POSSIBLE_STAINS_OR_DISCOLORATION"
        )

    # Uncertain condition

    else:

        decision = "MANUAL_REVIEW"

        issues.append(
            "UNCERTAIN_PRODUCT_CONDITION"
        )

    return {
        "predicted_condition": predicted_condition,
        "description": CONDITION_LABELS[best_index],
        "similarity_score": round(confidence, 4),
        "favourable_score": round(favourable_score, 4),
        "damage_score": round(damage_score, 4),
        "wear_score": round(wear_score, 4),
        "stain_score": round(stain_score, 4),
        "scores": predictions,
        "issues": issues,
        "advisories": advisories,
        "decision": decision
    }
