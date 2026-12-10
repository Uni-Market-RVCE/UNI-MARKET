from app.runtime_policy import get_execution_policy
from app.services.deposit_provenance import valid_deposit_provenance
from app.environment import IS_HARDWARE_DEVELOPMENT
from app.execution_policy import SIMULATION_POLICY, PHYSICAL_POLICY

from fastapi import HTTPException
from firebase_admin import firestore

from app.firebase_admin_config import db
from app.models.locker import LOCKER_ID


def verified_inspection_execution(command):

    policy = get_execution_policy()

    return (
        policy.matches_command(command)
        and command.get("simulated")
            is (not policy.physical_actuation)
        and bool(command.get("completedAt"))
        and command.get("status") == "COMPLETED"
        and command.get("purpose") == "BUYER_INSPECTION"
        and command.get("lockNumber") == 1
    )


def require_verified_deposit(transaction, locker, product):

    policy = get_execution_policy()

    command_id = locker.get("depositCommandId")

    if not command_id:
        raise HTTPException(
            409, "Verified deposit required."
        )

    command = db.collection(
        "hardwareCommands"
    ).document(command_id).get(
        transaction=transaction
    ).to_dict() or {}

    if not valid_deposit_provenance(
        locker, product, command, policy
    ):
        raise HTTPException(
            409, "Deposit execution could not be verified."
        )


def validate_inspection(
    transaction,
    product_id,
    product,
    buyer_id,
    inspection_id,
):
    locker_ref = db.collection(
        "lockers"
    ).document(LOCKER_ID)

    locker = locker_ref.get(
        transaction=transaction
    ).to_dict() or {}

    if not inspection_id:
        raise HTTPException(
            400, "Inspection confirmation required."
        )

    if locker.get("buyerId") != buyer_id:
        raise HTTPException(
            403, "Unauthorized buyer."
        )

    if (
        locker.get("status") != "INSPECTION_ACTIVE"
        or locker.get("productId") != product_id
        or locker.get("inspectionId") != inspection_id
        or locker.get("sellerId") != product.get("sellerId")
        or locker.get("sellerId") == buyer_id
        or locker.get("activeCommandId")
        or locker.get("orderId")
        or product.get("lockerId") != LOCKER_ID
        or product.get("lockerStatus") != "INSPECTION_ACTIVE"
        or product.get("depositConfirmed") is not True
        or product.get("verificationStatus") != "APPROVED"
        or product.get("availabilityStatus") != "AVAILABLE"
    ):
        raise HTTPException(
            409, "No valid active inspection."
        )

    command_ref = db.collection(
        "hardwareCommands"
    ).document(inspection_id)

    command = command_ref.get(
        transaction=transaction
    ).to_dict() or {}

    if (
        not verified_inspection_execution(command)
        or command.get("purpose") != "BUYER_INSPECTION"
        or command.get("requestedBy") != buyer_id
        or command.get("productId") != product_id
        or command.get("lockerId") != LOCKER_ID
        or command.get("lockNumber") != 1
    ):
        raise HTTPException(
            409, "Inspection command not verified."
        )

    require_verified_deposit(transaction, locker, product)

    return locker_ref


def mark_payment_pending(
    transaction,
    locker_ref,
    product_ref,
    receipt,
):
    transaction.update(locker_ref, {
        "status": "PAYMENT_PENDING",
        "orderId": receipt,
        "updatedAt": firestore.SERVER_TIMESTAMP,
    })

    transaction.update(product_ref, {
        "availabilityStatus": "PAYMENT_PENDING",
        "lockerStatus": "PAYMENT_PENDING",
    })


def validate_payment_allocation(
    transaction,
    session,
    product,
):
    locker_ref = db.collection(
        "lockers"
    ).document(LOCKER_ID)

    locker = locker_ref.get(
        transaction=transaction
    ).to_dict() or {}

    if (
        locker.get("status") != "PAYMENT_PENDING"
        or locker.get("productId") != session.get("productId")
        or locker.get("buyerId") != session.get("buyerId")
        or locker.get("sellerId") != session.get("sellerId")
        or locker.get("inspectionId") != session.get("inspectionId")
        or locker.get("orderId") != session.get("receipt")
        or locker.get("activeCommandId")
        or product.get("sellerId") != session.get("sellerId")
        or product.get("lockerId") != LOCKER_ID
        or product.get("lockerStatus") != "PAYMENT_PENDING"
        or product.get("availabilityStatus") != "PAYMENT_PENDING"
        or product.get("depositConfirmed") is not True
    ):
        raise HTTPException(
            409,
            "Payment allocation requires administrator review."
        )

    require_verified_deposit(transaction, locker, product)

    inspection_id = session.get("inspectionId")

    if not inspection_id:
        raise HTTPException(409, "Inspection missing.")

    command = db.collection(
        "hardwareCommands"
    ).document(inspection_id).get(
        transaction=transaction
    ).to_dict() or {}

    if (
        not verified_inspection_execution(command)
        or command.get("requestedBy") != session.get("buyerId")
        or command.get("productId") != session.get("productId")
        or command.get("lockerId") != LOCKER_ID
        or command.get("commandId") != inspection_id
    ):
        raise HTTPException(
            409, "Payment inspection verification failed."
        )

    return locker_ref


def mark_paid_awaiting_collection(
    transaction,
    locker_ref,
    product_ref,
    payment_id,
):
    transaction.update(locker_ref, {
        "status": "PAID_AWAITING_COLLECTION",
        "paymentId": payment_id,
        "paidAt": firestore.SERVER_TIMESTAMP,
        "updatedAt": firestore.SERVER_TIMESTAMP,
    })

    transaction.update(product_ref, {
        "availabilityStatus": "SOLD",
        "lockerStatus": "PAID_AWAITING_COLLECTION",
    })