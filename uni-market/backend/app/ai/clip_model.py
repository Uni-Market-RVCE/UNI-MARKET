
import torch

from functools import lru_cache
from PIL import Image
from transformers import CLIPModel, CLIPProcessor


MODEL_NAME = "openai/clip-vit-base-patch32"

DEVICE = "cpu"


# Uni-Market supported product categories

CATEGORIES = [
    "calculator",
    "textbook",
    "notebook",
    "laboratory coat",
    "geometry box",
    "backpack",
    "water bottle",
    "engineering drawing tools",
    "scientific instrument",
    "yoga mat",
    "other miscellaneous product"
]



CANDIDATE_LABELS = [
    "a photograph of a scientific calculator with an LCD screen, numeric keypad and mathematical function buttons",

    "a photograph of a printed educational textbook with a book cover and bound pages",

    "a photograph of a ruled or blank paper notebook used for writing notes",

    "a photograph of a white laboratory coat worn by science and engineering students",

    "a photograph of a geometry instrument box containing a compass, divider, ruler and protractor",

    "a photograph of a student backpack with shoulder straps, zippers and storage compartments",

    "a photograph of a reusable water bottle with a screw cap",

    "a photograph of engineering drawing instruments such as T-squares, set squares, drafting rulers and drawing compasses",

    "a photograph of scientific laboratory measuring instruments and experimental equipment",

    "a photograph of a rolled or unfolded rectangular foam yoga mat used for yoga, exercise and physical education",

    "a photograph of a miscellaneous object that does not belong to the other product categories"
]



# Load the model only once per process

@lru_cache(maxsize=1)
def load_clip_model():

    print("Loading Uni-Market CLIP model...")

    model = CLIPModel.from_pretrained(
        MODEL_NAME
    ).to(DEVICE)

    processor = CLIPProcessor.from_pretrained(
        MODEL_NAME
    )

    model.eval()

    print("CLIP model loaded successfully!")
    print("Running on:", DEVICE)

    return model, processor


# Classify an uploaded product image

def classify_product(image_path):

    model, processor = load_clip_model()

    with Image.open(image_path) as source:
        image = source.convert("RGB")

    inputs = processor(
        text=CANDIDATE_LABELS,
        images=image,
        return_tensors="pt",
        padding=True
    ).to(DEVICE)

    with torch.inference_mode():
        outputs = model(**inputs)

    probabilities = (
        outputs.logits_per_image.softmax(dim=1)[0]
    )

    top_results = torch.topk(probabilities, k=5)

    predictions = []

    for score, index in zip(
        top_results.values,
        top_results.indices
    ):

        predictions.append({
            "category": CATEGORIES[index.item()],
            "similarity_score": round(score.item(), 4)
        })

    return {
        "predicted_category": predictions[0]["category"],
        "similarity_score": predictions[0]["similarity_score"],
        "top_predictions": predictions
    }
