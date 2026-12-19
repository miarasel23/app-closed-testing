"""OmniControl FastAPI + WebSocket + Socket.IO Entrypoint."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import socketio

from app.api import ai_agent, auth, control, devices, ws
from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.core.seed import seed_defaults
from app.core.socketio_server import sio
import app.models  # noqa: F401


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
    title="OmniControl API",
    description="Multi-Device Remote Control & Management System",
    version="2.0.0",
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
    return {"status": "ok", "service": "OmniControl", "environment": settings.APP_ENV}


fastapi_app.include_router(auth.router, prefix=settings.API_V1_PREFIX)
fastapi_app.include_router(devices.router, prefix=settings.API_V1_PREFIX)
fastapi_app.include_router(control.router, prefix=settings.API_V1_PREFIX)
fastapi_app.include_router(ai_agent.router, prefix=settings.API_V1_PREFIX)
fastapi_app.include_router(ws.router)

app = socketio.ASGIApp(sio, other_asgi_app=fastapi_app)
