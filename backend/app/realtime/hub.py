"""Real-time Multi-Device Connection Manager, Command Fan-Out, and WebRTC Signaling Hub."""

import asyncio
from datetime import datetime, timezone
import hashlib
from typing import Any, Dict, List, Optional

from fastapi import WebSocket

from app.core.socketio_server import sio


def hash_device_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class ConnectionHub:
    """Tracks live WebSocket connections for authorized Android/PC devices."""

    def __init__(self) -> None:
        # device_id -> WebSocket
        self.active_devices: Dict[int, WebSocket] = {}
        # device_uid -> device_id
        self.uid_to_id: Dict[str, int] = {}

    def is_online(self, device_id: int) -> bool:
        return device_id in self.active_devices

    async def register_device(self, device_id: int, device_uid: str, ws: WebSocket) -> None:
        old = self.active_devices.get(device_id)
        if old and old is not ws:
            try:
                await old.close(code=4001, reason="Replaced by new connection")
            except Exception:
                pass
        self.active_devices[device_id] = ws
        self.uid_to_id[device_uid] = device_id
        await sio.emit(
            "device_status",
            {
                "device_id": device_id,
                "device_uid": device_uid,
                "connection_status": "online",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )

    async def unregister_device(self, device_id: int, device_uid: str, ws: Optional[WebSocket] = None) -> None:
        current = self.active_devices.get(device_id)
        if ws is None or current is ws:
            self.active_devices.pop(device_id, None)
            self.uid_to_id.pop(device_uid, None)
            await sio.emit(
                "device_status",
                {
                    "device_id": device_id,
                    "device_uid": device_uid,
                    "connection_status": "offline",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                },
            )

    async def disconnect_device(self, device_id: int, device_uid: str, reason: str = "Disconnected by operator") -> None:
        ws = self.active_devices.get(device_id)
        if ws:
            try:
                await ws.send_json({"type": "disconnect", "reason": reason})
                await ws.close(code=4003, reason=reason)
            except Exception:
                pass
        await self.unregister_device(device_id, device_uid)

    async def send_to_device(self, device_id: int, message: Dict[str, Any]) -> bool:
        ws = self.active_devices.get(device_id)
        if not ws:
            return False
        try:
            await ws.send_json(message)
            return True
        except Exception:
            return False

    async def fan_out_command(
        self,
        device_ids: List[int],
        action_type: str,
        payload: Dict[str, Any],
        command_ids: Optional[Dict[int, int]] = None,
    ) -> tuple[List[int], List[int]]:
        """Send the same control action to multiple devices simultaneously."""
        sent_ids: List[int] = []
        offline_ids: List[int] = []

        async def _send_one(did: int):
            msg = {
                "type": "command",
                "command_id": command_ids.get(did) if command_ids else None,
                "action_type": action_type,
                "payload": payload,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            ok = await self.send_to_device(did, msg)
            if ok:
                sent_ids.append(did)
            else:
                offline_ids.append(did)

        await asyncio.gather(*[_send_one(did) for did in device_ids])
        return sent_ids, offline_ids


hub = ConnectionHub()
