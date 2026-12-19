"""Test Reports (Dashboard, JSON, and PDF download) endpoints."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.application import Application
from app.models.testing import TestJob, TestResult
from app.models.user import User
from app.services.report_service import build_report_payload, generate_pdf_report

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("")
def list_reports(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(TestJob).join(Application, Application.id == TestJob.application_id)
    roles = set(current_user.role_names)
    if not roles.intersection({"admin", "super_admin"}):
        q = q.filter(TestJob.triggered_by == current_user.id)

    jobs = q.order_by(TestJob.created_at.desc()).limit(50).all()
    items = []
    for j in jobs:
        app = db.query(Application).filter(Application.id == j.application_id).first()
        res = db.query(TestResult).filter(TestResult.job_id == j.id).first()
        items.append(
            {
                "report_id": j.id,
                "job_uid": j.job_uid,
                "app_name": app.app_name if app else "Unknown",
                "package_name": app.package_name if app else "Unknown",
                "status": j.status,
                "total_cases": res.total_cases if res else 0,
                "passed_cases": res.passed_cases if res else 0,
                "failed_cases": res.failed_cases if res else 0,
                "created_at": j.created_at,
                "ended_at": j.ended_at,
            }
        )
    return items


@router.get("/{job_id}")
def get_report(
    job_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = db.query(TestJob).filter(TestJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Test report not found.")
    roles = set(current_user.role_names)
    if not roles.intersection({"admin", "super_admin"}) and job.triggered_by != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized.")
    return build_report_payload(db, job)


@router.get("/{job_id}/json")
def download_json_report(
    job_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = db.query(TestJob).filter(TestJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Test report not found.")
    roles = set(current_user.role_names)
    if not roles.intersection({"admin", "super_admin"}) and job.triggered_by != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized.")

    import json
    payload = build_report_payload(db, job)
    return Response(
        content=json.dumps(payload, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="apptesthub_report_{job.id}.json"'},
    )


@router.get("/{job_id}/pdf")
def download_pdf_report(
    job_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = db.query(TestJob).filter(TestJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Test report not found.")
    roles = set(current_user.role_names)
    if not roles.intersection({"admin", "super_admin"}) and job.triggered_by != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized.")

    payload = build_report_payload(db, job)
    pdf_bytes = generate_pdf_report(payload)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="apptesthub_report_{job.id}.pdf"'},
    )
