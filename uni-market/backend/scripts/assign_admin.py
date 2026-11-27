
from app.firebase_admin_config import auth


ADMIN_EMAIL = "aditigupta.cy26@rvce.edu.in"


def assign_admin():

    print("=" * 45)
    print("UNI-MARKET ADMIN ASSIGNMENT")
    print("=" * 45)

    try:

        user = auth.get_user_by_email(ADMIN_EMAIL)

        if not user.email_verified:
            print("ERROR: Email is not verified.")
            return

        if user.disabled:
            print("ERROR: Account is disabled.")
            return

        print("Authorized administrator:", ADMIN_EMAIL)
        print("Email verified:", user.email_verified)

        confirmation = input(
            "Type YES to confirm administrator assignment: "
        )

        if confirmation != "YES":
            print("Assignment cancelled.")
            return

        existing_claims = user.custom_claims or {}

        auth.set_custom_user_claims(
            user.uid,
            {
                **existing_claims,
                "admin": True
            }
        )

        updated_user = auth.get_user(user.uid)

        print("\nADMIN ASSIGNMENT SUCCESSFUL")
        print("Custom claims:", updated_user.custom_claims)
        print("Log out and log in again.")

    except auth.UserNotFoundError:
        print("ERROR: Authorized account not found.")

    except Exception as error:
        print("ADMIN ASSIGNMENT FAILED")
        print(error)


if __name__ == "__main__":
    assign_admin()
