"""Celery background tasks for Android test execution."""

from app.automation.celery_app import celery_app
from app.automation.test_runner import run_test_job_pipeline
from app.core.database import SessionLocal


@celery_app.task(name="apptesthub.run_android_test_job", bind=True)
def run_android_test_job(self, job_id: int) -> dict:
    """Execute a TestJob in an isolated Celery worker process."""
    db = SessionLocal()
    try:
        run_test_job_pipeline(db, job_id)
        return {"job_id": job_id, "status": "finished"}
    finally:
        db.close()
