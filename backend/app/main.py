import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes.health import router as health_router
from app.routes.recommendation import router as recommendation_router
import logging

logging.basicConfig(level=logging.INFO)

app = FastAPI(
    title="DecisionForge",
    version="0.1.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")
    ],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"]
)

app.include_router(health_router)
app.include_router(recommendation_router)