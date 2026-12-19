"""Automated Android Testing Jobs & Device Infrastructure endpoints."""

from datetime import datetime, timezone
import threading
from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session, joinedload

from app.automation.adb_client import AdbClient
from app.automation.tasks import run_android_test_job
from app.automation.test_runner import run_test_job_pipeline
from app.core.config import settings
from app.core.database import SessionLocal, get_db
from app.core.deps import get_current_user, record_audit_log, require_roles
from app.models.application import Application, TestingProject
from app.models.testing import TestDevice, TestJob
from app.models.user import User
from app.schemas.testing import (
    TestDeviceCreate,
    TestDeviceResponse,
    TestJobResponse,
    TestJobStartRequest,
)
from app.services.notification_service import create_notification

router = APIRouter(tags=["Testing & Devices"])


def _dispatch_job_async(job_id: int) -> None:
    """Dispatch job to Celery worker; fall back to daemon thread if Redis broker is unavailable."""
    try:
        if settings.CELERY_TASK_ALWAYS_EAGER:
            raise RuntimeError("Using local thread execution")
        res = run_android_test_job.delay(job_id)
        db = SessionLocal()
        try:
            j = db.query(TestJob).filter(TestJob.id == job_id).first()
            if j:
                j.celery_task_id = str(res.id)
                db.commit()
        finally:
            db.close()
    except Exception:
        def _bg():
            db = SessionLocal()
            try:
                run_test_job_pipeline(db, job_id)
            finally:
                db.close()

        threading.Thread(target=_bg, daemon=True).start()


@router.post("/testing/start", response_model=TestJobResponse, status_code=status.HTTP_201_CREATED)
def start_testing_job(
    payload: TestJobStartRequest,
    current_user: User = Depends(require_roles("developer", "admin")),
    db: Session = Depends(get_db),
):
    app = (
        db.query(Application)
        .filter(Application.id == payload.application_id, Application.deleted_at.is_(None))
        .first()
    )
    if not app:
        raise HTTPException(status_code=404, detail="Application not found.")

    roles = set(current_user.role_names)
    if not roles.intersection({"admin", "super_admin"}) and app.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to test this application.")

    project = db.query(TestingProject).filter(TestingProject.id == payload.project_id).first()
    if not project or project.application_id != app.id:
        raise HTTPException(status_code=400, detail="Invalid project_id for this application.")

    job = TestJob(
        job_uid=str(uuid.uuid4()),
        project_id=project.id,
        application_id=app.id,
        build_id=payload.build_id,
        device_id=payload.device_id,
        triggered_by=current_user.id,
        status="queued",
        current_test_case="Queued for Android worker",
        progress_percent=0,
        test_suites_json=payload.test_suites,
        scenario_ids_json=payload.scenario_ids,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    create_notification(
        db,
        user_id=current_user.id,
        event_type="testing_started",
        title=f"Testing started for {app.app_name}",
        message=f"Job {job.job_uid} has been queued.",
        link_url=f"/monitoring?job={job.id}",
    )
    record_audit_log(
        db,
        user_id=current_user.id,
        action="testing.start",
        resource_type="test_job",
        resource_id=str(job.id),
    )

    _dispatch_job_async(job.id)
    return (
        db.query(TestJob)
        .options(joinedload(TestJob.executions), joinedload(TestJob.results), joinedload(TestJob.screenshots))
        .filter(TestJob.id == job.id)
        .first()
    )


@router.get("/testing/jobs", response_model=List[TestJobResponse])
def list_testing_jobs(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    application_id: Optional[int] = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=25, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(TestJob).options(
        joinedload(TestJob.executions),
        joinedload(TestJob.results),
        joinedload(TestJob.screenshots),
    )
    roles = set(current_user.role_names)
    if not roles.intersection({"admin", "super_admin"}):
        q = q.filter(TestJob.triggered_by == current_user.id)
    if status_filter:
        q = q.filter(TestJob.status == status_filter)
    if application_id:
        q = q.filter(TestJob.application_id == application_id)
    return q.order_by(TestJob.created_at.desc()).offset(skip).limit(limit).all()


@router.get("/testing/jobs/{job_id}", response_model=TestJobResponse)
def get_testing_job(
    job_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = (
        db.query(TestJob)
        .options(
            joinedload(TestJob.executions),
            joinedload(TestJob.results),
            joinedload(TestJob.screenshots),
        )
        .filter(TestJob.id == job_id)
        .first()
    )
    if not job:
        raise HTTPException(status_code=404, detail="Test job not found.")
    roles = set(current_user.role_names)
    if not roles.intersection({"admin", "super_admin"}) and job.triggered_by != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized.")
    return job


@router.post("/testing/jobs/{job_id}/cancel", response_model=TestJobResponse)
def cancel_testing_job(
    job_id: int,
    current_user: User = Depends(require_roles("admin", "developer")),
    db: Session = Depends(get_db),
):
    job = db.query(TestJob).filter(TestJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Test job not found.")

    roles = set(current_user.role_names)
    if not roles.intersection({"admin", "super_admin"}) and job.triggered_by != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to cancel this job.")

    if job.status in {"passed", "failed", "cancelled", "timed_out"}:
        raise HTTPException(status_code=400, detail=f"Job is already in terminal state '{job.status}'.")

    job.status = "cancelled"
    job.ended_at = datetime.now(timezone.utc)
    job.current_test_case = "Cancelled by user"
    db.commit()
    return (
        db.query(TestJob)
        .options(joinedload(TestJob.executions), joinedload(TestJob.results), joinedload(TestJob.screenshots))
        .filter(TestJob.id == job.id)
        .first()
    )


@router.get("/devices", response_model=List[TestDeviceResponse])
def list_devices(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return db.query(TestDevice).order_by(TestDevice.created_at.desc()).all()


@router.post("/devices", response_model=TestDeviceResponse, status_code=201)
def register_device(
    payload: TestDeviceCreate,
    current_user: User = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
):
    existing = db.query(TestDevice).filter(TestDevice.serial_number == payload.serial_number).first()
    if existing:
        raise HTTPException(status_code=400, detail="Device serial number already registered.")
    dev = TestDevice(**payload.model_dump(), status="available", last_heartbeat_at=datetime.now(timezone.utc))
    db.add(dev)
    db.commit()
    db.refresh(dev)
    return dev


@router.post("/devices/sync-adb", response_model=List[TestDeviceResponse])
def sync_adb_devices(
    current_user: User = Depends(require_roles("admin", "super_admin", "developer")),
    db: Session = Depends(get_db),
):
    """Discover real connected Android devices/emulators via ADB and sync to database."""
    adb = AdbClient()
    live = adb.list_connected_devices()
    live_serials = {d.serial for d in live}

    for dev in db.query(TestDevice).all():
        if dev.serial_number not in live_serials and dev.status != "maintenance":
            dev.status = "offline"

    for d in live:
        existing = db.query(TestDevice).filter(TestDevice.serial_number == d.serial).first()
        if existing:
            existing.status = "available"
            existing.model = d.model
            existing.android_version = d.android_version
            existing.api_level = d.api_level
            existing.screen_resolution = d.screen_resolution
            existing.screen_density = d.screen_density
            existing.cpu_abi = d.cpu_abi
            existing.last_heartbeat_at = datetime.now(timezone.utc)
        else:
            db.add(
                TestDevice(
                    serial_number=d.serial,
                    device_name=d.model,
                    device_type="emulator" if d.serial.startswith("emulator-") else "physical",
                    model=d.model,
                    android_version=d.android_version,
                    api_level=d.api_level,
                    screen_resolution=d.screen_resolution,
                    screen_density=d.screen_density,
                    cpu_abi=d.cpu_abi,
                    status="available",
                    last_heartbeat_at=datetime.now(timezone.utc),
                )
            )
    db.commit()
    return db.query(TestDevice).order_by(TestDevice.created_at.desc()).all()


class WirelessPairRequest(BaseModel):
    ip_port: str
    pairing_code: str


class WirelessConnectRequest(BaseModel):
    ip_port: str


@router.post("/devices/adb-pair")
def pair_wireless_adb(
    payload: WirelessPairRequest,
    current_user: User = Depends(require_roles("admin", "super_admin", "developer")),
):
    adb = AdbClient()
    ok, output = adb.pair_wireless(payload.ip_port, payload.pairing_code)
    if not ok:
        raise HTTPException(status_code=400, detail=output or "Wireless ADB pairing failed.")
    return {"message": output}


@router.post("/devices/adb-connect", response_model=List[TestDeviceResponse])
def connect_wireless_adb(
    payload: WirelessConnectRequest,
    current_user: User = Depends(require_roles("admin", "super_admin", "developer")),
    db: Session = Depends(get_db),
):
    adb = AdbClient()
    ok, output = adb.connect_wireless(payload.ip_port)
    if not ok:
        raise HTTPException(status_code=400, detail=output or "Wireless ADB connection failed.")
    return sync_adb_devices(current_user=current_user, db=db)
