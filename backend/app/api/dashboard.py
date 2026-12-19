"""Dashboard overview and analytics endpoints backed by real database queries."""

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.application import TestingProject
from app.models.campaign import TesterParticipation, TestingCampaign
from app.models.testing import TestDevice, TestExecution, TestJob
from app.models.user import TesterProfile, User
from app.schemas.platform import DashboardAnalytics, DashboardOverview

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/overview", response_model=DashboardOverview)
def get_dashboard_overview(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    roles = set(current_user.role_names)
    is_admin = bool(roles.intersection({"admin", "super_admin"}))

    proj_q = db.query(TestingProject).filter(TestingProject.deleted_at.is_(None))
    camp_q = db.query(TestingCampaign).filter(TestingCampaign.deleted_at.is_(None))
    job_q = db.query(TestJob)

    if not is_admin:
        proj_q = proj_q.filter(TestingProject.owner_id == current_user.id)
        camp_q = camp_q.filter(TestingCampaign.owner_id == current_user.id)
        job_q = job_q.filter(TestJob.triggered_by == current_user.id)

    total_projects = proj_q.count()
    active_projects = proj_q.filter(TestingProject.status == "active").count()
    completed_campaigns = camp_q.filter(TestingCampaign.status == "completed").count()

    job_ids = [j.id for j in job_q.with_entities(TestJob.id).all()]
    if job_ids:
        exec_q = db.query(TestExecution).filter(TestExecution.job_id.in_(job_ids))
        total_execs = exec_q.count()
        passed_execs = exec_q.filter(TestExecution.status == "passed").count()
        failed_execs = exec_q.filter(TestExecution.status == "failed").count()
    else:
        total_execs = passed_execs = failed_execs = 0

    real_testers = db.query(TesterProfile).count()
    verified_participation = (
        db.query(TesterParticipation)
        .filter(TesterParticipation.opted_in_verified.is_(True))
        .count()
    )

    return DashboardOverview(
        total_projects=total_projects,
        active_testing_projects=active_projects,
        completed_campaigns=completed_campaigns,
        automated_tests_executed=total_execs,
        tests_passed=passed_execs,
        tests_failed=failed_execs,
        real_registered_testers=real_testers,
        verified_tester_participation=verified_participation,
    )


@router.get("/analytics", response_model=DashboardAnalytics)
def get_dashboard_analytics(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    roles = set(current_user.role_names)
    is_admin = bool(roles.intersection({"admin", "super_admin"}))

    job_q = db.query(TestJob)
    camp_q = db.query(TestingCampaign).filter(TestingCampaign.deleted_at.is_(None))
    if not is_admin:
        job_q = job_q.filter(TestJob.triggered_by == current_user.id)
        camp_q = camp_q.filter(TestingCampaign.owner_id == current_user.id)

    jobs = job_q.order_by(TestJob.created_at.asc()).all()
    job_ids = [j.id for j in jobs]

    # Testing activity grouped by date
    activity_map: dict[str, dict] = {}
    for j in jobs:
        day = j.created_at.strftime("%Y-%m-%d")
        bucket = activity_map.setdefault(day, {"date": day, "total": 0, "passed": 0, "failed": 0})
        bucket["total"] += 1
        if j.status == "passed":
            bucket["passed"] += 1
        elif j.status == "failed":
            bucket["failed"] += 1

    # Success rate & failed distribution by suite
    suite_stats: dict[str, dict] = {}
    if job_ids:
        execs = db.query(TestExecution).filter(TestExecution.job_id.in_(job_ids)).all()
        for e in execs:
            s = suite_stats.setdefault(e.suite_name, {"suite": e.suite_name, "passed": 0, "failed": 0})
            if e.status == "passed":
                s["passed"] += 1
            elif e.status == "failed":
                s["failed"] += 1

    test_success_rate = [
        {
            "suite": v["suite"],
            "pass_rate": round((v["passed"] / max(1, v["passed"] + v["failed"])) * 100, 1),
        }
        for v in suite_stats.values()
    ]
    failed_distribution = [
        {"suite": v["suite"], "failed": v["failed"]}
        for v in suite_stats.values()
        if v["failed"] > 0
    ]

    # Device compatibility distribution
    device_rows = (
        db.query(TestDevice.android_version, func.count(TestDevice.id))
        .group_by(TestDevice.android_version)
        .all()
    )
    device_compatibility = [
        {"android_version": f"Android {ver}", "devices": cnt} for ver, cnt in device_rows
    ]

    # Campaign progress
    campaign_progress = []
    for c in camp_q.limit(10).all():
        verified = (
            db.query(TesterParticipation)
            .filter(
                TesterParticipation.campaign_id == c.id,
                TesterParticipation.opted_in_verified.is_(True),
            )
            .count()
        )
        campaign_progress.append(
            {
                "campaign": c.title,
                "required": c.required_tester_count,
                "verified_opt_ins": verified,
            }
        )

    return DashboardAnalytics(
        testing_activity=list(activity_map.values()),
        test_success_rate=test_success_rate,
        failed_test_distribution=failed_distribution,
        device_compatibility=device_compatibility,
        campaign_progress=campaign_progress,
    )
