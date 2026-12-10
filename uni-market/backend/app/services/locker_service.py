from app.runtime_policy import get_execution_policy
from app.services.locker_payment_service import require_verified_deposit
from app.execution_policy import SIMULATION_POLICY

from app.services.hardware_service import gateway_is_online
from app.models.locker import HardwareCommandStatus

from app.services.hardware_service import (
    create_deposit_command,
)

from app.hardware_config import (
    PHYSICAL_ACTUATION_ENABLED,
)
from fastapi import HTTPException
from firebase_admin import firestore

from app.firebase_admin_config import db

from app.models.locker import (
    LOCKER_ID,
    LockerStatus,
)

from app.hardware_config import (
    HARDWARE_INTEGRATION_ENABLED,
)

from app.environment import (
    IS_HARDWARE_DEVELOPMENT,
)


def ensure_hardware_enabled():

    if not HARDWARE_INTEGRATION_ENABLED:
        raise HTTPException(
            status_code=503,
            detail="Locker integration is disabled."
        )


def locker_reference():

    return db.collection("lockers").document(
        LOCKER_ID
    )


def initialize_locker():

    ensure_hardware_enabled()

    if not IS_HARDWARE_DEVELOPMENT:
        raise HTTPException(
            status_code=403,
            detail="Automatic initialization is restricted "
                   "to the development environment."
        )

    ref = locker_reference()

    @firestore.transactional
    def initialize(transaction):

        snapshot = ref.get(
            transaction=transaction
        )

        if snapshot.exists:
            return False

        transaction.set(ref, {
            "lockerId": LOCKER_ID,
            "status": LockerStatus.AVAILABLE.value,
            "productId": None,
            "sellerId": None,
            "buyerId": None,
            "orderId": None,
            "activeCommandId": None,
            "hardwareOnline": False,
            "lastHeartbeatAt": None,
            "lastAccessAt": None,
            "createdAt": firestore.SERVER_TIMESTAMP,
            "updatedAt": firestore.SERVER_TIMESTAMP
        })

        return True

    created = initialize(db.transaction())

    return {
        "lockerId": LOCKER_ID,
        "created": created
    }


def get_locker_status():

    ensure_hardware_enabled()

    snapshot = locker_reference().get()

    if not snapshot.exists:
        raise HTTPException(
            status_code=503,
            detail="Locker has not been initialized."
        )

    data = snapshot.to_dict()
    try:
        mode = ensure_execution_mode().mode
    except HTTPException:
        mode = "DISABLED"

    return {
        "lockerId": LOCKER_ID,
        "mode": mode,
        "status": data.get("status"),
        "hardwareOnline": gateway_is_online(),
        "available": (
            data.get("status")
            == LockerStatus.AVAILABLE.value
        )
    }



def get_my_allocation(uid: str):

    ensure_hardware_enabled()

    snapshot = locker_reference().get()

    if not snapshot.exists:
        return {"allocation": None}

    data = snapshot.to_dict()

    if uid not in (
        data.get("sellerId"),
        data.get("buyerId")
    ):
        return {"allocation": None}

    role = (
        "SELLER"
        if data.get("sellerId") == uid
        else "BUYER"
    )

    command_id = data.get("activeCommandId")
    command_status = None

    if command_id:
        command = (
            db.collection("hardwareCommands")
            .document(command_id)
            .get()
        )

        if command.exists:
            details = command.to_dict()

            if (
                details.get("requestedBy") == uid
                and details.get("productId")
                    == data.get("productId")
                and details.get("lockerId") == LOCKER_ID
            ):
                command_status = details.get("status")

    return {
        "allocation": {
            "lockerId": LOCKER_ID,
            "productId": data.get("productId"),
            "status": data.get("status"),
            "role": role,
            "hardwareOnline": gateway_is_online(),
            "inspectionId": (
                data.get("inspectionId")
                if role == "BUYER"
                else None
            ),
            "commandStatus": command_status,
        }
    }



def reserve_locker(product_id: str, seller_id: str):

    ensure_hardware_enabled()

    ensure_execution_mode()

    locker_ref = locker_reference()

    product_ref = db.collection(
        "products"
    ).document(product_id)

    @firestore.transactional
    def reserve(transaction):

        locker_snapshot = locker_ref.get(
            transaction=transaction
        )

        product_snapshot = product_ref.get(
            transaction=transaction
        )

        if not locker_snapshot.exists:
            raise HTTPException(
                status_code=503,
                detail="Locker is not initialized."
            )

        if not product_snapshot.exists:
            raise HTTPException(
                status_code=404,
                detail="Product not found."
            )

        locker = locker_snapshot.to_dict()
        product = product_snapshot.to_dict()

        if product.get("sellerId") != seller_id:
            raise HTTPException(
                status_code=403,
                detail="You do not own this product."
            )

        if product.get(
            "verificationStatus"
        ) != "APPROVED":

            raise HTTPException(
                status_code=409,
                detail="Product must be approved first."
            )

        if product.get(
            "availabilityStatus"
        ) != "AVAILABLE":

            raise HTTPException(
                status_code=409,
                detail="Product is not eligible for deposit."
            )

        if (
            locker.get("productId") == product_id
            and locker.get("sellerId") == seller_id
            and locker.get("status")
            == LockerStatus.RESERVED_FOR_DEPOSIT.value
        ):

            return {
                "lockerId": LOCKER_ID,
                "productId": product_id,
                "status": locker["status"],
                "alreadyReserved": True
            }

        if locker.get(
            "status"
        ) != LockerStatus.AVAILABLE.value:

            raise HTTPException(
                status_code=409,
                detail="The locker is currently occupied "
                       "or reserved."
            )

        transaction.update(locker_ref, {
            "status":
                LockerStatus.RESERVED_FOR_DEPOSIT.value,
            "productId": product_id,
            "sellerId": seller_id,
            "buyerId": None,
            "orderId": None,
            "activeCommandId": None,
            "reservedAt": firestore.SERVER_TIMESTAMP,
            "updatedAt": firestore.SERVER_TIMESTAMP
        })

        transaction.update(product_ref, {
            "lockerId": LOCKER_ID,
            "lockerStatus":
                LockerStatus.RESERVED_FOR_DEPOSIT.value
        })

        return {
            "lockerId": LOCKER_ID,
            "productId": product_id,
            "status":
                LockerStatus.RESERVED_FOR_DEPOSIT.value,
            "alreadyReserved": False
        }

    return reserve(db.transaction())
def ensure_locker_access():
    ensure_hardware_enabled()
    return ensure_execution_mode()


def request_deposit_access(
    product_id: str,
    seller_id: str,
    at_locker: bool,
):

    ensure_locker_access()
    if not gateway_is_online():
        raise HTTPException(
            503,
            "Locker gateway is currently offline."
    )

    if not at_locker:
        raise HTTPException(
            400,
            "Confirm that you are at the locker."
        )

    locker_ref = locker_reference()

    product_ref = db.collection(
        "products"
    ).document(product_id)

    command_ref = db.collection(
        "hardwareCommands"
    ).document()

    @firestore.transactional
    def request_access(transaction):

        locker_snapshot = locker_ref.get(
            transaction=transaction
        )

        product_snapshot = product_ref.get(
            transaction=transaction
        )

        if not locker_snapshot.exists:
            raise HTTPException(
                503, "Locker is not initialized."
            )

        if not product_snapshot.exists:
            raise HTTPException(
                404, "Product not found."
            )

        locker = locker_snapshot.to_dict()
        product = product_snapshot.to_dict()

        if (
            locker.get("sellerId") != seller_id
            or product.get("sellerId") != seller_id
        ):
            raise HTTPException(
                403, "Unauthorized locker access."
            )

        if locker.get("productId") != product_id:
            raise HTTPException(
                409, "Locker allocation mismatch."
            )

        if (
            product.get("verificationStatus")
            != "APPROVED"
            or product.get("availabilityStatus")
            != "AVAILABLE"
        ):
            raise HTTPException(
                409, "Product is not eligible for deposit."
            )

        if locker.get("status") != (
            LockerStatus.RESERVED_FOR_DEPOSIT.value
        ):
            raise HTTPException(
                409, "Locker is not awaiting deposit."
            )

        if locker.get("activeCommandId"):
            raise HTTPException(
                409, "An access command already exists."
            )

        command_id = create_deposit_command(
            transaction,
            command_ref,
            product_id,
            seller_id,
        )

        transaction.update(locker_ref, {
            "status": LockerStatus.DEPOSIT_PENDING.value,
            "activeCommandId": command_id,
            "updatedAt": firestore.SERVER_TIMESTAMP,
        })

        transaction.update(product_ref, {
            "lockerStatus":
                LockerStatus.DEPOSIT_PENDING.value
        })

        return {
            "lockerId": LOCKER_ID,
            "productId": product_id,
            "commandId": command_id,
            "status": LockerStatus.DEPOSIT_PENDING.value,
            "physicalActuation": get_execution_policy().physical_actuation,
            "message": "Locker access command queued."
        }

    return request_access(db.transaction())


def confirm_deposit(
    product_id: str,
    seller_id: str,
    item_deposited: bool,
    ring_secured: bool,
    locker_secured: bool,
):

    ensure_locker_access()

    if not all([
        item_deposited,
        ring_secured,
        locker_secured,
    ]):
        raise HTTPException(
            400,
            "All deposit confirmations are required."
        )

    locker_ref = locker_reference()

    product_ref = db.collection(
        "products"
    ).document(product_id)

    @firestore.transactional
    def confirm(transaction):

        locker_snapshot = locker_ref.get(
            transaction=transaction
        )

        product_snapshot = product_ref.get(
            transaction=transaction
        )

        if not locker_snapshot.exists:
            raise HTTPException(
                503, "Locker is not initialized."
            )

        if not product_snapshot.exists:
            raise HTTPException(
                404, "Product not found."
            )

        locker = locker_snapshot.to_dict()
        product = product_snapshot.to_dict()

        if (
            locker.get("sellerId") != seller_id
            or product.get("sellerId") != seller_id
        ):
            raise HTTPException(
                403, "Unauthorized deposit confirmation."
            )

        if locker.get("productId") != product_id:
            raise HTTPException(
                409, "Locker allocation mismatch."
            )

        if (
            product.get("verificationStatus")
            != "APPROVED"
            or product.get("availabilityStatus")
            != "AVAILABLE"
        ):
            raise HTTPException(
                409, "Product is no longer eligible."
            )

        if locker.get("status") != (
            LockerStatus.DEPOSIT_PENDING.value
        ):
            raise HTTPException(
                409, "No deposit is awaiting confirmation."
            )

        command_id = locker.get("activeCommandId")

        if not command_id:
            raise HTTPException(
                409, "No access command exists."
            )

        command_ref = db.collection(
            "hardwareCommands"
        ).document(command_id)

        command_snapshot = command_ref.get(
            transaction=transaction
        )

        command = command_snapshot.to_dict() or {}

        if (
            command.get("productId") != product_id
            or command.get("requestedBy") != seller_id
            or command.get("lockerId") != LOCKER_ID
            or not get_execution_policy().matches_command(command)
            or command.get("simulated") is not (
                not get_execution_policy().physical_actuation
            )
            or not command.get("completedAt")
            or command.get("purpose") != "SELLER_DEPOSIT"
            or command.get("lockNumber") != 1
            or command.get("status")
            != HardwareCommandStatus.COMPLETED.value
        ):
            raise HTTPException(
                409,
                "Access command has not completed."
            )

        transaction.update(locker_ref, {
            "status": LockerStatus.OCCUPIED.value,
            "activeCommandId": None,
            "depositedAt": firestore.SERVER_TIMESTAMP,
            "depositConfirmedBy": seller_id,
            "depositCommandId": command_id,
            "depositExecutionMode": command["executionMode"],
            "depositPhysicalActuation": command["physicalActuation"],
            "confirmationMethod": "MANUAL",
            "updatedAt": firestore.SERVER_TIMESTAMP,
        })

        transaction.update(product_ref, {
            "lockerStatus": LockerStatus.OCCUPIED.value,
            "depositConfirmed": True,
            "depositCommandId": command_id,
            "depositExecutionMode": command["executionMode"],
            "depositPhysicalActuation": command["physicalActuation"],
            "depositedAt": firestore.SERVER_TIMESTAMP,
        })

        return {
            "lockerId": LOCKER_ID,
            "productId": product_id,
            "status": LockerStatus.OCCUPIED.value,
            "confirmationMethod": "MANUAL",
        }

    return confirm(db.transaction())


from app.services.hardware_service import create_inspection_command, ensure_execution_mode


def request_inspection(product_id, buyer_id, at_locker):
    ensure_execution_mode()
    if not at_locker:
        raise HTTPException(400, "Confirm locker presence.")
    if not gateway_is_online():
        raise HTTPException(503, "Gateway offline.")
    lref = locker_reference()
    pref = db.collection("products").document(product_id)
    sref = db.collection("checkoutSessions").document(product_id)
    cref = db.collection("hardwareCommands").document()

    @firestore.transactional
    def run(tx):
        locker = lref.get(transaction=tx).to_dict() or {}
        product = pref.get(transaction=tx).to_dict() or {}
        session = sref.get(transaction=tx).to_dict() or {}
        if not product:
            raise HTTPException(404, "Product not found.")
        if product.get("sellerId") == buyer_id:
            raise HTTPException(403, "Cannot inspect your own listing.")
        if (locker.get("status") != "OCCUPIED"
            or locker.get("productId") != product_id
            or locker.get("sellerId") != product.get("sellerId")
            or locker.get("buyerId") or locker.get("activeCommandId")
            or product.get("lockerId") != LOCKER_ID
            or product.get("lockerStatus") != "OCCUPIED"
            or product.get("depositConfirmed") is not True
            or product.get("verificationStatus") != "APPROVED"
            or product.get("availabilityStatus") != "AVAILABLE"
            or (session and session.get("state") != "CLOSED")):
            raise HTTPException(409, "Product not available for inspection.")
        require_verified_deposit(tx, locker, product)
        cid = create_inspection_command(tx, cref, product_id, buyer_id)
        tx.update(lref, {"status": "INSPECTION_PENDING", "buyerId": buyer_id,
                        "activeCommandId": cid, "inspectionId": cid,
                        "updatedAt": firestore.SERVER_TIMESTAMP})
        tx.update(pref, {"lockerStatus": "INSPECTION_PENDING"})
        return {"status": "INSPECTION_PENDING", "commandId": cid, "physicalActuation": get_execution_policy().physical_actuation}
    return run(db.transaction())


def finish_inspection(product_id, buyer_id, inspection_id, cancel=False, item_secured=False, locker_secured=False):
    ensure_execution_mode()
    if cancel and not (item_secured and locker_secured):
        raise HTTPException(400, "Confirm item and locker secured.")
    lref = locker_reference()
    pref = db.collection("products").document(product_id)
    sref = db.collection("checkoutSessions").document(product_id)
    cref = db.collection("hardwareCommands").document(inspection_id)

    @firestore.transactional
    def run(tx):
        locker = lref.get(transaction=tx).to_dict() or {}
        product = pref.get(transaction=tx).to_dict() or {}
        session = sref.get(transaction=tx).to_dict() or {}
        command = cref.get(transaction=tx).to_dict() or {}
        if locker.get("buyerId") != buyer_id:
            raise HTTPException(403, "Unauthorized inspection.")
        if (locker.get("productId") != product_id
            or locker.get("inspectionId") != inspection_id
            or locker.get("status") not in ("INSPECTION_PENDING", "INSPECTION_ACTIVE")
            or product.get("lockerStatus") != locker.get("status")
            or product.get("lockerId") != LOCKER_ID
            or product.get("depositConfirmed") is not True
            or product.get("availabilityStatus") != "AVAILABLE"
            or (session and session.get("state") != "CLOSED")
            or command.get("status") != "COMPLETED"
            or command.get("purpose") != "BUYER_INSPECTION"
            or command.get("requestedBy") != buyer_id
            or command.get("productId") != product_id
            or command.get("lockerId") != LOCKER_ID
            or command.get("lockNumber") != 1
            or not get_execution_policy().matches_command(command)
            or command.get("simulated") is not (
                not get_execution_policy().physical_actuation
            )
            or not command.get("completedAt")):
            raise HTTPException(409, "Inspection cannot be completed yet.")
        if locker.get("status") == "INSPECTION_PENDING" and locker.get("activeCommandId") != inspection_id:
            raise HTTPException(409, "Command mismatch.")
        status = "OCCUPIED" if cancel else "INSPECTION_ACTIVE"
        changes = {"status": status, "activeCommandId": None,
                   "updatedAt": firestore.SERVER_TIMESTAMP}
        if cancel:
            changes.update(buyerId=None, inspectionId=None)
        tx.update(lref, changes)
        tx.update(pref, {"lockerStatus": status})
        return {"status": status, "physicalActuation": get_execution_policy().physical_actuation}
    return run(db.transaction())
