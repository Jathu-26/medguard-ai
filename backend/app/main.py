"""MedGuard AI backend application entrypoint."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import admin, analytics, auth, chat, demo, documents, patients, provider_recommendations
from app.core.auth import authorize_resource
from fastapi import Depends, Request
import uuid
from app.core.config import get_settings
from app.database import init_db, engine
from sqlalchemy import text
from fastapi import HTTPException

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.validate_runtime()
    init_db()
    logger.info("Database initialised.")
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="MedGuard AI - Medical Report and Prescription Cross-Checker",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    request.state.request_id = str(uuid.uuid4())
    response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@app.get("/health")
@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/ready")
@app.get("/api/ready")
def ready():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception as exc:
        logger.error("Database readiness check failed (%s)", type(exc).__name__)
        raise HTTPException(503, "Database unavailable") from exc
    return {"status": "ready"}


@app.get("/")
def root():
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "docs": "/docs",
        "health": "/health",
    }


app.include_router(auth.router)
app.include_router(admin.router)
for protected_router in (patients.router, documents.router, analytics.router, chat.router, demo.router, provider_recommendations.router):
    app.include_router(protected_router, dependencies=[Depends(authorize_resource)])
