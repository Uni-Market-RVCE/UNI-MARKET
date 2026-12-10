import asyncio
import logging

from contextlib import asynccontextmanager, suppress
from pathlib import Path
from dotenv import load_dotenv

from app.environment import (
    APP_ENV,
    IS_HARDWARE_DEVELOPMENT,
    FIREBASE_PROJECT_ID,
    PAYMENTS_ENABLED,
    validate_environment,
)


# Only load payment credentials outside emulator development.

if PAYMENTS_ENABLED:

    load_dotenv(
        Path.home()
        / ".config"
        / "uni-market"
        / "razorpay.env"
    )


validate_environment()


from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes.products import router as products_router
from app.routes.image_routes import router as image_router
from app.routes.admin import router as admin_router
from app.routes.transactions import router as transactions_router

from app.hardware_config import (
    HARDWARE_INTEGRATION_ENABLED,
    PHYSICAL_ACTUATION_ENABLED,
)
if HARDWARE_INTEGRATION_ENABLED:

    from app.routes.lockers import (
        router as lockers_router
    )

    from app.routes.hardware_gateway import (
        router as hardware_gateway_router
    )

if PAYMENTS_ENABLED:

    from app.routes.checkout import router as checkout_router

    from app.routes.admin_payments import (
        router as admin_payments_router
    )

    from app.services.reservation_service import (
        reservation_worker
    )


logger = logging.getLogger("uni-market")

logging.getLogger(
    "app.services.reservation_service"
).setLevel(logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):

    reservation_task = None

    if PAYMENTS_ENABLED:

        reservation_task = asyncio.create_task(
            reservation_worker()
        )

    logger.info(
        "Uni-Market environment: %s",
        APP_ENV
    )

    logger.info(
        "Firebase project: %s",
        FIREBASE_PROJECT_ID
    )

    try:

        yield

    finally:

        if reservation_task is not None:

            reservation_task.cancel()

            with suppress(asyncio.CancelledError):

                await reservation_task


app = FastAPI(
    title="Uni-Market API",
    lifespan=lifespan
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(products_router)
app.include_router(image_router)
app.include_router(admin_router)
app.include_router(transactions_router)
if HARDWARE_INTEGRATION_ENABLED:

    app.include_router(lockers_router)
    app.include_router(hardware_gateway_router)


if PAYMENTS_ENABLED:

    app.include_router(checkout_router)
    app.include_router(admin_payments_router)


@app.get("/")
def home():

    return {
        "message": "Welcome to Uni-Market API"
    }


@app.get("/health")
def health():

    return {
        "status": "running"
    }


if IS_HARDWARE_DEVELOPMENT:

    @app.get("/development/status")
    def development_status():

        return {
            "environment": APP_ENV,
            "firebaseProject": FIREBASE_PROJECT_ID,
            "firebaseEmulator": True,
            "paymentsEnabled": PAYMENTS_ENABLED,
            "hardwareIntegrationEnabled":
                HARDWARE_INTEGRATION_ENABLED,
            "physicalActuationEnabled":
                PHYSICAL_ACTUATION_ENABLED
        }
