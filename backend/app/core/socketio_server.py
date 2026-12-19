"""Socket.IO async server for live test execution monitoring."""

import socketio

from app.core.config import settings

sio = socketio.AsyncServer(
    async_mode="asgi",
    cors_allowed_origins=settings.CORS_ORIGINS if settings.CORS_ORIGINS else "*",
)


@sio.event
async def connect(sid, environ, auth):
    await sio.emit("connected", {"sid": sid}, to=sid)


@sio.event
async def join_job(sid, data):
    job_id = data.get("job_id") if isinstance(data, dict) else None
    if job_id:
        await sio.enter_room(sid, f"job_{job_id}")


@sio.event
async def leave_job(sid, data):
    job_id = data.get("job_id") if isinstance(data, dict) else None
    if job_id:
        await sio.leave_room(sid, f"job_{job_id}")


@sio.event
async def disconnect(sid):
    pass
