from app.runtime_policy import get_execution_policy, require_execution_policy
from app.execution_policy import SIMULATION_POLICY

import secrets

from app.models.locker import LockerStatus

from app.hardware_config import (
    HARDWARE_INTEGRATION_ENABLED,
    GATEWAY_HEARTBEAT_TIMEOUT_SECONDS,
)
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from firebase_admin import firestore

from app.firebase_admin_config import db

from app.models.locker import (
    LOCKER_ID,
    HardwareCommandStatus,
    AccessPurpose,
)

from app.hardware_config import (
    COMMAND_EXPIRY_SECONDS,
    LOCK_1_DURATION_SECONDS,
    LOCK_1_COMMAND,
    PHYSICAL_ACTUATION_ENABLED,
)

from app.environment import IS_HARDWARE_DEVELOPMENT, FIREBASE_PROJECT_ID, PAYMENTS_ENABLED


def create_lock1_command(
    transaction,
    command_ref,
    product_id,
    requested_by,
    purpose,
):

    ensure_execution_mode()

    if purpose not in (
        AccessPurpose.SELLER_DEPOSIT,
        AccessPurpose.BUYER_INSPECTION,
    ):
        raise HTTPException(
            400, "Invalid Lock 1 access purpose."
        )

    now = datetime.now(timezone.utc)

    command = {
        "commandId": command_ref.id,
        "lockerId": LOCKER_ID,
        "productId": product_id,
        "requestedBy": requested_by,
        "purpose": purpose.value,
        "lockNumber": 1,
        "command": LOCK_1_COMMAND,
        "durationSeconds": LOCK_1_DURATION_SECONDS,
        "status": HardwareCommandStatus.PENDING.value,
        "executionMode": get_execution_policy().execution_mode,
        "physicalActuation": get_execution_policy().physical_actuation,
        "createdAt": firestore.SERVER_TIMESTAMP,
        "expiresAt": now + timedelta(
            seconds=COMMAND_EXPIRY_SECONDS
        ),
        "claimedAt": None,
        "acknowledgedAt": None,
        "completedAt": None,
    }

    transaction.set(command_ref, command)

    return command_ref.id


def create_deposit_command(
    transaction,
    command_ref,
    product_id,
    seller_id,
):

    return create_lock1_command(
        transaction,
        command_ref,
        product_id,
        seller_id,
        AccessPurpose.SELLER_DEPOSIT,
    )


def create_inspection_command(
    transaction,
    command_ref,
    product_id,
    buyer_id,
):

    return create_lock1_command(
        transaction,
        command_ref,
        product_id,
        buyer_id,
        AccessPurpose.BUYER_INSPECTION,
    )
def ensure_execution_mode():
    try:
        policy = get_execution_policy()
    except RuntimeError as exc:
        raise HTTPException(
            503, "Execution policy unavailable."
        ) from exc

    development_allowed = (
        IS_HARDWARE_DEVELOPMENT
        and not PAYMENTS_ENABLED
        and not PHYSICAL_ACTUATION_ENABLED
        and policy.mode in ("SIMULATION", "PHYSICAL_TEST")
    )
    physical_allowed = (
        not IS_HARDWARE_DEVELOPMENT
        and PAYMENTS_ENABLED
        and PHYSICAL_ACTUATION_ENABLED
        and policy.mode == "PHYSICAL"
        and policy.physical_actuation is True
    )
    if db.project != FIREBASE_PROJECT_ID or not (
        development_allowed or physical_allowed
    ):
        raise HTTPException(503, "Execution unavailable.")

    return policy


def ensure_simulation_mode():
    policy = ensure_execution_mode()

    if policy.mode != "SIMULATION":
        raise HTTPException(
            503, "Simulation-only operation."
        )

    return policy


def ensure_collection_mode():
    policy = ensure_execution_mode()
    if not policy.permits("BUYER_COLLECTION"):
        raise HTTPException(503, "Collection unavailable in this mode.")
    return policy


def gateway_heartbeat():

    ensure_execution_mode()

    ref = db.collection("hardwareGateways").document(
        LOCKER_ID
    )

    ref.set({
        "lockerId": LOCKER_ID,
        "mode": get_execution_policy().mode,
        "physicalActuation": get_execution_policy().physical_actuation,
        "lastHeartbeatAt": firestore.SERVER_TIMESTAMP,
    }, merge=True)

    return {
        "status": "HEARTBEAT_ACCEPTED",
        "mode": get_execution_policy().mode,
        "physicalActuation": get_execution_policy().physical_actuation,
    }


def gateway_is_online():
    try:
        policy = ensure_execution_mode()
    except HTTPException:
        return False

    snapshot = db.collection(
        "hardwareGateways"
    ).document(LOCKER_ID).get()

    data = snapshot.to_dict() or {}
    heartbeat = data.get("lastHeartbeatAt")

    if not heartbeat:
        return False

    if snapshot.read_time is None:
        return False

    age = (
        snapshot.read_time - heartbeat
    ).total_seconds()

    return (
        data.get("mode") == policy.mode
        and data.get("physicalActuation")
            is policy.physical_actuation
        and 0 <= age <= GATEWAY_HEARTBEAT_TIMEOUT_SECONDS
    )


def mark_command_problem(
    transaction,
    locker_ref,
    command_ref,
    product_ref,
    status,
):

    transaction.update(command_ref, {
        "status": status,
        "resolvedAt": firestore.SERVER_TIMESTAMP,
    })

    transaction.update(locker_ref, {
        "status": LockerStatus.REVIEW_REQUIRED.value,
        "updatedAt": firestore.SERVER_TIMESTAMP,
    })

    if product_ref is not None:
        transaction.update(product_ref, {
            "lockerStatus": LockerStatus.REVIEW_REQUIRED.value,
        })

def valid_lock1_allocation(locker, command):

    purpose = command.get("purpose")

    if purpose == "SELLER_DEPOSIT":

        expected_user = locker.get("sellerId")
        expected_status = "DEPOSIT_PENDING"

    elif purpose == "BUYER_INSPECTION":

        expected_user = locker.get("buyerId")
        expected_status = "INSPECTION_PENDING"

    else:
        return False

    return (
        bool(expected_user)
        and command.get("lockerId") == LOCKER_ID
        and command.get("productId")
        == locker.get("productId")
        and command.get("requestedBy")
        == expected_user
        and locker.get("status") == expected_status
        and command.get("command") == LOCK_1_COMMAND
        and command.get("lockNumber") == 1
        and command.get("durationSeconds")
        == LOCK_1_DURATION_SECONDS
        and get_execution_policy().matches_command(command)
    )
def valid_command_allocation(locker, command):

    if command.get("purpose") != "BUYER_COLLECTION":
        return valid_lock1_allocation(locker, command)

    from app.hardware_config import (
        LOCK_2_COMMAND,
        LOCK_2_DURATION_SECONDS,
    )

    return (
        locker.get("status") == "COLLECTION_PENDING"
        and bool(locker.get("buyerId"))
        and locker.get("buyerId") != locker.get("sellerId")
        and command.get("requestedBy") == locker.get("buyerId")
        and command.get("lockerId") == LOCKER_ID
        and command.get("productId") == locker.get("productId")
        and command.get("commandId") == locker.get("activeCommandId")
        and command.get("commandId") == locker.get("collectionCommandId")
        and bool(locker.get("paymentId"))
        and command.get("paymentId") == locker.get("paymentId")
        and bool(locker.get("orderId"))
        and command.get("orderId") == locker.get("orderId")
        and command.get("command") == LOCK_2_COMMAND
        and command.get("lockNumber") == 2
        and command.get("durationSeconds") == LOCK_2_DURATION_SECONDS
        and get_execution_policy().matches_command(command)
    )


def revalidate_collection_payment(transaction, command):

    from app.services.collection_service import (
        validate_paid_collection,
    )

    allocation = validate_paid_collection(
        transaction,
        command["productId"],
        command["requestedBy"],
        expected_status="COLLECTION_PENDING",
    )

    if (
        allocation["payment_id"] != command.get("paymentId")
        or allocation["order_id"] != command.get("orderId")
    ):
        raise HTTPException(
            409, "Collection payment allocation changed."
        )


def claim_next_command():

    ensure_execution_mode()

    locker_ref = db.collection("lockers").document(
        LOCKER_ID
    )

    gateway_ref = db.collection(
        "hardwareGateways"
    ).document(LOCKER_ID)

    claim_token = secrets.token_urlsafe(32)

    @firestore.transactional
    def claim(transaction):

        now = datetime.now(timezone.utc)

        gateway_snapshot = gateway_ref.get(
            transaction=transaction
        )

        gateway = gateway_snapshot.to_dict() or {}

        heartbeat = gateway.get("lastHeartbeatAt")
        heartbeat_read_time = gateway_snapshot.read_time

        if (
            not heartbeat
            or gateway.get("mode") != get_execution_policy().mode
            or gateway.get("physicalActuation")
                is not get_execution_policy().physical_actuation
            or heartbeat_read_time is None
            or not (
                0 <= (
                    heartbeat_read_time - heartbeat
                ).total_seconds()
                <= GATEWAY_HEARTBEAT_TIMEOUT_SECONDS
            )
        ):
            raise HTTPException(
                409, "Gateway heartbeat required."
            )

        locker = locker_ref.get(
            transaction=transaction
        ).to_dict() or {}

        command_id = locker.get("activeCommandId")

        if not command_id:
            return {"command": None}

        command_ref = db.collection(
            "hardwareCommands"
        ).document(command_id)

        command = command_ref.get(
            transaction=transaction
        ).to_dict() or {}

        if locker.get("status") not in (
            LockerStatus.DEPOSIT_PENDING.value,
            LockerStatus.INSPECTION_PENDING.value,
            LockerStatus.COLLECTION_PENDING.value,
        ):
            return {"command": None}

        if not valid_command_allocation(locker, command):
            raise HTTPException(
                409, "Invalid command allocation."
            )

        product_ref = db.collection(
            "products"
        ).document(command["productId"])

        product = product_ref.get(
            transaction=transaction
        ).to_dict()

        status = command.get("status")

        if status == "PENDING":

            if command.get("purpose") == "BUYER_COLLECTION":
                try:
                    revalidate_collection_payment(
                        transaction, command
                    )
                except HTTPException:
                    mark_command_problem(
                        transaction,
                        locker_ref,
                        command_ref,
                        product_ref if product else None,
                        "FAILED",
                    )
                    return {"command": None}


            if now >= command["expiresAt"]:

                mark_command_problem(
                    transaction,
                    locker_ref,
                    command_ref,
                    product_ref if product else None,
                    "EXPIRED",
                )

                return {
                    "command": None,
                    "resolution": "EXPIRED",
                }

            if (
                not product
                or product.get("sellerId") != locker.get("sellerId")
                or product.get("verificationStatus") != "APPROVED"
                or product.get("availabilityStatus") != (
                    "SOLD"
                    if command.get("purpose") == "BUYER_COLLECTION"
                    else "AVAILABLE"
                )
                or (
                    command.get("purpose") == "BUYER_INSPECTION"
                    and (
                        product.get("depositConfirmed") is not True
                        or product.get("lockerId") != LOCKER_ID
                        or product.get("lockerStatus") != "INSPECTION_PENDING"
                        or locker.get("buyerId") == locker.get("sellerId")
                    )
                )
            ):

                mark_command_problem(
                    transaction,
                    locker_ref,
                    command_ref,
                    product_ref if product else None,
                    "FAILED",
                )

                return {"command": None}

            transaction.update(command_ref, {
                "status": "CLAIMED",
                "claimToken": claim_token,
                "claimedAt": firestore.SERVER_TIMESTAMP,
                "executionDeadline": now + timedelta(
                    seconds=command["durationSeconds"] + 20
                ),
            })

            return {
                "command": {
                    "commandId": command_id,
                    "claimToken": claim_token,
                    "command": command["command"],
                    "lockNumber": command["lockNumber"],
                    "purpose": command["purpose"],
                    "durationSeconds": command["durationSeconds"],
                    "expiresAt": command["expiresAt"].isoformat(),
                    "mode": get_execution_policy().mode,
                    "physicalActuation": get_execution_policy().physical_actuation,
                }
            }

        if status in ("CLAIMED", "ACKNOWLEDGED"):

            deadline = command.get("executionDeadline")

            if deadline and now >= deadline:

                mark_command_problem(
                    transaction,
                    locker_ref,
                    command_ref,
                    product_ref if product else None,
                    "UNCERTAIN",
                )

        return {"command": None}

    return claim(db.transaction())


def report_command(command_id, claim_token, event):

    ensure_execution_mode()

    locker_ref = db.collection("lockers").document(
        LOCKER_ID
    )

    command_ref = db.collection(
        "hardwareCommands"
    ).document(command_id)

    @firestore.transactional
    def report(transaction):

        now = datetime.now(timezone.utc)

        locker = locker_ref.get(
            transaction=transaction
        ).to_dict() or {}

        command = command_ref.get(
            transaction=transaction
        ).to_dict() or {}

        if not command:
            raise HTTPException(404, "Command not found.")

        if (
            command.get("lockerId") != LOCKER_ID
            or not secrets.compare_digest(
                command.get("claimToken", ""),
                claim_token,
            )
        ):
            raise HTTPException(403, "Invalid command claim.")

        if (
            not get_execution_policy().matches_command(command)
        ):
            raise HTTPException(409, "Invalid execution mode.")

        status = command.get("status")

        if status == event:
            return {
                "status": status,
                "simulation": not get_execution_policy().physical_actuation,
                "alreadyRecorded": True,
            }

        if (
            locker.get("activeCommandId") != command_id
            or not valid_command_allocation(locker, command)
        ):
            raise HTTPException(409, "Command no longer active.")

        product_ref = db.collection(
            "products"
        ).document(command["productId"])

        product = product_ref.get(
            transaction=transaction
        ).to_dict()

        if status not in ("CLAIMED", "ACKNOWLEDGED"):
            raise HTTPException(409, "Invalid command state.")

        deadline = command.get("executionDeadline")

        if not deadline or now >= deadline:

            mark_command_problem(
                transaction,
                locker_ref,
                command_ref,
                product_ref if product else None,
                "UNCERTAIN",
            )

            return {"status": "UNCERTAIN"}

        if (
            command.get("purpose") == "BUYER_COLLECTION"
            and event in ("ACKNOWLEDGED", "COMPLETED")
        ):
            try:
                revalidate_collection_payment(
                    transaction, command
                )
            except HTTPException:
                mark_command_problem(
                    transaction,
                    locker_ref,
                    command_ref,
                    product_ref if product else None,
                    "UNCERTAIN",
                )
                return {"status": "UNCERTAIN"}

        if event == "ACKNOWLEDGED":

            if status != "CLAIMED":
                raise HTTPException(409, "Invalid transition.")

            if now >= command["expiresAt"]:

                mark_command_problem(
                    transaction,
                    locker_ref,
                    command_ref,
                    product_ref if product else None,
                    "UNCERTAIN",
                )

                return {"status": "UNCERTAIN"}

            transaction.update(command_ref, {
                "status": "ACKNOWLEDGED",
                "acknowledgedAt": firestore.SERVER_TIMESTAMP,
                "simulated": not get_execution_policy().physical_actuation,
            })

        elif event == "COMPLETED":

            if status != "ACKNOWLEDGED":
                raise HTTPException(
                    409, "Acknowledgement required."
                )

            acknowledged = command.get("acknowledgedAt")

            if (
                not acknowledged
                or (now - acknowledged).total_seconds()
                < command["durationSeconds"]
            ):
                raise HTTPException(
                    409, "Activation duration not completed."
                )

            transaction.update(command_ref, {
                "status": "COMPLETED",
                "completedAt": firestore.SERVER_TIMESTAMP,
                "simulated": not get_execution_policy().physical_actuation,
                "physicalActuation": get_execution_policy().physical_actuation,
            })

        elif event in ("FAILED", "UNCERTAIN"):

            mark_command_problem(
                transaction,
                locker_ref,
                command_ref,
                product_ref if product else None,
                "UNCERTAIN",
            )

            return {
                "status": "UNCERTAIN",
                "simulation": not get_execution_policy().physical_actuation,
            }

        else:
            raise HTTPException(400, "Unsupported event.")

        return {
            "commandId": command_id,
            "status": event,
            "simulation": not get_execution_policy().physical_actuation,
            "physicalActuation": get_execution_policy().physical_actuation,
        }

    return report(db.transaction())


def create_collection_command(
    transaction,
    command_ref,
    product_id,
    buyer_id,
    payment_id,
    order_id,
):
    from datetime import datetime, timezone, timedelta
    from app.hardware_config import (
        LOCK_2_DURATION_SECONDS,
        COMMAND_EXPIRY_SECONDS,
    )

    ensure_collection_mode()

    if not payment_id or not order_id:
        raise HTTPException(
            409, "Verified payment allocation required."
        )

    transaction.set(command_ref, {
        "commandId": command_ref.id,
        "lockerId": LOCKER_ID,
        "productId": product_id,
        "requestedBy": buyer_id,
        "paymentId": payment_id,
        "orderId": order_id,
        "purpose": "BUYER_COLLECTION",
        "lockNumber": 2,
        "command": "2",
        "durationSeconds": LOCK_2_DURATION_SECONDS,
        "status": "PENDING",
        "executionMode": get_execution_policy().execution_mode,
        "physicalActuation": get_execution_policy().physical_actuation,
        "createdAt": firestore.SERVER_TIMESTAMP,
        "expiresAt": (
            datetime.now(timezone.utc)
            + timedelta(seconds=COMMAND_EXPIRY_SECONDS)
        ),
        "claimedAt": None,
        "acknowledgedAt": None,
        "completedAt": None,
    })

    return command_ref.id
