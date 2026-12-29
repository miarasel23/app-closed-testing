"""Background live screen streamer for local Wireless/USB ADB devices."""

import asyncio
import base64
from io import BytesIO
import shutil
import subprocess
from typing import Dict, Set

from PIL import Image

from app.core.database import SessionLocal
from app.core.socketio_server import sio
from app.models.core import ManagedDevice
from app.realtime.hub import hash_device_token

_active_streams: Dict[int, asyncio.Task] = {}
_watchers: Dict[str, Set[int]] = {}  # sid -> set of device_ids


def _capture_jpeg_b64(serial: str) -> tuple[str | None, int | None, int | None]:
    adb_bin = shutil.which("adb") or "/Users/mdraselmia/Library/Android/sdk/platform-tools/adb"
    try:
        proc = subprocess.run(
            [adb_bin, "-s", serial, "exec-out", "screencap", "-p"],
            capture_output=True,
            timeout=8,
            check=False,
        )
        if proc.returncode != 0 or not proc.stdout:
            return None, None, None
        img = Image.open(BytesIO(proc.stdout)).convert("RGB")
        target_w = 480
        target_h = max(320, int(img.height * (target_w / img.width)))
        img = img.resize((target_w, target_h), Image.Resampling.BILINEAR)
        out = BytesIO()
        img.save(out, format="JPEG", quality=55, optimize=True)
        return base64.b64encode(out.getvalue()).decode("ascii"), target_w, target_h
    except Exception:
        return None, None, None


async def _stream_loop(device_id: int, serial: str) -> None:
    try:
        while any(device_id in devs for devs in _watchers.values()):
            b64, w, h = await asyncio.to_thread(_capture_jpeg_b64, serial)
            if b64:
                await sio.emit(
                    "screen_frame",
                    {"device_id": device_id, "frame_b64": b64, "width": w, "height": h},
                )
            await asyncio.sleep(0.35)
    except asyncio.CancelledError:
        pass
    finally:
        _active_streams.pop(device_id, None)


async def ensure_adb_streams(sid: str, device_ids: list[int]) -> None:
    _watchers[sid] = set(device_ids)
    db = SessionLocal()
    try:
        adb_hash = hash_device_token("adb-local")
        devs = (
            db.query(ManagedDevice)
            .filter(
                ManagedDevice.id.in_(device_ids),
                ManagedDevice.device_token_hash == adb_hash,
                ManagedDevice.connection_status == "online",
            )
            .all()
        )
        for d in devs:
            if d.id not in _active_streams:
                _active_streams[d.id] = asyncio.create_task(_stream_loop(d.id, d.device_uid))
    finally:
        db.close()


def remove_watcher(sid: str) -> None:
    _watchers.pop(sid, None)
