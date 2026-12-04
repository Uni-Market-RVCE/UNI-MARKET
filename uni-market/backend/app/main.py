import asyncio
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from dotenv import load_dotenv

# Load Razorpay credentials before importing routes
load_dotenv(
    Path.home() / ".config" / "uni-market" / "razorpay.env"
)

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes.products import router as products_router
from app.routes.image_routes import router as image_router
from app.routes.admin import router as admin_router
from app.routes.checkout import router as checkout_router
from app.routes.admin_payments import router as admin_payments_router
from app.routes.transactions import router as transactions_router
from app.services.reservation_service import reservation_worker
import logging

logging.getLogger(
    "app.services.reservation_service"
).setLevel(logging.INFO)
@asynccontextmanager
async def lifespan(app: FastAPI):

    reservation_task = asyncio.create_task(
        reservation_worker()
    )

    try:

        yield

    finally:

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
app.include_router(checkout_router)
app.include_router(admin_payments_router)
app.include_router(transactions_router)

@app.get("/")
def home():
    return {"message": "Welcome to Uni-Market API"}


@app.get("/health")
def health():
    return {"status": "running"}
