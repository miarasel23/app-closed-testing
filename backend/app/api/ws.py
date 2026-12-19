"""WebSocket endpoint for persistent remote Android/PC agent connections across any network."""

from datetime import datetime, timezone

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.database import SessionLocal
from app.core.deps import log_activity
from app.core.socketio_server import sio
from app.models.core import DeviceCommand, ManagedDevice
from app.realtime.hub import hash_device_token, hub

router = APIRouter(tags=["Device WebSocket"])


@router.websocket("/ws/device/{device_uid}")
async def device_websocket(websocket: WebSocket, device_uid: str, token: str = ""):
    """
    Persistent outbound WebSocket connection from an authorized Android or PC agent.
    Works across different Wi-Fi networks, mobile data, and NATs.
    """
    db = SessionLocal()
    device_id: int | None = None
    try:
        dev = (
            db.query(ManagedDevice)
            .filter(ManagedDevice.device_uid == device_uid, ManagedDevice.deleted_at.is_(None))
            .first()
        )
        if not dev or not dev.is_authorized or dev.connection_status == "revoked":
            await websocket.close(code=4003, reason="Device not authorized")
            return
        if not token or hash_device_token(token) != dev.device_token_hash:
            await websocket.close(code=4001, reason="Invalid device token")
            return

        await websocket.accept()
        device_id = dev.id
        client_ip = websocket.client.host if websocket.client else dev.ip_address
        dev.connection_status = "online"
        dev.ip_address = client_ip
        dev.last_active_at = datetime.now(timezone.utc)
        db.commit()

        await hub.register_device(dev.id, dev.device_uid, websocket)
        log_activity(
            db,
            user_id=dev.owner_id,
            device_id=dev.id,
            event_type="device.connected",
            message=f"Device '{dev.device_name}' connected from {client_ip}",
            ip_address=client_ip,
        )

        while True:
            msg = await websocket.receive_json()
            msg_type = msg.get("type")
            now = datetime.now(timezone.utc)

            if msg_type == "telemetry":
                dev_row = db.query(ManagedDevice).filter(ManagedDevice.id == device_id).first()
                if dev_row:
                    if "battery_level" in msg:
                        dev_row.battery_level = msg["battery_level"]
                    if "network_type" in msg:
                        dev_row.network_type = msg["network_type"]
                    if "screen_width" in msg:
                        dev_row.screen_width = msg["screen_width"]
                    if "screen_height" in msg:
                        dev_row.screen_height = msg["screen_height"]
                    if "accessibility_enabled" in msg:
                        dev_row.accessibility_enabled = bool(msg["accessibility_enabled"])
                    if "screen_capture_granted" in msg:
                        dev_row.screen_capture_granted = bool(msg["screen_capture_granted"])
                    dev_row.last_active_at = now
                    db.commit()
                    await sio.emit(
                        "device_telemetry",
                        {
                            "device_id": device_id,
                            "device_uid": device_uid,
                            "battery_level": dev_row.battery_level,
                            "network_type": dev_row.network_type,
                            "accessibility_enabled": dev_row.accessibility_enabled,
                            "screen_capture_granted": dev_row.screen_capture_granted,
                            "last_active_at": now.isoformat(),
                        },
                    )

            elif msg_type == "screen_frame":
                # Live screen frame preview relayed to dashboard viewers
                await sio.emit(
                    "screen_frame",
                    {
                        "device_id": device_id,
                        "device_uid": device_uid,
                        "frame_b64": msg.get("frame_b64"),
                        "width": msg.get("width"),
                        "height": msg.get("height"),
                        "timestamp": now.isoformat(),
                    },
                )

            elif msg_type == "webrtc_signal":
                await sio.emit(
                    "webrtc_signal",
                    {
                        "device_id": device_id,
                        "device_uid": device_uid,
                        "signal_type": msg.get("signal_type"),
                        "sdp": msg.get("sdp"),
                        "candidate": msg.get("candidate"),
                    },
                )

            elif msg_type == "command_ack":
                cmd_id = msg.get("command_id")
                if cmd_id:
                    db.query(DeviceCommand).filter(DeviceCommand.id == cmd_id).update(
                        {"status": "ack" if msg.get("success", True) else "failed"}
                    )
                    db.commit()
                await sio.emit(
                    "command_ack",
                    {
                        "device_id": device_id,
                        "command_id": cmd_id,
                        "success": msg.get("success", True),
                        "detail": msg.get("detail"),
                    },
                )

            elif msg_type == "clipboard":
                await sio.emit(
                    "device_clipboard",
                    {"device_id": device_id, "text": msg.get("text", "")},
                )

    except WebSocketDisconnect:
        pass
    finally:
        if device_id is not None:
            dev_row = db.query(ManagedDevice).filter(ManagedDevice.id == device_id).first()
            if dev_row and dev_row.connection_status != "revoked":
                dev_row.connection_status = "offline"
                db.commit()
            await hub.unregister_device(device_id, device_uid, websocket)
        db.close()
