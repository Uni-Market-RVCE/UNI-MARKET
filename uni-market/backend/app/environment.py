import os


APP_ENV = os.getenv(
    "UNI_MARKET_ENV", "production"
).strip().lower()

if APP_ENV not in {
    "production",
    "hardware-development"
}:
    raise RuntimeError(
        f"Unsupported application environment: {APP_ENV}"
    )


IS_HARDWARE_DEVELOPMENT = (
    APP_ENV == "hardware-development"
)

CLOUD_PROJECT_ID = "uni-market-465b7"

DEMO_PROJECT_ID = "demo-uni-market-hardware"

FIREBASE_PROJECT_ID = (
    DEMO_PROJECT_ID
    if IS_HARDWARE_DEVELOPMENT
    else CLOUD_PROJECT_ID
)

PAYMENTS_ENABLED = not IS_HARDWARE_DEVELOPMENT


def validate_environment():

    if IS_HARDWARE_DEVELOPMENT:

        required = {
            "GCLOUD_PROJECT": DEMO_PROJECT_ID,
            "FIRESTORE_EMULATOR_HOST": "127.0.0.1:8080",
            "FIREBASE_AUTH_EMULATOR_HOST": "127.0.0.1:9099",
        }

        for key, expected in required.items():

            if os.getenv(key) != expected:
                raise RuntimeError(
                    f"Unsafe development configuration: {key}"
                )

        forbidden = [
            "GOOGLE_APPLICATION_CREDENTIALS",
            "RAZORPAY_KEY_ID",
            "RAZORPAY_KEY_SECRET",
        ]

        for key in forbidden:

            if os.getenv(key):
                raise RuntimeError(
                    f"Cloud credential detected: {key}"
                )

        if os.getenv(
            "PHYSICAL_ACTUATION_ENABLED", "false"
        ).strip().lower() != "false":

            raise RuntimeError(
                "Physical actuation is forbidden "
                "in hardware development."
            )

    else:

        for key in [
            "FIRESTORE_EMULATOR_HOST",
            "FIREBASE_AUTH_EMULATOR_HOST",
        ]:

            if os.getenv(key):
                raise RuntimeError(
                    f"Emulator configuration detected "
                    f"in production: {key}"
                )

        if os.getenv("GCLOUD_PROJECT") == DEMO_PROJECT_ID:
            raise RuntimeError(
                "Demo project detected in production."
            )


validate_environment()
