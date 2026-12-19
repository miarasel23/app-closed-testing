"""Socket.IO async server for live dashboard updates, WebRTC signaling, and ADB screen streaming."""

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
async def start_adb_stream(sid, data):
    if not isinstance(data, dict):
        return
    ids = data.get("device_ids") or []
    if ids:
        from app.realtime.adb_streamer import ensure_adb_streams

        await ensure_adb_streams(sid, [int(i) for i in ids])


@sio.event
async def webrtc_signal(sid, data):
    """Relay WebRTC offer/answer/ICE from dashboard operator to target device WebSocket."""
    if not isinstance(data, dict):
        return
    device_id = data.get("device_id")
    if not device_id:
        return
    from app.realtime.hub import hub

    await hub.send_to_device(
        int(device_id),
        {
            "type": "webrtc_signal",
            "signal_type": data.get("signal_type"),
            "sdp": data.get("sdp"),
            "candidate": data.get("candidate"),
        },
    )


@sio.event
async def disconnect(sid):
    from app.realtime.adb_streamer import remove_watcher

    remove_watcher(sid)
