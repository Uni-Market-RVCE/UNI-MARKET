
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

app = FastAPI(title="Uni-Market API")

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


@app.get("/")
def home():
    return {"message": "Welcome to Uni-Market API"}


@app.get("/health")
def health():
    return {"status": "running"}
