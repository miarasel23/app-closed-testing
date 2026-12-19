"""Device Groups, Secure Pairing, and Managed Device CRUD/Revocation endpoints."""

from datetime import datetime, timedelta, timezone
import json
import re
import secrets
import shutil
import socket
import subprocess
import threading
import time
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, log_activity, require_roles
from app.models.core import DeviceGroup, ManagedDevice, PairingToken, User
from app.realtime.hub import hash_device_token, hub
from app.schemas.devices import (
    DeviceGroupCreate,
    DeviceGroupResponse,
    ManagedDeviceResponse,
    ManagedDeviceUpdate,
    PairingAuthorizeRequest,
    PairingAuthorizeResponse,
    PairingCreateRequest,
    PairingTokenResponse,
)

router = APIRouter(tags=["Devices, Groups & Pairing"])

_last_adb_sync_ts: float = 0.0


def auto_sync_local_adb_devices(db: Session, owner_id: int, force: bool = False) -> None:
    """Auto-discover & connect local Wi-Fi Wireless Debugging (mDNS) or USB ADB devices."""
    global _last_adb_sync_ts
    now_mono = time.monotonic()
    if not force and (now_mono - _last_adb_sync_ts) < 10.0:
        return
    _last_adb_sync_ts = now_mono

    adb_bin = shutil.which("adb") or "/Users/mdraselmia/Library/Android/sdk/platform-tools/adb"
    try:
        mdns = subprocess.run([adb_bin, "mdns", "services"], capture_output=True, text=True, timeout=4)
        for line in mdns.stdout.splitlines():
            if "_adb-tls-connect._tcp" in line:
                parts = line.split()
                if parts and ":" in parts[-1]:
                    subprocess.run([adb_bin, "connect", parts[-1]], capture_output=True, text=True, timeout=4)

        devs = subprocess.run([adb_bin, "devices", "-l"], capture_output=True, text=True, timeout=4)
        online_serials: set[str] = set()
        seen_models: set[str] = set()
        for line in devs.stdout.splitlines()[1:]:
            parts = line.split()
            if len(parts) >= 2 and parts[1] == "device":
                serial = parts[0]
                if ":" in serial and any("_adb-tls-connect._tcp" in l for l in devs.stdout.splitlines()):
                    continue
                model = next((p.split(":", 1)[1] for p in parts if p.startswith("model:")), "Android Device")
                if model in seen_models:
                    continue
                seen_models.add(model)
                online_serials.add(serial)

                w, h, bat = 720, 1600, None
                wm = subprocess.run([adb_bin, "-s", serial, "shell", "wm", "size"], capture_output=True, text=True, timeout=4)
                m = re.search(r"(\d+)x(\d+)", wm.stdout)
                if m:
                    w, h = int(m.group(1)), int(m.group(2))
                bt = subprocess.run([adb_bin, "-s", serial, "shell", "dumpsys", "battery"], capture_output=True, text=True, timeout=4)
                for bline in bt.stdout.splitlines():
                    if "level:" in bline:
                        try:
                            bat = int(bline.split("level:")[1].strip())
                        except ValueError:
                            pass

                existing = db.query(ManagedDevice).filter(ManagedDevice.device_uid == serial).first()
                now = datetime.now(timezone.utc)
                if existing:
                    existing.deleted_at = None
                    existing.is_authorized = True
                    existing.connection_status = "online"
                    existing.screen_width = w
                    existing.screen_height = h
                    if bat is not None:
                        existing.battery_level = bat
                    existing.last_active_at = now
                else:
                    db.add(
                        ManagedDevice(
                            device_uid=serial,
                            owner_id=owner_id,
                            device_name=model,
                            device_type="android",
                            model=model,
                            os_version="Android (ADB)",
                            ip_address=serial.split(":")[0] if ":" in serial else "Wireless ADB",
                            network_type="wifi" if (":" in serial or "_adb-tls-" in serial) else "usb",
                            connection_status="online",
                            battery_level=bat,
                            screen_width=w,
                            screen_height=h,
                            is_authorized=True,
                            accessibility_enabled=True,
                            screen_capture_granted=True,
                            device_token_hash=hash_device_token("adb-local"),
                            last_active_at=now,
                        )
                    )

        # Mark previously-ADB devices offline if no longer connected
        adb_hash = hash_device_token("adb-local")
        for dev in db.query(ManagedDevice).filter(ManagedDevice.device_token_hash == adb_hash).all():
            if dev.device_uid not in online_serials and dev.connection_status == "online":
                dev.connection_status = "offline"
        db.commit()
    except Exception:
        pass


@router.get("/groups", response_model=List[DeviceGroupResponse])
def list_groups(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(DeviceGroup)
    if "admin" not in current_user.role_names:
        q = q.filter(DeviceGroup.owner_id == current_user.id)
    return q.order_by(DeviceGroup.created_at.desc()).all()


@router.post("/groups", response_model=DeviceGroupResponse, status_code=status.HTTP_201_CREATED)
def create_group(
    payload: DeviceGroupCreate,
    current_user: User = Depends(require_roles("operator", "admin")),
    db: Session = Depends(get_db),
):
    group = DeviceGroup(owner_id=current_user.id, **payload.model_dump())
    db.add(group)
    db.commit()
    db.refresh(group)
    log_activity(
        db,
        user_id=current_user.id,
        event_type="group.create",
        message=f"Created device group '{group.name}'",
    )
    return group


@router.delete("/groups/{group_id}")
def delete_group(
    group_id: int,
    current_user: User = Depends(require_roles("operator", "admin")),
    db: Session = Depends(get_db),
):
    group = db.query(DeviceGroup).filter(DeviceGroup.id == group_id).first()
    if not group:
        raise HTTPException(status_code=404, detail="Group not found.")
    if "admin" not in current_user.role_names and group.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized.")
    db.delete(group)
    db.commit()
    return {"message": "Group deleted."}


@router.post("/pairing/adb-qr")
def create_adb_wireless_qr(
    current_user: User = Depends(require_roles("operator", "admin")),
):
    """
    Generate an Android Developer Options 'Pair device with QR code' payload
    (WIFI:T:ADB;S:<service>;P:<password>;;) and listen via `adb mdns services`
    to automatically pair and connect the phone when scanned.
    """
    service_name = f"ADB_WIFI_{secrets.token_hex(4)}"
    password = secrets.token_hex(6)
    qr_payload = f"WIFI:T:ADB;S:{service_name};P:{password};;"
    owner_id = current_user.id

    def _watch_and_pair():
        adb_bin = shutil.which("adb") or "/Users/mdraselmia/Library/Android/sdk/platform-tools/adb"
        deadline = time.monotonic() + 120.0
        while time.monotonic() < deadline:
            try:
                mdns = subprocess.run([adb_bin, "mdns", "services"], capture_output=True, text=True, timeout=5)
                for line in mdns.stdout.splitlines():
                    if "_adb-tls-pairing._tcp" in line:
                        parts = line.split()
                        ip_port = parts[-1] if parts else ""
                        if ":" in ip_port and (service_name in line or len(parts) >= 3):
                            pair_res = subprocess.run(
                                [adb_bin, "pair", ip_port, password],
                                capture_output=True,
                                text=True,
                                timeout=10,
                            )
                            if pair_res.returncode == 0 and "Successfully paired" in pair_res.stdout:
                                db = SessionLocal()
                                try:
                                    auto_sync_local_adb_devices(db, owner_id, force=True)
                                finally:
                                    db.close()
                                return
            except Exception:
                pass
            time.sleep(2.0)

    from app.core.database import SessionLocal
    threading.Thread(target=_watch_and_pair, daemon=True).start()
    return {"qr_payload": qr_payload, "service_name": service_name, "expires_in_seconds": 120}


@router.get("/pairing/server-info")
def get_pairing_server_info(request: Request, current_user: User = Depends(get_current_user)):
    """Return the LAN-reachable server URL so QR codes work from phones on Wi-Fi."""
    port = request.url.port or 8001
    scheme = request.url.scheme or "http"
    lan_ip = "127.0.0.1"
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        lan_ip = s.getsockname()[0]
        s.close()
    except Exception:
        pass
    return {"server_url": f"{scheme}://{lan_ip}:{port}", "lan_ip": lan_ip, "port": port}


@router.post("/pairing/create", response_model=PairingTokenResponse, status_code=201)
def create_pairing_token(
    payload: PairingCreateRequest,
    request: Request,
    current_user: User = Depends(require_roles("operator", "admin")),
    db: Session = Depends(get_db),
):
    """Generate a short-lived 6-digit pairing code and QR payload for explicit device enrollment."""
    code = f"{secrets.randbelow(900000) + 100000}"
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=payload.expires_in_minutes)
    token = PairingToken(
        code=code,
        created_by=current_user.id,
        group_id=payload.group_id,
        expires_at=expires_at,
    )
    db.add(token)
    db.commit()
    db.refresh(token)

    base_url = str(request.base_url).rstrip("/")
    qr_payload = json.dumps({"server": base_url, "pairing_code": code})

    log_activity(
        db,
        user_id=current_user.id,
        event_type="pairing.created",
        message=f"Generated pairing code {code} (expires in {payload.expires_in_minutes}m)",
        ip_address=request.client.host if request.client else None,
    )
    return PairingTokenResponse(
        id=token.id,
        code=token.code,
        group_id=token.group_id,
        expires_at=token.expires_at,
        qr_payload=qr_payload,
    )


@router.post("/pairing/authorize", response_model=PairingAuthorizeResponse)
def authorize_device(
    payload: PairingAuthorizeRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Called by the Android/PC agent with a valid pairing code to obtain a persistent device token."""
    now = datetime.now(timezone.utc)
    pt = (
        db.query(PairingToken)
        .filter(PairingToken.code == payload.pairing_code.strip(), PairingToken.used_at.is_(None))
        .first()
    )
    if not pt:
        raise HTTPException(status_code=400, detail="Invalid or already used pairing code.")
    expires = pt.expires_at if pt.expires_at.tzinfo else pt.expires_at.replace(tzinfo=timezone.utc)
    if expires < now:
        raise HTTPException(status_code=400, detail="Pairing code has expired.")

    raw_token = secrets.token_urlsafe(36)
    token_hash = hash_device_token(raw_token)
    client_ip = request.client.host if request.client else None

    device = db.query(ManagedDevice).filter(ManagedDevice.device_uid == payload.device_uid).first()
    if device:
        device.owner_id = pt.created_by
        device.group_id = pt.group_id or device.group_id
        device.device_name = payload.device_name
        device.device_type = payload.device_type
        device.model = payload.model
        device.os_version = payload.os_version
        device.ip_address = client_ip
        device.network_type = payload.network_type
        device.screen_width = payload.screen_width
        device.screen_height = payload.screen_height
        device.battery_level = payload.battery_level
        device.accessibility_enabled = payload.accessibility_enabled
        device.screen_capture_granted = payload.screen_capture_granted
        device.is_authorized = True
        device.connection_status = "offline"
        device.device_token_hash = token_hash
        device.deleted_at = None
        device.last_active_at = now
    else:
        device = ManagedDevice(
            device_uid=payload.device_uid,
            owner_id=pt.created_by,
            group_id=pt.group_id,
            device_name=payload.device_name,
            device_type=payload.device_type,
            model=payload.model,
            os_version=payload.os_version,
            ip_address=client_ip,
            network_type=payload.network_type,
            connection_status="offline",
            battery_level=payload.battery_level,
            screen_width=payload.screen_width,
            screen_height=payload.screen_height,
            is_authorized=True,
            accessibility_enabled=payload.accessibility_enabled,
            screen_capture_granted=payload.screen_capture_granted,
            device_token_hash=token_hash,
            last_active_at=now,
        )
        db.add(device)

    pt.used_at = now
    pt.used_by_device_uid = payload.device_uid
    db.commit()
    db.refresh(device)

    log_activity(
        db,
        user_id=pt.created_by,
        device_id=device.id,
        event_type="device.paired",
        message=f"Authorized device '{device.device_name}' ({device.model}, {device.device_type})",
        ip_address=client_ip,
    )

    ws_scheme = "wss" if request.url.scheme == "https" else "ws"
    host = request.headers.get("host", "localhost:8000")
    ws_url = f"{ws_scheme}://{host}/ws/device/{device.device_uid}?token={raw_token}"

    return PairingAuthorizeResponse(
        device_id=device.id,
        device_uid=device.device_uid,
        device_token=raw_token,
        ws_url=ws_url,
        message="Device authorized. Connect to ws_url to start remote session.",
    )


@router.get("/devices", response_model=List[ManagedDeviceResponse])
def list_devices(
    group_id: Optional[int] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    search: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    auto_sync_local_adb_devices(db, current_user.id)
    q = db.query(ManagedDevice).filter(ManagedDevice.deleted_at.is_(None))
    if "admin" not in current_user.role_names:
        q = q.filter(ManagedDevice.owner_id == current_user.id)
    if group_id is not None:
        q = q.filter(ManagedDevice.group_id == group_id)
    if status_filter:
        q = q.filter(ManagedDevice.connection_status == status_filter)
    if search:
        like = f"%{search}%"
        q = q.filter((ManagedDevice.device_name.ilike(like)) | (ManagedDevice.model.ilike(like)))
    return q.order_by(ManagedDevice.connection_status.desc(), ManagedDevice.created_at.desc()).all()


@router.patch("/devices/{device_id}", response_model=ManagedDeviceResponse)
def update_device(
    device_id: int,
    payload: ManagedDeviceUpdate,
    current_user: User = Depends(require_roles("operator", "admin")),
    db: Session = Depends(get_db),
):
    dev = db.query(ManagedDevice).filter(ManagedDevice.id == device_id, ManagedDevice.deleted_at.is_(None)).first()
    if not dev:
        raise HTTPException(status_code=404, detail="Device not found.")
    if "admin" not in current_user.role_names and dev.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(dev, k, v)
    db.commit()
    db.refresh(dev)
    return dev


@router.post("/devices/{device_id}/disconnect")
async def disconnect_device(
    device_id: int,
    current_user: User = Depends(require_roles("operator", "admin")),
    db: Session = Depends(get_db),
):
    dev = db.query(ManagedDevice).filter(ManagedDevice.id == device_id, ManagedDevice.deleted_at.is_(None)).first()
    if not dev:
        raise HTTPException(status_code=404, detail="Device not found.")
    await hub.disconnect_device(dev.id, dev.device_uid, reason="Disconnected by operator")
    dev.connection_status = "offline"
    db.commit()
    log_activity(
        db,
        user_id=current_user.id,
        device_id=dev.id,
        event_type="device.disconnected",
        message=f"Disconnected '{dev.device_name}'",
    )
    return {"message": "Device disconnected."}


@router.post("/devices/{device_id}/revoke")
async def revoke_device(
    device_id: int,
    current_user: User = Depends(require_roles("operator", "admin")),
    db: Session = Depends(get_db),
):
    dev = db.query(ManagedDevice).filter(ManagedDevice.id == device_id, ManagedDevice.deleted_at.is_(None)).first()
    if not dev:
        raise HTTPException(status_code=404, detail="Device not found.")
    await hub.disconnect_device(dev.id, dev.device_uid, reason="Authorization revoked")
    dev.is_authorized = False
    dev.connection_status = "revoked"
    db.commit()
    log_activity(
        db,
        user_id=current_user.id,
        device_id=dev.id,
        event_type="device.revoked",
        message=f"Revoked authorization for '{dev.device_name}'",
    )
    return {"message": "Device authorization revoked."}


@router.delete("/devices/{device_id}")
async def delete_device(
    device_id: int,
    current_user: User = Depends(require_roles("operator", "admin")),
    db: Session = Depends(get_db),
):
    dev = db.query(ManagedDevice).filter(ManagedDevice.id == device_id, ManagedDevice.deleted_at.is_(None)).first()
    if not dev:
        raise HTTPException(status_code=404, detail="Device not found.")
    await hub.disconnect_device(dev.id, dev.device_uid, reason="Device removed")
    dev.deleted_at = datetime.now(timezone.utc)
    dev.is_authorized = False
    dev.connection_status = "revoked"
    db.commit()
    return {"message": "Device removed."}


@router.post("/devices/sync-adb", response_model=List[ManagedDeviceResponse])
def sync_local_wireless_adb(
    current_user: User = Depends(require_roles("operator", "admin")),
    db: Session = Depends(get_db),
):
    """Auto-discover & connect local Wi-Fi Wireless Debugging (mDNS) or USB ADB devices."""
    auto_sync_local_adb_devices(db, current_user.id, force=True)
    return list_devices(current_user=current_user, db=db)
