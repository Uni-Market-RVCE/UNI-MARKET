from app.models.locker import (
    LockerAccessRequest,
    DepositConfirmation,
)

from app.services.locker_service import (
    request_deposit_access,
    confirm_deposit,
)
from fastapi import APIRouter, Depends

from app.models.locker import (
    ReserveLockerRequest
)

from app.services.auth_service import (
    verify_student,
    verify_admin
)

from app.services.locker_service import (
    initialize_locker,
    get_locker_status,
    get_my_allocation,
    reserve_locker
)


router = APIRouter(
    prefix="/lockers",
    tags=["Locker Management"]
)


@router.get("/status")
def locker_status(
    student: dict = Depends(verify_student)
):

    return get_locker_status()


@router.get("/my-allocation")
def my_allocation(
    student: dict = Depends(verify_student)
):

    return get_my_allocation(
        student["uid"]
    )


@router.post("/reserve")
def reserve(
    body: ReserveLockerRequest,
    student: dict = Depends(verify_student)
):

    return reserve_locker(
        product_id=body.product_id,
        seller_id=student["uid"]
    )


@router.post("/initialize")
def initialize(
    admin: dict = Depends(verify_admin)
):

    return initialize_locker()
@router.post("/deposit/access")
def deposit_access(
    body: LockerAccessRequest,
    student: dict = Depends(verify_student),
):

    return request_deposit_access(
        product_id=body.product_id,
        seller_id=student["uid"],
        at_locker=body.at_locker,
    )


@router.post("/deposit/confirm")
def deposit_confirm(
    body: DepositConfirmation,
    student: dict = Depends(verify_student),
):

    return confirm_deposit(
        product_id=body.product_id,
        seller_id=student["uid"],
        item_deposited=body.item_deposited,
        ring_secured=body.ring_secured,
        locker_secured=body.locker_secured,
    )

from pydantic import BaseModel, Field

from app.services.locker_service import (
    request_inspection,
    finish_inspection,
)


class InspectionConfirmationRequest(BaseModel):
    product_id: str = Field(
        min_length=1,
        max_length=128,
        pattern=r"^[A-Za-z0-9_-]+$",
    )
    inspection_id: str = Field(
        min_length=1,
        max_length=128,
        pattern=r"^[A-Za-z0-9_-]+$",
    )


class InspectionCancelRequest(InspectionConfirmationRequest):
    item_secured: bool = Field(strict=True)
    locker_secured: bool = Field(strict=True)


@router.post("/inspection/access")
def inspection_access(
    body: LockerAccessRequest,
    student: dict = Depends(verify_student),
):
    return request_inspection(
        product_id=body.product_id,
        buyer_id=student["uid"],
        at_locker=body.at_locker,
    )


@router.post("/inspection/confirm")
def inspection_confirm(
    body: InspectionConfirmationRequest,
    student: dict = Depends(verify_student),
):
    return finish_inspection(
        product_id=body.product_id,
        buyer_id=student["uid"],
        inspection_id=body.inspection_id,
    )


@router.post("/inspection/cancel")
def inspection_cancel(
    body: InspectionCancelRequest,
    student: dict = Depends(verify_student),
):
    return finish_inspection(
        product_id=body.product_id,
        buyer_id=student["uid"],
        inspection_id=body.inspection_id,
        cancel=True,
        item_secured=body.item_secured,
        locker_secured=body.locker_secured,
    )


from app.models.locker import CollectionConfirmation

from app.services.collection_service import (
    request_collection,
    confirm_collection,
)


@router.post("/collection/access")
def collection_access(
    body: LockerAccessRequest,
    student: dict = Depends(verify_student),
):

    return request_collection(
        product_id=body.product_id,
        buyer_id=student["uid"],
        at_locker=body.at_locker,
    )


@router.post("/collection/confirm")
def collection_confirm(
    body: CollectionConfirmation,
    student: dict = Depends(verify_student),
):

    return confirm_collection(
        product_id=body.product_id,
        buyer_id=student["uid"],
        item_collected=body.item_collected,
        locker_secured=body.locker_secured,
    )

from typing import Literal
from app.services.issue_service import report_issue


class InspectionIssueRequest(InspectionConfirmationRequest):
    category: Literal["MISSING_PRODUCT", "WRONG_PRODUCT", "DAMAGED_PRODUCT",
                      "CONDITION_MISMATCH", "LOCKER_MALFUNCTION", "OTHER"]
    description: str = Field(min_length=1, max_length=1000)


@router.post("/inspection/report")
def inspection_report(body: InspectionIssueRequest, student: dict = Depends(verify_student)):
    return report_issue(body.product_id, student["uid"], body.inspection_id,
                        body.category, body.description)

