"""MedGuard AI backend application entrypoint."""
from __future__ import annotations

import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api import admin, analytics, auth, chat, demo, documents, patients, provider_recommendations
from app.core.auth import authorize_resource
from app.core.config import get_settings
from app.database import engine, init_db

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

settings = get_settings()
_IS_PRODUCTION = settings.environment.lower() == "production"


@asynccontextmanager
async def lifespan(app: FastAPI):
    get_settings().validate_runtime()
    init_db()
    logger.info("Database initialised.")
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="MedGuard AI - Medical Report and Prescription Cross-Checker",
    lifespan=lifespan,
    docs_url=None if _IS_PRODUCTION else "/docs",
    redoc_url=None if _IS_PRODUCTION else "/redoc",
    openapi_url=None if _IS_PRODUCTION else "/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept", "X-Request-ID"],
)


@app.middleware("http")
async def security_and_request_id_middleware(request: Request, call_next):
    current_settings = get_settings()
    request.state.request_id = str(uuid.uuid4())
    if current_settings.environment.lower() == "production" and request.url.path in {"/docs", "/redoc", "/openapi.json"}:
        response = JSONResponse({"detail": "Not found"}, status_code=404)
    else:
        response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    if not request.url.path.startswith(("/docs", "/redoc")):
        response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
    if current_settings.environment.lower() == "production" or current_settings.auth_cookie_secure:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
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
    current_settings = get_settings()
    payload = {
        "name": current_settings.app_name,
        "version": current_settings.app_version,
        "health": "/health",
    }
    if current_settings.environment.lower() != "production":
        payload["docs"] = "/docs"
    return payload


app.include_router(auth.router)
app.include_router(admin.router)
for protected_router in (patients.router, documents.router, analytics.router, chat.router, demo.router, provider_recommendations.router):
    app.include_router(protected_router, dependencies=[Depends(authorize_resource)])
