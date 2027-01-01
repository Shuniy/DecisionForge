from fastapi import FastAPI

from app.routes.health import router as health_router
from app.routes.recommendation import router as recommendation_router

app = FastAPI(
    title="DecisionForge",
    version="0.1.0"
)

app.include_router(health_router)
app.include_router(recommendation_router)