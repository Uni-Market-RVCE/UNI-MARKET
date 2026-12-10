import os
import secrets

from typing import Literal

from fastapi import (
    APIRouter,
    Depends,
    Header,
    HTTPException,
)

from pydantic import BaseModel, Field

from app.hardware_config import LOCKER_ID

from app.services.hardware_service import (
    ensure_execution_mode,
    gateway_heartbeat,
    claim_next_command,
    report_command,
)


router = APIRouter(
    prefix="/hardware",
    tags=["Hardware Gateway"],
)


def verify_gateway(
    authorization: str | None = Header(default=None),
):

    ensure_execution_mode()

    expected = os.getenv("GATEWAY_TOKEN", "")

    if not expected:
        raise HTTPException(
            503, "Gateway credentials unavailable."
        )

    if not authorization:
        raise HTTPException(
            401, "Gateway authentication required."
        )

    scheme, _, token = authorization.partition(" ")

    if (
        scheme.lower() != "bearer"
        or not secrets.compare_digest(
            token.encode("utf-8"),
            expected.encode("utf-8"),
        )
    ):
        raise HTTPException(
            401, "Invalid gateway credentials."
        )

    return LOCKER_ID


class CommandReport(BaseModel):

    command_id: str = Field(
        min_length=1,
        max_length=128,
        pattern=r"^[A-Za-z0-9_-]+$",
    )

    claim_token: str = Field(
        min_length=20,
        max_length=128,
    )

    event: Literal[
        "ACKNOWLEDGED",
        "COMPLETED",
        "FAILED",
        "UNCERTAIN",
    ]


@router.get("/configuration")
def configuration(
    locker_id: str = Depends(verify_gateway),
):

    return {
        "lockerId": locker_id,
        "mode": ensure_execution_mode().mode,
        "physicalActuation": ensure_execution_mode().physical_actuation,
    }


@router.post("/heartbeat")
def heartbeat(
    locker_id: str = Depends(verify_gateway),
):

    return gateway_heartbeat()


@router.post("/commands/claim")
def claim(
    locker_id: str = Depends(verify_gateway),
):

    return claim_next_command()


@router.post("/commands/report")
def report(
    body: CommandReport,
    locker_id: str = Depends(verify_gateway),
):

    return report_command(
        command_id=body.command_id,
        claim_token=body.claim_token,
        event=body.event,
    )
