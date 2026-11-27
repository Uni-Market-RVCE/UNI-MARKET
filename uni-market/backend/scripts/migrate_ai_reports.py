
from app.firebase_admin_config import db
from firebase_admin import firestore


def migrate_reports():

    print("=" * 45)
    print("UNI-MARKET AI REPORT MIGRATION")
    print("=" * 45)

    migrated = 0
    skipped = 0
    failed = 0

    products = db.collection("products").stream()

    for snapshot in products:

        product_ref = snapshot.reference

        report_ref = db.collection(
            "verificationReports"
        ).document(snapshot.id)

        @firestore.transactional
        def migrate_product(transaction):

            current = product_ref.get(
                transaction=transaction
            )

            if not current.exists:
                return False

            product = current.to_dict()
            report = product.get("aiReport")

            if report is None:
                return False

            transaction.set(
                report_ref,
                {
                    "productId": current.id,
                    "sellerId": product.get("sellerId"),
                    "report": report,
                    "migratedAt": firestore.SERVER_TIMESTAMP
                },
                merge=True
            )

            transaction.update(
                product_ref,
                {
                    "aiReport": firestore.DELETE_FIELD
                }
            )

            return True

        try:

            result = migrate_product(db.transaction())

            if result:

                migrated += 1

                print(
                    "MIGRATED:",
                    snapshot.id
                )

            else:

                skipped += 1

                print(
                    "SKIPPED:",
                    snapshot.id
                )

        except Exception as error:

            failed += 1

            print(
                "FAILED:",
                snapshot.id,
                str(error)
            )

    print("\nMIGRATION SUMMARY")
    print("Migrated:", migrated)
    print("Skipped:", skipped)
    print("Failed:", failed)


if __name__ == "__main__":
    migrate_reports()
