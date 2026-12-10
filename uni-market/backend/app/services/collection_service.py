from app.services.locker_payment_service import require_verified_deposit
from fastapi import HTTPException
from firebase_admin import firestore

from app.firebase_admin_config import db
from app.models.locker import LOCKER_ID
from app.services.hardware_service import ensure_collection_mode
from app.services.locker_payment_service import verified_inspection_execution


def validate_paid_collection(
    transaction,
    product_id,
    buyer_id,
    expected_status="PAID_AWAITING_COLLECTION",
):

    policy = ensure_collection_mode()

    locker_ref = db.collection(
        "lockers"
    ).document(LOCKER_ID)

    product_ref = db.collection(
        "products"
    ).document(product_id)

    session_ref = db.collection(
        "checkoutSessions"
    ).document(product_id)

    locker = locker_ref.get(
        transaction=transaction
    ).to_dict() or {}

    product = product_ref.get(
        transaction=transaction
    ).to_dict() or {}

    session = session_ref.get(
        transaction=transaction
    ).to_dict() or {}

    if not product:
        raise HTTPException(
            404, "Product not found."
        )

    if locker.get("buyerId") != buyer_id:
        raise HTTPException(
            403, "Unauthorized collection."
        )

    if (
        locker.get("status") != expected_status
        or locker.get("productId") != product_id
        or locker.get("lockerId") != LOCKER_ID
        or locker.get("sellerId") != product.get("sellerId")
        or locker.get("sellerId") == buyer_id
        or product.get("lockerId") != LOCKER_ID
        or product.get("lockerStatus") != expected_status
        or product.get("availabilityStatus") != "SOLD"
        or product.get("depositConfirmed") is not True
    ):
        raise HTTPException(
            409, "Invalid collection allocation."
        )

    if (
        expected_status == "PAID_AWAITING_COLLECTION"
        and locker.get("activeCommandId")
    ):
        raise HTTPException(
            409, "Another hardware command exists."
        )

    payment_id = locker.get("paymentId")
    order_id = locker.get("orderId")
    inspection_id = locker.get("inspectionId")

    if not all([
        payment_id,
        order_id,
        inspection_id,
    ]):
        raise HTTPException(
            409, "Payment allocation incomplete."
        )

    if (
        session.get("state") != "PAID"
        or session.get("buyerId") != buyer_id
        or session.get("sellerId") != locker.get("sellerId")
        or session.get("productId") != product_id
        or session.get("receipt") != order_id
        or session.get("paymentId") != payment_id
        or session.get("inspectionId") != inspection_id
        or session.get("lockerRequired") is not True
        or session.get("lockerId") != LOCKER_ID
        or not session.get("gatewayOrder")
    ):
        raise HTTPException(
            409, "Checkout payment not verified."
        )

    order_ref = db.collection(
        "orders"
    ).document(order_id)

    payment_ref = db.collection(
        "payments"
    ).document(payment_id)

    order = order_ref.get(
        transaction=transaction
    ).to_dict() or {}

    payment = payment_ref.get(
        transaction=transaction
    ).to_dict() or {}

    amount = session.get("amount")

    if type(amount) is not int or amount <= 0:
        raise HTTPException(
            409, "Invalid payment amount."
        )

    if (
        order.get("status") != "PAID"
        or order.get("buyerId") != buyer_id
        or order.get("sellerId") != locker.get("sellerId")
        or order.get("productId") != product_id
        or order.get("paymentId") != payment_id
        or order.get("amount") != amount
        or order.get("currency") != "INR"
    ):
        raise HTTPException(
            409, "Order verification failed."
        )

    if (
        payment.get("status") != "captured"
        or payment.get("orderId") != order_id
        or payment.get("gatewayOrder") != session.get("gatewayOrder")
        or payment.get("amount") != amount
        or payment.get("testMode") is not True
    ):
        raise HTTPException(
            409, "Captured payment verification failed."
        )

    require_verified_deposit(transaction, locker, product)

    if policy.physical_actuation:
        if any("simulationFixture" in record for record in (session, order, payment)):
            raise HTTPException(409, "Simulation records cannot authorize physical collection.")
        if not (
            payment_id.startswith("pay_")
            and session["gatewayOrder"].startswith("order_")
        ):
            raise HTTPException(409, "Invalid gateway payment identifiers.")
        inspection = db.collection("hardwareCommands").document(
            inspection_id
        ).get(transaction=transaction).to_dict() or {}
        if not (
            verified_inspection_execution(inspection)
            and inspection.get("commandId") == inspection_id
            and inspection.get("requestedBy") == buyer_id
            and inspection.get("productId") == product_id
            and inspection.get("lockerId") == LOCKER_ID
        ):
            raise HTTPException(409, "Physical inspection not verified.")

    return {
        "locker_ref": locker_ref,
        "product_ref": product_ref,
        "locker": locker,
        "product": product,
        "payment_id": payment_id,
        "order_id": order_id,
    }


def request_collection(
    product_id,
    buyer_id,
    at_locker,
):
    from app.services.hardware_service import (
        gateway_is_online,
        create_collection_command,
    )

    policy = ensure_collection_mode()

    if at_locker is not True:
        raise HTTPException(
            400, "Confirm that you are at the locker."
        )

    if not gateway_is_online():
        raise HTTPException(
            503, "Locker gateway is offline."
        )

    command_ref = db.collection(
        "hardwareCommands"
    ).document()

    @firestore.transactional
    def run(transaction):

        allocation = validate_paid_collection(
            transaction,
            product_id,
            buyer_id,
        )

        command_id = create_collection_command(
            transaction,
            command_ref,
            product_id,
            buyer_id,
            allocation["payment_id"],
            allocation["order_id"],
        )

        transaction.update(
            allocation["locker_ref"],
            {
                "status": "COLLECTION_PENDING",
                "activeCommandId": command_id,
                "collectionCommandId": command_id,
                "updatedAt": firestore.SERVER_TIMESTAMP,
            },
        )

        transaction.update(
            allocation["product_ref"],
            {
                "lockerStatus": "COLLECTION_PENDING",
            },
        )

        return {
            "lockerId": LOCKER_ID,
            "productId": product_id,
            "commandId": command_id,
            "status": "COLLECTION_PENDING",
            "physicalActuation": policy.physical_actuation,
        }

    return run(db.transaction())


def confirm_collection(
    product_id,
    buyer_id,
    item_collected,
    locker_secured,
):

    policy = ensure_collection_mode()

    if item_collected is not True or locker_secured is not True:
        raise HTTPException(
            400, "Confirm product collection and locker security."
        )

    @firestore.transactional
    def run(transaction):

        allocation = validate_paid_collection(
            transaction,
            product_id,
            buyer_id,
            expected_status="COLLECTION_PENDING",
        )

        locker = allocation["locker"]

        command_id = locker.get("activeCommandId")

        if (
            not command_id
            or command_id != locker.get("collectionCommandId")
        ):
            raise HTTPException(
                409, "Collection command missing."
            )

        command_ref = db.collection(
            "hardwareCommands"
        ).document(command_id)

        command = command_ref.get(
            transaction=transaction
        ).to_dict() or {}

        from app.services.hardware_service import (
            valid_command_allocation,
        )

        if (
            not valid_command_allocation(locker, command)
            or command.get("status") != "COMPLETED"
            or command.get("simulated") is not (not policy.physical_actuation)
            or not command.get("completedAt")
        ):
            raise HTTPException(
                409, "Collection command not completed."
            )

        order_ref = db.collection(
            "orders"
        ).document(allocation["order_id"])

        # Preserve purchase history.

        transaction.update(order_ref, {
            "collectionStatus": "COLLECTED",
            "collectedAt": firestore.SERVER_TIMESTAMP,
            "collectionConfirmedBy": buyer_id,
            "collectionCommandId": command_id,
            "collectionMode": policy.mode,
        })

        # Product remains sold.

        transaction.update(
            allocation["product_ref"],
            {
                "availabilityStatus": "SOLD",
                "lockerStatus": "COLLECTED",
                "lockerId": None,
                "collectionConfirmed": True,
                "collectedAt": firestore.SERVER_TIMESTAMP,
            },
        )

        # Release the locker for the next seller.

        transaction.update(
            allocation["locker_ref"],
            {
                "status": "AVAILABLE",
                "productId": None,
                "sellerId": None,
                "buyerId": None,
                "orderId": None,
                "paymentId": None,
                "inspectionId": None,
                "activeCommandId": None,
                "collectionCommandId": None,
                "reservedAt": None,
                "depositedAt": None,
                "depositConfirmedBy": None,
                "depositCommandId": None,
                "depositExecutionMode": None,
                "depositPhysicalActuation": None,
                "paidAt": None,
                "confirmationMethod": None,
                "lastCollectionAt": firestore.SERVER_TIMESTAMP,
                "updatedAt": firestore.SERVER_TIMESTAMP,
            },
        )

        return {
            "lockerId": LOCKER_ID,
            "productId": product_id,
            "collectionStatus": "COLLECTED",
            "lockerStatus": "AVAILABLE",
            "physicalActuation": policy.physical_actuation,
        }

    return run(db.transaction())
