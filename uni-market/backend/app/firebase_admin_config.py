
import firebase_admin

from firebase_admin import credentials
from firebase_admin import firestore
from firebase_admin import auth


# Initialize Firebase Admin SDK

if not firebase_admin._apps:

    cred = credentials.ApplicationDefault()

    firebase_admin.initialize_app(
        cred,
        {
            "projectId": "uni-market-465b7"
        }
    )


# Firestore database connection

db = firestore.client()
