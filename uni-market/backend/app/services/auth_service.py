
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from app.firebase_admin_config import auth


security = HTTPBearer(auto_error=False)


# Verify Firebase authentication

def verify_student(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):

    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Please log in to continue."
        )

    try:

        decoded_token = auth.verify_id_token(
            credentials.credentials,
            check_revoked=True
        )

    except Exception:

        raise HTTPException(
            status_code=401,
            detail="Invalid or expired authentication token."
        )

    email = decoded_token.get("email", "").lower()

    email_verified = decoded_token.get(
        "email_verified",
        False
    )

    # Only RVCE students are allowed

    if not email.endswith("@rvce.edu.in"):

        raise HTTPException(
            status_code=403,
            detail="Only RVCE student accounts are allowed."
        )

    # Email verification is mandatory

    if not email_verified:

        raise HTTPException(
            status_code=403,
            detail="Please verify your RVCE email address."
        )

    return decoded_token


# Verify administrator permissions

def verify_admin(student: dict = Depends(verify_student)):

    if (
        student.get("admin") is not True
        or student.get("email", "").lower()
        != "aditigupta.cy26@rvce.edu.in"
    ):
        raise HTTPException(
            status_code=403,
            detail="Administrator access required."
        )

    return student
