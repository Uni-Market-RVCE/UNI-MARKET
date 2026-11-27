
import cv2
import numpy as np


def check_image_quality(image_path):

    # Load the uploaded image

    image = cv2.imread(str(image_path))

    if image is None:
        return {
            "status": "INVALID_IMAGE",
            "reason": "Unable to read image"
        }

    # Measure image dimensions

    height, width = image.shape[:2]

    # Convert to grayscale

    gray = cv2.cvtColor(
        image,
        cv2.COLOR_BGR2GRAY
    )

    # Measure image sharpness

    blur_score = cv2.Laplacian(
        gray,
        cv2.CV_64F
    ).var()

    # Measure average brightness

    brightness = np.mean(gray)

    issues = []

    # Check image resolution

    if width < 300 or height < 300:
        issues.append(
            "Image resolution is too low"
        )

    # Check image blurriness

    if blur_score < 50:
        issues.append(
            "Image may be blurry"
        )

    # Check image lighting

    if brightness < 40:
        issues.append(
            "Image may be too dark"
        )

    elif brightness > 220:
        issues.append(
            "Image may be overexposed"
        )

    # Generate final quality decision

    if issues:
        status = "MANUAL_REVIEW"
    else:
        status = "QUALITY_CHECK_PASSED"

    return {
        "status": status,
        "width": width,
        "height": height,
        "blur_score": round(float(blur_score), 2),
        "brightness": round(float(brightness), 2),
        "issues": issues
    }
