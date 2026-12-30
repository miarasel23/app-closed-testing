"""Dashboard summary, Remote Sessions, Synchronized Multi-Device Control, File Transfer, and Logs."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import get_current_user, log_activity, require_roles
from app.core.socketio_server import sio
from app.models.core import (
    ActivityLog,
    AppSubmission,
    DeviceCommand,
    DeviceGroup,
    FileTransfer,
    ManagedDevice,
    PlatformSetting,
    RemoteSession,
    SavedPackage,
    TestReport,
    User,
)
from app.realtime.hub import hash_device_token, hub
from app.schemas.control import (
    ActivityLogResponse,
    AppSubmissionCreate,
    AppSubmissionResponse,
    AutoCheckSummary,
    BatchCheckRequest,
    ControlDispatchRequest,
    ControlDispatchResponse,
    DashboardSummaryResponse,
    DeviceCheckReport,
    PricingUpdateRequest,
    SavedPackageCreate,
    SavedPackageResponse,
    SessionCreateRequest,
    SessionResponse,
)

router = APIRouter(tags=["Remote Control, Sessions & Dashboard"])


@router.get("/dashboard/summary", response_model=DashboardSummaryResponse)
def get_dashboard_summary(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.api.devices import auto_sync_local_adb_devices
    auto_sync_local_adb_devices(db, current_user.id)
    dev_q = db.query(ManagedDevice).filter(ManagedDevice.deleted_at.is_(None))
    grp_q = db.query(DeviceGroup)
    sess_q = db.query(RemoteSession).filter(RemoteSession.status == "active")
    cmd_q = db.query(DeviceCommand)

    if "admin" not in current_user.role_names:
        dev_q = dev_q.filter(ManagedDevice.owner_id == current_user.id)
        grp_q = grp_q.filter(DeviceGroup.owner_id == current_user.id)
        sess_q = sess_q.filter(RemoteSession.operator_id == current_user.id)
        cmd_q = cmd_q.filter(DeviceCommand.operator_id == current_user.id)

    total = dev_q.count()
    online = dev_q.filter(ManagedDevice.connection_status == "online").count()
    offline = total - online
    return DashboardSummaryResponse(
        total_registered_devices=total,
        online_devices=online,
        offline_devices=offline,
        active_remote_sessions=sess_q.count(),
        total_groups=grp_q.count(),
        recent_commands_count=cmd_q.count(),
    )


@router.get("/webrtc/ice-servers")
def get_ice_servers(current_user: User = Depends(get_current_user)):
    """Return STUN/TURN ICE server configuration for cross-network WebRTC screen streaming."""
    servers = [{"urls": [settings.STUN_URL]}]
    if settings.TURN_URL:
        turn_entry: dict = {"urls": [settings.TURN_URL]}
        if settings.TURN_USERNAME:
            turn_entry["username"] = settings.TURN_USERNAME
        if settings.TURN_CREDENTIAL:
            turn_entry["credential"] = settings.TURN_CREDENTIAL
        servers.append(turn_entry)
    return {"iceServers": servers}


@router.post("/sessions", response_model=SessionResponse, status_code=201)
def create_session(
    payload: SessionCreateRequest,
    current_user: User = Depends(require_roles("operator", "admin")),
    db: Session = Depends(get_db),
):
    sess = RemoteSession(
        session_uid=str(uuid.uuid4()),
        operator_id=current_user.id,
        control_mode=payload.control_mode,
        target_device_ids_json=payload.target_device_ids,
        master_device_id=payload.master_device_id,
        status="active",
    )
    db.add(sess)
    db.commit()
    db.refresh(sess)
    log_activity(
        db,
        user_id=current_user.id,
        event_type="session.started",
        message=f"Started {payload.control_mode} remote session ({sess.session_uid})",
    )
    return sess


@router.get("/sessions", response_model=List[SessionResponse])
def list_sessions(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(RemoteSession)
    if "admin" not in current_user.role_names:
        q = q.filter(RemoteSession.operator_id == current_user.id)
    return q.order_by(RemoteSession.started_at.desc()).limit(50).all()


@router.post("/sessions/{session_id}/end", response_model=SessionResponse)
def end_session(
    session_id: int,
    current_user: User = Depends(require_roles("operator", "admin")),
    db: Session = Depends(get_db),
):
    sess = db.query(RemoteSession).filter(RemoteSession.id == session_id).first()
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found.")
    sess.status = "ended"
    sess.ended_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(sess)
    return sess


@router.post("/control/dispatch", response_model=ControlDispatchResponse)
async def dispatch_control_action(
    payload: ControlDispatchRequest,
    current_user: User = Depends(require_roles("operator", "admin")),
    db: Session = Depends(get_db),
):
    """
    Execute a control action on All Devices, Selected Devices, or a Single Device simultaneously.
    """
    q = db.query(ManagedDevice).filter(
        ManagedDevice.deleted_at.is_(None),
        ManagedDevice.is_authorized.is_(True),
    )
    if "admin" not in current_user.role_names:
        q = q.filter(ManagedDevice.owner_id == current_user.id)

    if payload.control_mode == "all":
        devices = q.all()
    elif payload.control_mode in {"selected", "single"}:
        if not payload.target_device_ids:
            raise HTTPException(status_code=400, detail="target_device_ids is required for selected/single mode.")
        devices = q.filter(ManagedDevice.id.in_(payload.target_device_ids)).all()
    else:
        devices = []

    if not devices:
        raise HTTPException(status_code=404, detail="No authorized target devices found.")

    command_ids: dict[int, int] = {}
    for d in devices:
        cmd = DeviceCommand(
            session_id=payload.session_id,
            operator_id=current_user.id,
            device_id=d.id,
            action_type=payload.action_type,
            payload_json=payload.payload,
            status="dispatched",
        )
        db.add(cmd)
        db.flush()
        command_ids[d.id] = cmd.id
    db.commit()

    target_ids = [d.id for d in devices]
    ws_ids = [d.id for d in devices if hub.is_online(d.id)]
    adb_devs = [d for d in devices if not hub.is_online(d.id) and d.device_token_hash == hash_device_token("adb-local")]

    sent_ids, offline_ids = await hub.fan_out_command(
        ws_ids, payload.action_type, payload.payload, command_ids=command_ids
    )

    check_report: Optional[AutoCheckSummary] = None
    device_reports: List[DeviceCheckReport] = []
    checked_pkg: Optional[str] = None

    if adb_devs:
        import concurrent.futures
        import re
        import shutil
        import subprocess
        import time

        adb_bin = shutil.which("adb") or "/Users/mdraselmia/Library/Android/sdk/platform-tools/adb"

        def _process_adb_device(d: ManagedDevice):
            try:
                return _process_adb_device_inner(d)
            except Exception:
                return (False, d.id, None, None)

        def _process_adb_device_inner(d: ManagedDevice):
            w = d.screen_width or 720
            h = d.screen_height or 1600
            cmd_args = None
            if payload.action_type == "tap":
                x = int(float(payload.payload.get("x_norm", 0.5)) * w)
                y = int(float(payload.payload.get("y_norm", 0.5)) * h)
                cmd_args = [adb_bin, "-s", d.device_uid, "shell", "input", "tap", str(x), str(y)]
            elif payload.action_type == "swipe":
                if "x1_norm" in payload.payload and "x2_norm" in payload.payload:
                    coords = (
                        int(float(payload.payload["x1_norm"]) * w),
                        int(float(payload.payload["y1_norm"]) * h),
                        int(float(payload.payload["x2_norm"]) * w),
                        int(float(payload.payload["y2_norm"]) * h),
                    )
                else:
                    dir_val = payload.payload.get("direction", "up")
                    cx, cy = w // 2, h // 2
                    coords = {
                        "up": (cx, int(h * 0.75), cx, int(h * 0.25)),
                        "down": (cx, int(h * 0.25), cx, int(h * 0.75)),
                        "left": (int(w * 0.8), cy, int(w * 0.2), cy),
                        "right": (int(w * 0.2), cy, int(w * 0.8), cy),
                    }.get(dir_val, (cx, int(h * 0.7), cx, int(h * 0.3)))
                cmd_args = [adb_bin, "-s", d.device_uid, "shell", "input", "swipe", *map(str, coords), "300"]
            elif payload.action_type == "text":
                txt = str(payload.payload.get("text", "")).replace(" ", "%s")
                cmd_args = [adb_bin, "-s", d.device_uid, "shell", "input", "text", txt]
            elif payload.action_type == "back":
                cmd_args = [adb_bin, "-s", d.device_uid, "shell", "input", "keyevent", "4"]
            elif payload.action_type == "home":
                cmd_args = [adb_bin, "-s", d.device_uid, "shell", "input", "keyevent", "3"]
            elif payload.action_type == "recents":
                cmd_args = [adb_bin, "-s", d.device_uid, "shell", "input", "keyevent", "187"]
            elif payload.action_type in {"launch_app", "check_app"}:
                raw_pkg = str(payload.payload.get("package_name", "")).strip()
                m_id = re.search(r"[?&]id=([a-zA-Z0-9_.]+)", raw_pkg)
                m_test = re.search(r"/apps/testing/([a-zA-Z0-9_.]+)", raw_pkg)
                pkg = m_id.group(1) if m_id else (m_test.group(1) if m_test else raw_pkg)

                installed = subprocess.run(
                    [adb_bin, "-s", d.device_uid, "shell", "pm", "path", pkg],
                    capture_output=True, text=True, timeout=6
                )
                if "package:" not in installed.stdout:
                    target_url = raw_pkg if raw_pkg.startswith(("http://", "https://", "market://")) else f"market://details?id={pkg}"
                    subprocess.run([adb_bin, "-s", d.device_uid, "shell", "input", "keyevent", "224"], capture_output=True, timeout=4)
                    subprocess.run(
                        [adb_bin, "-s", d.device_uid, "shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", target_url],
                        capture_output=True, text=True, timeout=8
                    )
                    if payload.action_type == "check_app":
                        now_installed = False
                        for _ in range(20):
                            time.sleep(3)
                            chk = subprocess.run(
                                [adb_bin, "-s", d.device_uid, "shell", "pm", "path", pkg],
                                capture_output=True, text=True, timeout=6
                            )
                            if "package:" in chk.stdout:
                                now_installed = True
                                break
                        if not now_installed:
                            return (False, d.id, pkg, DeviceCheckReport(
                                device_id=d.id, device_name=d.device_name, model=d.model,
                                installed=False, launch_ok=False, ui_ok=False, stability_ok=False,
                                status="not_installed",
                                detail="Opened Google Play Store; tap Install on screen or upload .apk for silent auto-install.",
                            ))
                    else:
                        return (True, d.id, pkg, None)

                if payload.action_type == "launch_app":
                    cmd_args = [adb_bin, "-s", d.device_uid, "shell", "monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"]
                else:
                    launch_ok, ui_ok, stability_ok, crashes, anrs, _ = _run_strict_package_check(
                        adb_bin, d.device_uid, pkg, w, h, max_actions=5
                    )
                    all_ok = launch_ok and ui_ok and stability_ok
                    return (True, d.id, pkg, DeviceCheckReport(
                        device_id=d.id, device_name=d.device_name, model=d.model,
                        installed=True, launch_ok=launch_ok, ui_ok=ui_ok, stability_ok=stability_ok,
                        crash_count=crashes, anr_count=anrs,
                        status="passed" if all_ok else "failed",
                        detail="All launch, UI, and stability checks passed (package-locked)." if all_ok else f"launch={launch_ok}, ui={ui_ok}, crashes={crashes}, anrs={anrs}",
                    ))

            if cmd_args:
                res = subprocess.run(cmd_args, capture_output=True, text=True, timeout=5)
                return (res.returncode == 0, d.id, None, None)
            return (True, d.id, None, None)

        import asyncio as _asyncio

        def _run_adb_pool():
            with concurrent.futures.ThreadPoolExecutor(max_workers=min(10, len(adb_devs))) as pool:
                return list(pool.map(_process_adb_device, adb_devs))

        for ok, did, pkg_found, rep in await _asyncio.to_thread(_run_adb_pool):
            if pkg_found:
                checked_pkg = pkg_found
            if ok:
                sent_ids.append(did)
            else:
                offline_ids.append(did)
            if rep:
                device_reports.append(rep)

    if payload.action_type == "check_app" and checked_pkg:
        installed_cnt = sum(1 for r in device_reports if r.installed)
        passed_cnt = sum(1 for r in device_reports if r.status == "passed")
        failed_cnt = sum(1 for r in device_reports if r.status == "failed")
        check_report = AutoCheckSummary(
            package_name=checked_pkg,
            total_target_devices=len(devices),
            installed_count=installed_cnt,
            checked_count=installed_cnt,
            passed_count=passed_cnt,
            failed_count=failed_cnt,
            device_reports=device_reports,
        )
        for rep in device_reports:
            db.add(
                TestReport(
                    operator_id=current_user.id,
                    device_id=rep.device_id,
                    device_name=rep.device_name,
                    model=rep.model,
                    package_name=checked_pkg,
                    test_type="auto_check",
                    installed=rep.installed,
                    launch_ok=rep.launch_ok,
                    ui_ok=rep.ui_ok,
                    stability_ok=rep.stability_ok,
                    crash_count=rep.crash_count,
                    anr_count=rep.anr_count,
                    status=rep.status,
                    detail=rep.detail,
                )
            )

    for did in offline_ids:
        db.query(DeviceCommand).filter(DeviceCommand.id == command_ids[did]).update({"status": "failed"})
    db.commit()

    log_activity(
        db,
        user_id=current_user.id,
        event_type="control.dispatch",
        message=f"Dispatched '{payload.action_type}' ({payload.control_mode}) to {len(sent_ids)} online device(s)",
        metadata={"sent_ids": sent_ids, "offline_ids": offline_ids},
    )

    return ControlDispatchResponse(
        dispatched_count=len(sent_ids),
        target_device_ids=sent_ids,
        offline_device_ids=offline_ids,
        action_type=payload.action_type,
        check_report=check_report,
    )


@router.post("/control/install-and-check", response_model=ControlDispatchResponse)
async def install_apk_and_check(
    file: UploadFile = File(...),
    package_name: str = Form(""),
    control_mode: str = Form("all"),
    target_device_ids: str = Form("[]"),
    current_user: User = Depends(require_roles("operator", "admin")),
    db: Session = Depends(get_db),
):
    """Upload an .apk, silently install on all target ADB devices, launch, and run functional checks."""
    import json
    import re
    import shutil
    import subprocess
    import time

    raw = await file.read()
    if not raw or not (file.filename or "").lower().endswith(".apk"):
        raise HTTPException(status_code=400, detail="Please upload a valid .apk file.")

    apk_path = (settings.storage_root / f"temp_{uuid.uuid4().hex}.apk").resolve()
    apk_path.parent.mkdir(parents=True, exist_ok=True)
    apk_path.write_bytes(raw)

    pkg = package_name.strip()
    m_id = re.search(r"[?&]id=([a-zA-Z0-9_.]+)", pkg)
    if m_id:
        pkg = m_id.group(1)
    if not pkg:
        try:
            from androguard.core.apk import APK
            pkg = APK(str(apk_path)).get_package() or ""
        except Exception:
            pkg = ""
    if not pkg:
        raise HTTPException(status_code=400, detail="Could not determine package name from APK; enter package name.")

    try:
        parsed_ids = json.loads(target_device_ids)
    except Exception:
        parsed_ids = []

    q = db.query(ManagedDevice).filter(ManagedDevice.deleted_at.is_(None), ManagedDevice.is_authorized.is_(True))
    if "admin" not in current_user.role_names:
        q = q.filter(ManagedDevice.owner_id == current_user.id)
    if control_mode in {"selected", "single"} and parsed_ids:
        q = q.filter(ManagedDevice.id.in_(parsed_ids))
    devices = q.all()
    if not devices:
        raise HTTPException(status_code=404, detail="No target devices found.")

    adb_bin = shutil.which("adb") or "/Users/mdraselmia/Library/Android/sdk/platform-tools/adb"
    adb_hash = hash_device_token("adb-local")
    sent_ids: list[int] = []
    offline_ids: list[int] = []
    reports: list[DeviceCheckReport] = []

    for d in devices:
        if d.device_token_hash != adb_hash:
            offline_ids.append(d.id)
            continue
        await sio.emit("autocheck_progress", {"percent": 20, "stage": f"Installing APK on {d.device_name}...", "package_name": pkg})
        inst = subprocess.run(
            [adb_bin, "-s", d.device_uid, "install", "-r", "-d", str(apk_path)],
            capture_output=True, text=True, timeout=90
        )
        if inst.returncode != 0 or "Success" not in (inst.stdout + inst.stderr):
            offline_ids.append(d.id)
            reports.append(
                DeviceCheckReport(
                    device_id=d.id, device_name=d.device_name, model=d.model,
                    installed=False, launch_ok=False, ui_ok=False, stability_ok=False,
                    status="failed", detail=f"APK install failed: {(inst.stdout + inst.stderr)[-200:]}",
                )
            )
            continue

        await sio.emit("autocheck_progress", {"percent": 50, "stage": f"Launching {pkg} on {d.device_name}...", "package_name": pkg})
        subprocess.run([adb_bin, "-s", d.device_uid, "logcat", "-c"], capture_output=True, timeout=5)
        launch_res = subprocess.run(
            [adb_bin, "-s", d.device_uid, "shell", "monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"],
            capture_output=True, text=True, timeout=10
        )
        time.sleep(1.5)
        pid_l = subprocess.run([adb_bin, "-s", d.device_uid, "shell", "pidof", pkg], capture_output=True, text=True, timeout=5)
        launch_ok = launch_res.returncode == 0 and bool(pid_l.stdout.strip())

        await sio.emit("autocheck_progress", {"percent": 75, "stage": f"Testing UI functions on {d.device_name}...", "package_name": pkg})
        ui_res = subprocess.run(
            [adb_bin, "-s", d.device_uid, "shell", "monkey", "-p", pkg, "--throttle", "150", "--pct-touch", "60", "--pct-motion", "25", "--pct-nav", "15", "40"],
            capture_output=True, text=True, timeout=25
        )
        pid_u = subprocess.run([adb_bin, "-s", d.device_uid, "shell", "pidof", pkg], capture_output=True, text=True, timeout=5)
        ui_ok = ui_res.returncode == 0 and bool(pid_u.stdout.strip())

        await sio.emit("autocheck_progress", {"percent": 92, "stage": f"Checking logcat crashes on {d.device_name}...", "package_name": pkg})
        lc = subprocess.run([adb_bin, "-s", d.device_uid, "logcat", "-d", "-t", "300"], capture_output=True, text=True, timeout=8)
        pkg_lines = "\n".join(line for line in lc.stdout.splitlines() if pkg in line)
        crashes = len(re.findall(r"(FATAL EXCEPTION|AndroidRuntime:.*Exception|Process .* has died)", pkg_lines, re.IGNORECASE))
        anrs = len(re.findall(r"(ANR in |Application Not Responding)", pkg_lines, re.IGNORECASE))
        stability_ok = crashes == 0 and anrs == 0
        all_ok = launch_ok and ui_ok and stability_ok
        sent_ids.append(d.id)
        reports.append(
            DeviceCheckReport(
                device_id=d.id, device_name=d.device_name, model=d.model,
                installed=True, launch_ok=launch_ok, ui_ok=ui_ok, stability_ok=stability_ok,
                crash_count=crashes, anr_count=anrs,
                status="passed" if all_ok else "failed",
                detail="APK installed, opened, and all checks passed." if all_ok else f"launch={launch_ok}, ui={ui_ok}, crashes={crashes}",
            )
        )

    summary = AutoCheckSummary(
        package_name=pkg,
        total_target_devices=len(devices),
        installed_count=sum(1 for r in reports if r.installed),
        checked_count=sum(1 for r in reports if r.installed),
        passed_count=sum(1 for r in reports if r.status == "passed"),
        failed_count=sum(1 for r in reports if r.status == "failed"),
        device_reports=reports,
    )
    for rep in reports:
        db.add(
            TestReport(
                operator_id=current_user.id,
                device_id=rep.device_id,
                device_name=rep.device_name,
                model=rep.model,
                package_name=pkg,
                test_type="auto_check",
                installed=rep.installed,
                launch_ok=rep.launch_ok,
                ui_ok=rep.ui_ok,
                stability_ok=rep.stability_ok,
                crash_count=rep.crash_count,
                anr_count=rep.anr_count,
                status=rep.status,
                detail=rep.detail,
            )
        )
    db.commit()
    await sio.emit("autocheck_progress", {"percent": 100, "stage": "Completed!", "package_name": pkg})
    return ControlDispatchResponse(
        dispatched_count=len(sent_ids),
        target_device_ids=sent_ids,
        offline_device_ids=offline_ids,
        action_type="check_app",
        check_report=summary,
    )


@router.post("/control/files/{device_id}")
async def send_file_to_device(
    device_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles("operator", "admin")),
    db: Session = Depends(get_db),
):
    """Upload a file and request user-approved transfer to an authorized online device."""
    dev = db.query(ManagedDevice).filter(ManagedDevice.id == device_id, ManagedDevice.deleted_at.is_(None)).first()
    if not dev or not dev.is_authorized:
        raise HTTPException(status_code=404, detail="Authorized device not found.")

    raw = await file.read()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(raw) == 0 or len(raw) > max_bytes:
        raise HTTPException(status_code=400, detail="Invalid file size.")

    safe_name = Path(file.filename or "transfer.bin").name
    key = f"transfers/dev_{dev.id}/{uuid.uuid4().hex}_{safe_name}"
    target = (settings.storage_root / key).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(raw)

    ft = FileTransfer(
        device_id=dev.id,
        uploaded_by=current_user.id,
        file_name=safe_name,
        file_size_bytes=len(raw),
        storage_key=key,
        status="pending_permission",
    )
    db.add(ft)
    db.commit()
    db.refresh(ft)

    await hub.send_to_device(
        dev.id,
        {
            "type": "file_transfer_request",
            "transfer_id": ft.id,
            "file_name": ft.file_name,
            "file_size_bytes": ft.file_size_bytes,
            "download_path": f"/api/control/files/download/{ft.id}",
        },
    )
    log_activity(
        db,
        user_id=current_user.id,
        device_id=dev.id,
        event_type="file_transfer.requested",
        message=f"Requested file transfer '{safe_name}' to {dev.device_name}",
    )
    return {"transfer_id": ft.id, "file_name": ft.file_name, "status": ft.status}


@router.get("/logs", response_model=List[ActivityLogResponse])
def list_activity_logs(
    device_id: Optional[int] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(ActivityLog)
    if "admin" not in current_user.role_names:
        q = q.filter(ActivityLog.user_id == current_user.id)
    if device_id is not None:
        q = q.filter(ActivityLog.device_id == device_id)
    return q.order_by(ActivityLog.created_at.desc()).limit(limit).all()


@router.get("/reports")
def list_test_reports(
    package_name: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    """Public endpoint: search test reports by package name without login."""
    q = db.query(TestReport)
    if package_name and package_name.strip():
        pkg_clean = package_name.strip()
        q = q.filter(TestReport.package_name.ilike(f"%{pkg_clean}%"))

    rows = q.order_by(TestReport.created_at.desc()).limit(200).all()
    distinct_devices = {r.device_id for r in rows}
    return {
        "package_name": package_name.strip() if package_name and package_name.strip() else None,
        "total_reports": len(rows),
        "devices_tested_count": len(distinct_devices),
        "passed_count": sum(1 for r in rows if r.status == "passed"),
        "failed_count": sum(1 for r in rows if r.status == "failed"),
        "not_installed_count": sum(1 for r in rows if r.status == "not_installed"),
        "reports": [
            {
                "id": r.id,
                "device_id": r.device_id,
                "device_name": r.device_name,
                "model": r.model,
                "package_name": r.package_name,
                "test_type": r.test_type,
                "installed": r.installed,
                "launch_ok": r.launch_ok,
                "ui_ok": r.ui_ok,
                "stability_ok": r.stability_ok,
                "crash_count": r.crash_count,
                "anr_count": r.anr_count,
                "status": r.status,
                "detail": r.detail,
                "created_at": r.created_at,
            }
            for r in rows
        ],
    }


def _get_price_per_package(db: Session) -> float:
    row = db.query(PlatformSetting).filter(PlatformSetting.setting_key == "price_per_package").first()
    if row:
        try:
            return float(row.setting_value)
        except ValueError:
            pass
    return 5.0


@router.get("/pricing")
def get_dynamic_pricing(db: Session = Depends(get_db)):
    """Public endpoint returning current admin-configured price per package."""
    return {"price_per_package": _get_price_per_package(db)}


@router.put("/admin/pricing")
def update_dynamic_pricing(
    payload: PricingUpdateRequest,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    """Admin-only endpoint to set dynamic price per package."""
    row = db.query(PlatformSetting).filter(PlatformSetting.setting_key == "price_per_package").first()
    if not row:
        row = PlatformSetting(setting_key="price_per_package", setting_value=str(payload.price_per_package))
        db.add(row)
    else:
        row.setting_value = str(payload.price_per_package)
    db.commit()
    log_activity(
        db,
        user_id=current_user.id,
        event_type="pricing.updated",
        message=f"Admin set price_per_package to {payload.price_per_package}",
    )
    return {"price_per_package": float(row.setting_value)}


@router.post("/submissions", response_model=AppSubmissionResponse, status_code=201)
def create_app_submission(payload: AppSubmissionCreate, db: Session = Depends(get_db)):
    """Public submission form: accepts phone number + 1 or more package names and computes dynamic price."""
    cleaned = [p.strip() for p in payload.package_names if p and p.strip()]
    if not cleaned:
        raise HTTPException(status_code=400, detail="At least one valid package name is required.")

    unit_price = _get_price_per_package(db)
    pkg_count = len(cleaned)
    total_price = round(unit_price * pkg_count, 2)

    sub = AppSubmission(
        phone_number=payload.phone_number.strip(),
        package_names_json=cleaned,
        package_count=pkg_count,
        unit_price=unit_price,
        total_price=total_price,
        status="pending",
    )
    db.add(sub)
    db.commit()
    db.refresh(sub)
    return sub


@router.get("/submissions", response_model=List[AppSubmissionResponse])
def list_app_submissions(
    current_user: User = Depends(require_roles("operator", "admin")),
    db: Session = Depends(get_db),
):
    return db.query(AppSubmission).order_by(AppSubmission.created_at.desc()).limit(200).all()


_batch_cancel_requested = False


def _extract_pkg_name(raw: str) -> str:
    import re
    raw = raw.strip()
    m_id = re.search(r"[?&]id=([a-zA-Z0-9_.]+)", raw)
    if m_id:
        return m_id.group(1)
    m_test = re.search(r"/apps/testing/([a-zA-Z0-9_.]+)", raw)
    if m_test:
        return m_test.group(1)
    return raw


def _purge_expired_packages(db: Session) -> None:
    """Automatically delete saved packages whose 60-day expiration has passed."""
    now = datetime.now(timezone.utc)
    db.query(SavedPackage).filter(SavedPackage.expires_at <= now).delete(synchronize_session=False)
    db.commit()


def _to_saved_package_response(sp: SavedPackage) -> SavedPackageResponse:
    now = datetime.now(timezone.utc)
    exp = sp.expires_at if sp.expires_at.tzinfo else sp.expires_at.replace(tzinfo=timezone.utc)
    days = max(0, (exp - now).days)
    return SavedPackageResponse(
        id=sp.id,
        package_name=sp.package_name,
        source_url=sp.source_url,
        created_at=sp.created_at,
        expires_at=sp.expires_at,
        days_remaining=days,
    )


@router.get("/saved-packages", response_model=List[SavedPackageResponse])
def list_saved_packages(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _purge_expired_packages(db)
    rows = (
        db.query(SavedPackage)
        .filter(SavedPackage.owner_id == current_user.id)
        .order_by(SavedPackage.created_at.desc())
        .all()
    )
    return [_to_saved_package_response(r) for r in rows]


@router.post("/saved-packages", response_model=SavedPackageResponse, status_code=201)
def save_package(
    payload: SavedPackageCreate,
    current_user: User = Depends(require_roles("operator", "admin")),
    db: Session = Depends(get_db),
):
    _purge_expired_packages(db)
    raw = payload.package_name.strip()
    pkg = _extract_pkg_name(raw)
    if not pkg:
        raise HTTPException(status_code=400, detail="Invalid package name.")

    now = datetime.now(timezone.utc)
    expires = now + timedelta(days=60)
    existing = (
        db.query(SavedPackage)
        .filter(SavedPackage.owner_id == current_user.id, SavedPackage.package_name == pkg)
        .first()
    )
    if existing:
        existing.expires_at = expires
        existing.source_url = raw
        db.commit()
        db.refresh(existing)
        return _to_saved_package_response(existing)

    sp = SavedPackage(
        owner_id=current_user.id,
        package_name=pkg,
        source_url=raw,
        created_at=now,
        expires_at=expires,
    )
    db.add(sp)
    db.commit()
    db.refresh(sp)
    return _to_saved_package_response(sp)


@router.delete("/saved-packages/{package_id}")
def delete_saved_package(
    package_id: int,
    current_user: User = Depends(require_roles("operator", "admin")),
    db: Session = Depends(get_db),
):
    sp = (
        db.query(SavedPackage)
        .filter(SavedPackage.id == package_id, SavedPackage.owner_id == current_user.id)
        .first()
    )
    if not sp:
        raise HTTPException(status_code=404, detail="Saved package not found.")
    db.delete(sp)
    db.commit()
    return {"message": "Saved package deleted."}


def _get_foreground_package(adb_bin: str, serial: str) -> Optional[str]:
    """Return the currently resumed foreground Android package name."""
    import re
    import subprocess

    for cmd in (
        [adb_bin, "-s", serial, "shell", "dumpsys", "activity", "activities"],
        [adb_bin, "-s", serial, "shell", "dumpsys", "window", "windows"],
    ):
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
            for line in proc.stdout.splitlines():
                if any(k in line for k in ("mResumedActivity", "topResumedActivity", "mCurrentFocus")):
                    m = re.search(r"([a-zA-Z0-9_]+(?:\.[a-zA-Z0-9_]+)+)/", line)
                    if m:
                        return m.group(1)
        except Exception:
            pass
    return None


def _ensure_package_foreground(adb_bin: str, serial: str, pkg: str) -> bool:
    """Keep the target package in the foreground; relaunch if focus left the app."""
    import subprocess
    import time

    fg = _get_foreground_package(adb_bin, serial)
    if fg == pkg:
        return True
    subprocess.run(
        [adb_bin, "-s", serial, "shell", "monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"],
        capture_output=True,
        text=True,
        timeout=8,
    )
    time.sleep(1.0)
    fg_after = _get_foreground_package(adb_bin, serial)
    if fg_after == pkg:
        return True
    pid = subprocess.run([adb_bin, "-s", serial, "shell", "pidof", pkg], capture_output=True, text=True, timeout=4)
    return bool(pid.stdout.strip()) and fg_after in (pkg, None)


def _get_in_app_targets(adb_bin: str, serial: str, pkg: str, w: int, h: int) -> list[tuple[int, int]]:
    """Extract safe clickable coordinates strictly belonging to `pkg`."""
    import re
    import subprocess
    import xml.etree.ElementTree as ET

    try:
        proc = subprocess.run(
            [adb_bin, "-s", serial, "exec-out", "uiautomator", "dump", "/dev/tty"],
            capture_output=True,
            text=True,
            timeout=7,
        )
    except Exception:
        return []

    xml_start = proc.stdout.find("<?xml")
    if xml_start == -1:
        xml_start = proc.stdout.find("<hierarchy")
    if xml_start == -1:
        return []
    xml_text = proc.stdout[xml_start:]
    xml_end = xml_text.rfind("</hierarchy>")
    if xml_end != -1:
        xml_text = xml_text[: xml_end + len("</hierarchy>")]
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []

    min_x, max_x = int(w * 0.04), int(w * 0.96)
    min_y, max_y = int(h * 0.08), int(h * 0.90)
    targets: list[tuple[int, int]] = []
    for node in root.iter("node"):
        if node.attrib.get("package") != pkg:
            continue
        if node.attrib.get("clickable") != "true":
            continue
        bounds = node.attrib.get("bounds", "")
        m = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", bounds)
        if not m:
            continue
        x1, y1, x2, y2 = map(int, m.groups())
        cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
        if min_x <= cx <= max_x and min_y <= cy <= max_y:
            targets.append((cx, cy))
    return targets


def _run_strict_package_check(
    adb_bin: str, serial: str, pkg: str, w: int, h: int, max_actions: int = 5
) -> tuple[bool, bool, bool, int, int, str]:
    """
    Launch and test ONLY `pkg` using package-filtered UI interactions.
    Never taps or swipes when another app or system UI is in the foreground.
    """
    import re
    import subprocess
    import time

    subprocess.run([adb_bin, "-s", serial, "logcat", "-c"], capture_output=True, timeout=5)
    launch_res = subprocess.run(
        [adb_bin, "-s", serial, "shell", "monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"],
        capture_output=True,
        text=True,
        timeout=10,
    )
    time.sleep(1.5)
    pid_l = subprocess.run([adb_bin, "-s", serial, "shell", "pidof", pkg], capture_output=True, text=True, timeout=5)
    launch_ok = launch_res.returncode == 0 and bool(pid_l.stdout.strip())

    ui_ok = False
    if launch_ok:
        visited: set[tuple[int, int]] = set()
        for step_idx in range(max_actions):
            if not _ensure_package_foreground(adb_bin, serial, pkg):
                break
            targets = [pt for pt in _get_in_app_targets(adb_bin, serial, pkg, w, h) if pt not in visited]
            if targets:
                cx, cy = targets[0]
                visited.add((cx, cy))
                subprocess.run([adb_bin, "-s", serial, "shell", "input", "tap", str(cx), str(cy)], capture_output=True, timeout=5)
            else:
                # Safe middle-screen scroll strictly inside app viewport
                sx, sy1, sy2 = w // 2, int(h * 0.65), int(h * 0.35)
                subprocess.run(
                    [adb_bin, "-s", serial, "shell", "input", "swipe", str(sx), str(sy1), str(sx), str(sy2), "300"],
                    capture_output=True,
                    timeout=5,
                )
            time.sleep(0.5)
            fg_now = _get_foreground_package(adb_bin, serial)
            if fg_now and fg_now != pkg:
                # An in-app action opened an external app/link; return immediately to pkg
                _ensure_package_foreground(adb_bin, serial, pkg)

        pid_u = subprocess.run([adb_bin, "-s", serial, "shell", "pidof", pkg], capture_output=True, text=True, timeout=5)
        ui_ok = bool(pid_u.stdout.strip())

    lc = subprocess.run([adb_bin, "-s", serial, "logcat", "-d", "-t", "250"], capture_output=True, text=True, timeout=8)
    pkg_lines = "\n".join(line for line in lc.stdout.splitlines() if pkg in line)
    crashes = len(re.findall(r"(FATAL EXCEPTION|AndroidRuntime:.*Exception|Process .* has died)", pkg_lines, re.IGNORECASE))
    anrs = len(re.findall(r"(ANR in |Application Not Responding)", pkg_lines, re.IGNORECASE))
    stability_ok = crashes == 0 and anrs == 0
    return launch_ok, ui_ok, stability_ok, crashes, anrs, f"launch={launch_ok}, ui={ui_ok}, crashes={crashes}, anrs={anrs}"


def _open_play_store_on_device(adb_bin: str, serial: str, pkg: str, source_url: Optional[str] = None) -> None:
    import subprocess
    target_url = (
        source_url
        if source_url and source_url.startswith(("http://", "https://", "market://"))
        else f"market://details?id={pkg}"
    )
    subprocess.run([adb_bin, "-s", serial, "shell", "input", "keyevent", "224"], capture_output=True, timeout=4)
    subprocess.run(
        [adb_bin, "-s", serial, "shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", target_url],
        capture_output=True,
        text=True,
        timeout=8,
    )


def _tap_play_store_install_button(adb_bin: str, serial: str) -> bool:
    """Locate visible Play Store 'Install' button via uiautomator dump and tap it."""
    import re
    import subprocess
    import xml.etree.ElementTree as ET

    proc = subprocess.run(
        [adb_bin, "-s", serial, "exec-out", "uiautomator", "dump", "/dev/tty"],
        capture_output=True,
        text=True,
        timeout=8,
    )
    xml_start = proc.stdout.find("<?xml")
    if xml_start == -1:
        xml_start = proc.stdout.find("<hierarchy")
    if xml_start == -1:
        return False
    xml_text = proc.stdout[xml_start:]
    xml_end = xml_text.rfind("</hierarchy>")
    if xml_end != -1:
        xml_text = xml_text[: xml_end + len("</hierarchy>")]
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return False

    for node in root.iter("node"):
        txt = (node.attrib.get("text") or "").strip().lower()
        desc = (node.attrib.get("content-desc") or "").strip().lower()
        if txt == "install" or desc == "install":
            bounds = node.attrib.get("bounds", "")
            m = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", bounds)
            if m:
                x1, y1, x2, y2 = map(int, m.groups())
                cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
                subprocess.run([adb_bin, "-s", serial, "shell", "input", "tap", str(cx), str(cy)], capture_output=True, timeout=5)
                return True
    return False


@router.post("/control/prepare-package")
async def prepare_package_on_devices(
    payload: dict,
    current_user: User = Depends(require_roles("operator", "admin")),
    db: Session = Depends(get_db),
):
    """
    Check if package is installed on target online ADB devices; if not installed,
    open Google Play Store immediately (non-blocking) so the live screen shows it.
    """
    import asyncio
    import shutil
    import subprocess

    raw = str(payload.get("package_name", "")).strip()
    pkg = _extract_pkg_name(raw)
    if not pkg or "." not in pkg:
        raise HTTPException(status_code=400, detail="Valid package name or Play Store URL is required.")

    control_mode = str(payload.get("control_mode", "all"))
    target_device_ids = payload.get("target_device_ids") or []

    q = db.query(ManagedDevice).filter(
        ManagedDevice.deleted_at.is_(None),
        ManagedDevice.is_authorized.is_(True),
        ManagedDevice.connection_status == "online",
    )
    if "admin" not in current_user.role_names:
        q = q.filter(ManagedDevice.owner_id == current_user.id)
    if control_mode in {"selected", "single"} and target_device_ids:
        q = q.filter(ManagedDevice.id.in_(target_device_ids))
    devices = q.all()

    adb_bin = shutil.which("adb") or "/Users/mdraselmia/Library/Android/sdk/platform-tools/adb"
    adb_hash = hash_device_token("adb-local")
    adb_devs = [d for d in devices if d.device_token_hash == adb_hash]

    def _check_and_open():
        results = []
        for d in adb_devs:
            try:
                chk = subprocess.run([adb_bin, "-s", d.device_uid, "shell", "pm", "path", pkg], capture_output=True, text=True, timeout=5)
                installed = "package:" in chk.stdout
                opened = False
                if not installed:
                    _open_play_store_on_device(adb_bin, d.device_uid, pkg, raw if raw.startswith(("http://", "https://", "market://")) else None)
                    opened = True
                results.append({"device_id": d.id, "device_name": d.device_name, "installed": installed, "play_store_opened": opened})
            except Exception:
                results.append({"device_id": d.id, "device_name": d.device_name, "installed": False, "play_store_opened": False})
        return results

    res_list = await asyncio.to_thread(_check_and_open)
    return {
        "package_name": pkg,
        "any_not_installed": any(not r["installed"] for r in res_list),
        "devices": res_list,
    }


@router.post("/control/tap-install")
async def tap_install_on_devices(
    payload: dict,
    current_user: User = Depends(require_roles("operator", "admin")),
    db: Session = Depends(get_db),
):
    """Tap the visible 'Install' button on Play Store screen across target online ADB devices."""
    import asyncio
    import shutil

    control_mode = str(payload.get("control_mode", "all"))
    target_device_ids = payload.get("target_device_ids") or []
    q = db.query(ManagedDevice).filter(
        ManagedDevice.deleted_at.is_(None),
        ManagedDevice.is_authorized.is_(True),
        ManagedDevice.connection_status == "online",
    )
    if "admin" not in current_user.role_names:
        q = q.filter(ManagedDevice.owner_id == current_user.id)
    if control_mode in {"selected", "single"} and target_device_ids:
        q = q.filter(ManagedDevice.id.in_(target_device_ids))
    devices = q.all()
    adb_bin = shutil.which("adb") or "/Users/mdraselmia/Library/Android/sdk/platform-tools/adb"
    adb_hash = hash_device_token("adb-local")
    adb_devs = [d for d in devices if d.device_token_hash == adb_hash]

    def _tap_all():
        tapped = 0
        for d in adb_devs:
            try:
                if _tap_play_store_install_button(adb_bin, d.device_uid):
                    tapped += 1
            except Exception:
                pass
        return tapped

    tapped_count = await asyncio.to_thread(_tap_all)
    return {"tapped_count": tapped_count, "total_devices": len(adb_devs)}


@router.post("/control/batch-cancel")
def cancel_batch_check(current_user: User = Depends(require_roles("operator", "admin"))):
    global _batch_cancel_requested
    _batch_cancel_requested = True
    return {"message": "Batch cancellation requested."}


@router.post("/control/batch-check")
async def run_batch_check(
    payload: BatchCheckRequest,
    current_user: User = Depends(require_roles("operator", "admin")),
    db: Session = Depends(get_db),
):
    """
    Sequentially test multiple packages. Each package runs at least 15 times across
    target devices before moving to the next package, then optionally uninstalls.
    """
    global _batch_cancel_requested
    _batch_cancel_requested = False
    _purge_expired_packages(db)

    import asyncio
    import re
    import shutil
    import subprocess
    import time

    packages = [_extract_pkg_name(p) for p in payload.package_names if p and p.strip()]
    if not packages:
        raise HTTPException(status_code=400, detail="No valid package names provided.")

    saved_url_map = {
        sp.package_name: sp.source_url
        for sp in db.query(SavedPackage).filter(SavedPackage.owner_id == current_user.id).all()
        if sp.source_url
    }

    q = db.query(ManagedDevice).filter(
        ManagedDevice.deleted_at.is_(None),
        ManagedDevice.is_authorized.is_(True),
        ManagedDevice.connection_status == "online",
    )
    if "admin" not in current_user.role_names:
        q = q.filter(ManagedDevice.owner_id == current_user.id)
    if payload.control_mode in {"selected", "single"} and payload.target_device_ids:
        q = q.filter(ManagedDevice.id.in_(payload.target_device_ids))
    devices = q.all()
    if not devices:
        raise HTTPException(status_code=404, detail="No online target devices found.")

    adb_bin = shutil.which("adb") or "/Users/mdraselmia/Library/Android/sdk/platform-tools/adb"
    adb_hash = hash_device_token("adb-local")
    adb_devs = [d for d in devices if d.device_token_hash == adb_hash]

    total_packages = len(packages)
    total_runs = total_packages * payload.runs_per_package
    completed_runs = 0
    package_summaries = []

    for pkg_idx, pkg in enumerate(packages, start=1):
        if _batch_cancel_requested:
            break
        pkg_passed = 0
        pkg_failed = 0

        # If not installed (e.g. uninstalled by a previous batch run), open Play Store and wait for install
        def _check_missing():
            missing = []
            for d in adb_devs:
                chk = subprocess.run([adb_bin, "-s", d.device_uid, "shell", "pm", "path", pkg], capture_output=True, text=True, timeout=5)
                if "package:" not in chk.stdout:
                    missing.append(d)
            return missing

        missing_devs = await asyncio.to_thread(_check_missing)
        if missing_devs:
            src_url = saved_url_map.get(pkg)
            for d in missing_devs:
                await asyncio.to_thread(_open_play_store_on_device, adb_bin, d.device_uid, pkg, src_url)
            await sio.emit(
                "autocheck_progress",
                {
                    "percent": min(95, int(((pkg_idx - 1) / max(1, total_packages)) * 100) + 1),
                    "stage": f"{pkg} not installed — opened Google Play Store. Click Install on screen (waiting up to 90s)...",
                    "package_name": pkg,
                },
            )
            for _ in range(45):
                if _batch_cancel_requested:
                    break
                await asyncio.sleep(2)
                still_missing = await asyncio.to_thread(_check_missing)
                if not still_missing:
                    break

        for run_num in range(1, payload.runs_per_package + 1):
            if _batch_cancel_requested:
                break
            completed_runs += 1
            pct = min(99, int((completed_runs / max(1, total_runs)) * 100))
            await sio.emit(
                "autocheck_progress",
                {
                    "percent": pct,
                    "stage": f"Package {pkg_idx}/{total_packages} ({pkg}) — Run {run_num}/{payload.runs_per_package}",
                    "package_name": pkg,
                },
            )

            def _run_one(d: ManagedDevice):
                try:
                    inst = subprocess.run([adb_bin, "-s", d.device_uid, "shell", "pm", "path", pkg], capture_output=True, text=True, timeout=5)
                    if "package:" not in inst.stdout:
                        return ("not_installed", False, False, False, 0, 0, "Not installed on device")
                    w = d.screen_width or 720
                    h = d.screen_height or 1600
                    launch_ok, ui_ok, stab_ok, crashes, anrs, _ = _run_strict_package_check(
                        adb_bin, d.device_uid, pkg, w, h, max_actions=4
                    )
                    status_val = "passed" if (launch_ok and ui_ok and stab_ok) else "failed"
                    return (status_val, True, launch_ok, ui_ok, crashes, anrs, f"Run {run_num}/{payload.runs_per_package}")
                except Exception as exc:
                    return ("failed", False, False, False, 0, 0, str(exc)[:180])

            for d in adb_devs:
                st, installed, l_ok, u_ok, cr, anr, det = await asyncio.to_thread(_run_one, d)
                if st == "passed":
                    pkg_passed += 1
                else:
                    pkg_failed += 1
                db.add(
                    TestReport(
                        operator_id=current_user.id,
                        device_id=d.id,
                        device_name=d.device_name,
                        model=d.model,
                        package_name=pkg,
                        test_type="auto_check",
                        installed=installed,
                        launch_ok=l_ok,
                        ui_ok=u_ok,
                        stability_ok=(cr == 0 and anr == 0),
                        crash_count=cr,
                        anr_count=anr,
                        status=st,
                        detail=det,
                    )
                )
            db.commit()

        # Uninstall after all 15+ runs for this package complete
        if payload.uninstall_after_test and not _batch_cancel_requested:
            await sio.emit(
                "autocheck_progress",
                {"percent": pct, "stage": f"Uninstalling {pkg} after {payload.runs_per_package} runs...", "package_name": pkg},
            )
            for d in adb_devs:
                try:
                    await asyncio.to_thread(
                        subprocess.run,
                        [adb_bin, "-s", d.device_uid, "uninstall", pkg],
                        capture_output=True,
                        timeout=15,
                    )
                except Exception:
                    pass

        package_summaries.append(
            {
                "package_name": pkg,
                "runs_target": payload.runs_per_package,
                "passed_checks": pkg_passed,
                "failed_checks": pkg_failed,
                "uninstalled": payload.uninstall_after_test and not _batch_cancel_requested,
            }
        )

    await sio.emit("autocheck_progress", {"percent": 100, "stage": "Batch testing complete!"})
    return {
        "cancelled": _batch_cancel_requested,
        "packages_tested": len(package_summaries),
        "runs_per_package": payload.runs_per_package,
        "summaries": package_summaries,
    }
