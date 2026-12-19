"""AppTestHub FastAPI + Socket.IO Main Application Entrypoint."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import socketio

from app.api import (
    applications,
    auth,
    campaigns,
    dashboard,
    platform,
    reports,
    scenarios,
    testing,
)
from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.core.seed import seed_defaults
from app.core.socketio_server import sio
import app.models  # noqa: F401 - ensure all models are registered


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_defaults(db)
    finally:
        db.close()
    yield


fastapi_app = FastAPI(
    title="AppTestHub API",
    description="Android Automated Testing and Google Play Closed Testing Management Platform",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

fastapi_app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@fastapi_app.get("/api/health", tags=["Health"])
def health_check():
    return {"status": "ok", "service": "AppTestHub", "environment": settings.APP_ENV}


fastapi_app.include_router(auth.router, prefix=settings.API_V1_PREFIX)
fastapi_app.include_router(applications.router, prefix=settings.API_V1_PREFIX)
fastapi_app.include_router(testing.router, prefix=settings.API_V1_PREFIX)
fastapi_app.include_router(scenarios.router, prefix=settings.API_V1_PREFIX)
fastapi_app.include_router(campaigns.router, prefix=settings.API_V1_PREFIX)
fastapi_app.include_router(reports.router, prefix=settings.API_V1_PREFIX)
fastapi_app.include_router(dashboard.router, prefix=settings.API_V1_PREFIX)
fastapi_app.include_router(platform.router, prefix=settings.API_V1_PREFIX)

# Wrap FastAPI with Socket.IO ASGI app
app = socketio.ASGIApp(sio, other_asgi_app=fastapi_app)
