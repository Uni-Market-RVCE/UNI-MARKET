from enum import Enum
from pydantic import BaseModel, Field


LOCKER_ID = "LOCKER_01"


class LockerStatus(str, Enum):

    AVAILABLE = "AVAILABLE"

    RESERVED_FOR_DEPOSIT = "RESERVED_FOR_DEPOSIT"

    DEPOSIT_PENDING = "DEPOSIT_PENDING"

    OCCUPIED = "OCCUPIED"
    
    INSPECTION_PENDING = "INSPECTION_PENDING"

    INSPECTION_ACTIVE = "INSPECTION_ACTIVE"

    PAYMENT_PENDING = "PAYMENT_PENDING"

    PAID_AWAITING_COLLECTION = "PAID_AWAITING_COLLECTION"

    COLLECTION_PENDING = "COLLECTION_PENDING"

    AWAITING_EMPTY_CONFIRMATION = (
        "AWAITING_EMPTY_CONFIRMATION"
    )

    REVIEW_REQUIRED = "REVIEW_REQUIRED"

    OUT_OF_SERVICE = "OUT_OF_SERVICE"


class HardwareCommandStatus(str, Enum):

    PENDING = "PENDING"

    CLAIMED = "CLAIMED"

    ACKNOWLEDGED = "ACKNOWLEDGED"

    COMPLETED = "COMPLETED"

    FAILED = "FAILED"

    UNCERTAIN = "UNCERTAIN"

    EXPIRED = "EXPIRED"


class AccessPurpose(str, Enum):

    SELLER_DEPOSIT = "SELLER_DEPOSIT"
    
    BUYER_INSPECTION = "BUYER_INSPECTION"

    BUYER_COLLECTION = "BUYER_COLLECTION"

    ADMIN_MAINTENANCE = "ADMIN_MAINTENANCE"


class ReserveLockerRequest(BaseModel):

    product_id: str = Field(
        min_length=1,
        max_length=128,
        pattern=r"^[A-Za-z0-9_-]+$"
    )


class LockerAccessRequest(BaseModel):

    product_id: str = Field(
        min_length=1,
        max_length=128,
        pattern=r"^[A-Za-z0-9_-]+$"
    )

    at_locker: bool = Field(
        strict=True
    )


class DepositConfirmation(BaseModel):

    product_id: str = Field(
        min_length=1,
        max_length=128,
        pattern=r"^[A-Za-z0-9_-]+$"
    )

    item_deposited: bool = Field(
        strict=True
    )

    ring_secured: bool = Field(
        strict=True
    )

    locker_secured: bool = Field(
        strict=True
    )


class CollectionConfirmation(BaseModel):

    product_id: str = Field(
        min_length=1,
        max_length=128,
        pattern=r"^[A-Za-z0-9_-]+$"
    )

    item_collected: bool = Field(
        strict=True
    )

    locker_secured: bool = Field(
        strict=True
    )


class MaintenanceRequest(BaseModel):

    reason: str = Field(
        min_length=5,
        max_length=500
    )

class InspectionCancellation(BaseModel):

    product_id: str = Field(
        min_length=1,
        max_length=128,
        pattern=r"^[A-Za-z0-9_-]+$"
    )

    item_secured: bool = Field(strict=True)

    locker_secured: bool = Field(strict=True)