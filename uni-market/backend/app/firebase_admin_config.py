import firebase_admin

from firebase_admin import credentials
from firebase_admin import firestore
from firebase_admin import auth

from google.auth.credentials import AnonymousCredentials
from google.cloud import firestore as google_firestore

from app.environment import (
    IS_HARDWARE_DEVELOPMENT,
    FIREBASE_PROJECT_ID,
    validate_environment,
)


validate_environment()


class EmulatorCredentials(credentials.Base):

    def get_credential(self):
        return AnonymousCredentials()


try:

    firebase_app = firebase_admin.get_app()

except ValueError:

    if IS_HARDWARE_DEVELOPMENT:

        cred = EmulatorCredentials()

    else:

        cred = credentials.ApplicationDefault()

    firebase_app = firebase_admin.initialize_app(
        cred,
        {
            "projectId": FIREBASE_PROJECT_ID
        }
    )


if firebase_app.project_id != FIREBASE_PROJECT_ID:

    raise RuntimeError(
        "Firebase project mismatch. Startup blocked."
    )


if IS_HARDWARE_DEVELOPMENT:

    db = google_firestore.Client(
        project=FIREBASE_PROJECT_ID,
        credentials=AnonymousCredentials()
    )

else:

    db = firestore.client(app=firebase_app)
