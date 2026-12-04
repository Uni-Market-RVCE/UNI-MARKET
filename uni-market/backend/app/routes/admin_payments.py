from fastapi import APIRouter, Depends, Query

from app.services.auth_service import verify_admin

from app.services.payment_service import (
    list_checkout_sessions,
    inspect_checkout,
    reconcile_checkout
)


router = APIRouter(
    prefix="/admin/payments",
    tags=["Administrator Payment Management"]
)


# List checkout sessions

@router.get("/sessions")
def get_payment_sessions(
    state: str = Query(default="ALL"),
    admin: dict = Depends(verify_admin)
):

    sessions = list_checkout_sessions(
        state.strip().upper()
    )

    return {
        "total": len(sessions),
        "sessions": sessions
    }


# Inspect a particular checkout session

@router.get("/sessions/{product_id}")
def get_payment_details(
    product_id: str,
    admin: dict = Depends(verify_admin)
):

    return inspect_checkout(product_id)


# Reconcile a captured payment

@router.post("/sessions/{product_id}/reconcile")
def reconcile_payment(
    product_id: str,
    admin: dict = Depends(verify_admin)
):

    return reconcile_checkout(
        product_id,
        actor_type="ADMIN",
        actor_id=admin["uid"]
    )