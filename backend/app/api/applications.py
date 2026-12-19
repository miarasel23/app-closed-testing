"""Applications, APK/AAB builds, and Testing Projects endpoints."""

from datetime import datetime, timezone
from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import get_current_user, record_audit_log, require_roles
from app.models.application import Application, ApplicationBuild, TestingProject
from app.models.user import User
from app.schemas.application import (
    ApplicationBuildResponse,
    ApplicationCreate,
    ApplicationResponse,
    ApplicationUpdate,
    TestingProjectResponse,
)
from app.services.apk_validator import validate_and_parse_android_build
from app.services.notification_service import create_notification
from app.services.play_store_service import fetch_public_play_store_metadata
from app.services.storage_service import storage_service

router = APIRouter(tags=["Applications & Projects"])


def _can_access_app(user: User, app: Application) -> bool:
    roles = set(user.role_names)
    return "super_admin" in roles or "admin" in roles or app.owner_id == user.id


@router.post("/applications", response_model=ApplicationResponse, status_code=status.HTTP_201_CREATED)
async def create_application(
    payload: ApplicationCreate,
    current_user: User = Depends(require_roles("developer", "admin")),
    db: Session = Depends(get_db),
):
    dup = (
        db.query(Application)
        .filter(
            Application.owner_id == current_user.id,
            Application.package_name == payload.package_name,
            Application.deleted_at.is_(None),
        )
        .first()
    )
    if dup:
        raise HTTPException(
            status_code=400,
            detail=f"You already registered an application with package '{payload.package_name}'.",
        )

    play_meta = await fetch_public_play_store_metadata(payload.play_store_url, payload.package_name)

    app = Application(
        owner_id=current_user.id,
        app_name=payload.app_name,
        package_name=payload.package_name,
        play_store_url=payload.play_store_url,
        closed_testing_url=payload.closed_testing_url,
        version_name=payload.version_name,
        version_code=payload.version_code,
        testing_track=payload.testing_track,
        description=payload.description,
        developer_notes=payload.developer_notes,
        test_instructions=payload.test_instructions,
        test_credentials_json=payload.test_credentials_json,
        play_store_url_valid=bool(play_meta.get("url_valid")),
        play_store_metadata_json=play_meta,
    )
    db.add(app)
    db.flush()

    project = TestingProject(
        project_code=f"PRJ-{uuid.uuid4().hex[:8].upper()}",
        application_id=app.id,
        owner_id=current_user.id,
        name=f"{app.app_name} Testing Project",
        status="active",
    )
    db.add(project)
    db.commit()

    create_notification(
        db,
        user_id=current_user.id,
        event_type="project_created",
        title=f"Project created for {app.app_name}",
        message=f"Testing project {project.project_code} ({app.package_name}) is ready.",
        link_url=f"/applications/{app.id}",
    )
    record_audit_log(
        db,
        user_id=current_user.id,
        action="application.create",
        resource_type="application",
        resource_id=str(app.id),
        details={"package_name": app.package_name, "project_code": project.project_code},
    )

    return (
        db.query(Application)
        .options(joinedload(Application.builds), joinedload(Application.projects))
        .filter(Application.id == app.id)
        .first()
    )


@router.get("/applications", response_model=List[ApplicationResponse])
def list_applications(
    search: Optional[str] = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=25, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = (
        db.query(Application)
        .options(joinedload(Application.builds), joinedload(Application.projects))
        .filter(Application.deleted_at.is_(None))
    )
    roles = set(current_user.role_names)
    if not roles.intersection({"admin", "super_admin"}):
        q = q.filter(Application.owner_id == current_user.id)
    if search:
        like = f"%{search}%"
        q = q.filter((Application.app_name.ilike(like)) | (Application.package_name.ilike(like)))
    return q.order_by(Application.created_at.desc()).offset(skip).limit(limit).all()


@router.get("/applications/{app_id}", response_model=ApplicationResponse)
def get_application(
    app_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    app = (
        db.query(Application)
        .options(joinedload(Application.builds), joinedload(Application.projects))
        .filter(Application.id == app_id, Application.deleted_at.is_(None))
        .first()
    )
    if not app:
        raise HTTPException(status_code=404, detail="Application not found.")
    if not _can_access_app(current_user, app):
        raise HTTPException(status_code=403, detail="Not authorized to access this application.")
    return app


@router.put("/applications/{app_id}", response_model=ApplicationResponse)
async def update_application(
    app_id: int,
    payload: ApplicationUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    app = db.query(Application).filter(Application.id == app_id, Application.deleted_at.is_(None)).first()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found.")
    if not _can_access_app(current_user, app):
        raise HTTPException(status_code=403, detail="Not authorized.")

    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(app, k, v)
    if "play_store_url" in data:
        play_meta = await fetch_public_play_store_metadata(app.play_store_url, app.package_name)
        app.play_store_url_valid = bool(play_meta.get("url_valid"))
        app.play_store_metadata_json = play_meta

    db.commit()
    return (
        db.query(Application)
        .options(joinedload(Application.builds), joinedload(Application.projects))
        .filter(Application.id == app.id)
        .first()
    )


@router.delete("/applications/{app_id}")
def delete_application(
    app_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    app = db.query(Application).filter(Application.id == app_id, Application.deleted_at.is_(None)).first()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found.")
    if not _can_access_app(current_user, app):
        raise HTTPException(status_code=403, detail="Not authorized.")

    app.deleted_at = datetime.now(timezone.utc)
    db.commit()
    return {"message": "Application archived."}


@router.post("/applications/{app_id}/builds", response_model=ApplicationBuildResponse, status_code=201)
async def upload_application_build(
    app_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    app = db.query(Application).filter(Application.id == app_id, Application.deleted_at.is_(None)).first()
    if not app:
        raise HTTPException(status_code=404, detail="Application not found.")
    if not _can_access_app(current_user, app):
        raise HTTPException(status_code=403, detail="Not authorized.")

    filename = file.filename or "build.apk"
    if not (filename.lower().endswith(".apk") or filename.lower().endswith(".aab")):
        raise HTTPException(status_code=400, detail="Only .apk or .aab files are accepted.")

    raw = await file.read()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(raw) > max_bytes:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.MAX_UPLOAD_SIZE_MB} MB limit.")
    if len(raw) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    storage_key = storage_service.save_bytes(f"builds/app_{app.id}", filename, raw)
    local_path = storage_service.get_local_path(storage_key)

    parsed = validate_and_parse_android_build(local_path, app.package_name, filename)
    build = ApplicationBuild(
        application_id=app.id,
        file_name=filename,
        file_type=parsed.file_type,
        storage_key=storage_key,
        file_size_bytes=parsed.file_size_bytes,
        sha256_hash=parsed.sha256_hash,
        extracted_package_name=parsed.extracted_package_name,
        extracted_version_name=parsed.extracted_version_name,
        extracted_version_code=parsed.extracted_version_code,
        min_sdk_version=parsed.min_sdk_version,
        target_sdk_version=parsed.target_sdk_version,
        package_verified=parsed.package_matches_declared,
        permissions_json=parsed.permissions,
        validation_error=parsed.error,
    )
    db.add(build)
    if parsed.extracted_version_name and not app.version_name:
        app.version_name = parsed.extracted_version_name
    if parsed.extracted_version_code and not app.version_code:
        app.version_code = parsed.extracted_version_code
    db.commit()
    db.refresh(build)
    return build


@router.get("/projects", response_model=List[TestingProjectResponse])
def list_projects(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(TestingProject).filter(TestingProject.deleted_at.is_(None))
    roles = set(current_user.role_names)
    if not roles.intersection({"admin", "super_admin"}):
        q = q.filter(TestingProject.owner_id == current_user.id)
    return q.order_by(TestingProject.created_at.desc()).all()
