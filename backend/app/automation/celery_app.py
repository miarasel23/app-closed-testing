"""Celery application configuration for background Android testing jobs."""

from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "apptesthub",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.automation.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_always_eager=settings.CELERY_TASK_ALWAYS_EAGER,
    task_time_limit=settings.TEST_JOB_TIMEOUT_SECONDS,
    worker_prefetch_multiplier=1,
)
