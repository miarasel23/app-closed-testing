"""Human Tester Management, Closed Testing Campaigns, Feedback, and Bug Reports."""

from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.models.application import Application, TestingProject
from app.models.campaign import (
    CampaignInvitation,
    TesterFeedback,
    TesterParticipation,
    TestingCampaign,
)
from app.models.testing import BugReport
from app.models.user import TesterProfile, User, UserRole
from app.schemas.campaign import (
    CampaignCreate,
    CampaignInviteRequest,
    CampaignProgressSummary,
    CampaignResponse,
    ParticipationVerifyRequest,
    TesterFeedbackCreate,
    TesterFeedbackResponse,
)
from app.schemas.testing import BugReportCreate, BugReportResponse
from app.services.notification_service import create_notification

router = APIRouter(tags=["Testers, Campaigns & Bugs"])


def _campaign_progress(db: Session, campaign: TestingCampaign) -> CampaignProgressSummary:
    invites = db.query(CampaignInvitation).filter(CampaignInvitation.campaign_id == campaign.id).all()
    parts = db.query(TesterParticipation).filter(TesterParticipation.campaign_id == campaign.id).all()
    return CampaignProgressSummary(
        required_testers=campaign.required_tester_count,
        invited_testers=len(invites),
        accepted_invitations=sum(1 for i in invites if i.status == "accepted"),
        verified_opt_ins=sum(1 for p in parts if p.opted_in_verified),
        verified_installs=sum(1 for p in parts if p.installed_verified),
        feedback_submitted=sum(1 for p in parts if p.feedback_submitted),
        completed_tasks=sum(1 for p in parts if p.completed_tasks),
    )


def _to_campaign_response(db: Session, c: TestingCampaign) -> CampaignResponse:
    return CampaignResponse(
        id=c.id,
        project_id=c.project_id,
        application_id=c.application_id,
        owner_id=c.owner_id,
        title=c.title,
        package_name=c.package_name,
        testing_track=c.testing_track,
        play_testing_url=c.play_testing_url,
        start_date=c.start_date,
        end_date=c.end_date,
        feedback_deadline=c.feedback_deadline,
        required_tester_count=c.required_tester_count,
        testing_instructions=c.testing_instructions,
        status=c.status,
        created_at=c.created_at,
        progress=_campaign_progress(db, c),
    )


@router.get("/testers")
def list_testers(
    country: Optional[str] = Query(default=None),
    android_version: Optional[str] = Query(default=None),
    availability: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = (
        db.query(TesterProfile)
        .join(User, User.id == TesterProfile.user_id)
        .filter(User.deleted_at.is_(None), User.is_active.is_(True))
    )
    if country:
        q = q.filter(TesterProfile.country.ilike(f"%{country}%"))
    if android_version:
        q = q.filter(TesterProfile.android_version == android_version)
    if availability:
        q = q.filter(TesterProfile.availability == availability)

    profiles = q.all()
    return [
        {
            "tester_id": p.user_id,
            "full_name": p.user.full_name,
            "email": p.user.email,
            "country": p.country,
            "device_model": p.device_model,
            "android_version": p.android_version,
            "availability": p.availability,
            "experience_level": p.experience_level,
            "verified_device": p.verified_device,
            "completed_campaigns_count": p.completed_campaigns_count,
        }
        for p in profiles
    ]


@router.post("/campaigns", response_model=CampaignResponse, status_code=status.HTTP_201_CREATED)
def create_campaign(
    payload: CampaignCreate,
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
    project = db.query(TestingProject).filter(TestingProject.id == payload.project_id).first()
    if not project or project.application_id != app.id:
        raise HTTPException(status_code=400, detail="Invalid project_id for this application.")

    campaign = TestingCampaign(
        project_id=project.id,
        application_id=app.id,
        owner_id=current_user.id,
        title=payload.title,
        package_name=payload.package_name,
        testing_track=payload.testing_track,
        play_testing_url=payload.play_testing_url or app.closed_testing_url,
        start_date=payload.start_date,
        end_date=payload.end_date,
        feedback_deadline=payload.feedback_deadline,
        required_tester_count=payload.required_tester_count,
        testing_instructions=payload.testing_instructions or app.test_instructions,
        status="active",
    )
    db.add(campaign)
    db.commit()
    db.refresh(campaign)
    return _to_campaign_response(db, campaign)


@router.get("/campaigns", response_model=List[CampaignResponse])
def list_campaigns(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(TestingCampaign).filter(TestingCampaign.deleted_at.is_(None))
    roles = set(current_user.role_names)
    if "developer" in roles and not roles.intersection({"admin", "super_admin"}):
        q = q.filter(TestingCampaign.owner_id == current_user.id)
    # Testers can browse active campaigns
    elif "tester" in roles and not roles.intersection({"admin", "super_admin", "developer"}):
        q = q.filter(TestingCampaign.status == "active")

    campaigns = q.order_by(TestingCampaign.created_at.desc()).all()
    return [_to_campaign_response(db, c) for c in campaigns]


@router.get("/campaigns/{campaign_id}")
def get_campaign_detail(
    campaign_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    c = db.query(TestingCampaign).filter(TestingCampaign.id == campaign_id, TestingCampaign.deleted_at.is_(None)).first()
    if not c:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    invites = db.query(CampaignInvitation).filter(CampaignInvitation.campaign_id == c.id).all()
    parts = db.query(TesterParticipation).filter(TesterParticipation.campaign_id == c.id).all()
    feedbacks = db.query(TesterFeedback).filter(TesterFeedback.campaign_id == c.id).all()

    return {
        "campaign": _to_campaign_response(db, c),
        "google_play_notice": (
            "Google Play Console remains the authoritative source for official closed testing "
            "eligibility and production release status. Invitation acceptance does not count as "
            "a verified Google Play opt-in."
        ),
        "invitations": [
            {
                "id": i.id,
                "tester_id": i.tester_id,
                "status": i.status,
                "responded_at": i.responded_at,
                "notes": i.notes,
            }
            for i in invites
        ],
        "participations": [
            {
                "id": p.id,
                "tester_id": p.tester_id,
                "accepted_invitation": p.accepted_invitation,
                "opted_in_verified": p.opted_in_verified,
                "opt_in_verification_source": p.opt_in_verification_source,
                "installed_verified": p.installed_verified,
                "install_verification_source": p.install_verification_source,
                "feedback_submitted": p.feedback_submitted,
                "completed_tasks": p.completed_tasks,
            }
            for p in parts
        ],
        "feedbacks": [TesterFeedbackResponse.model_validate(f) for f in feedbacks],
    }


@router.post("/campaigns/{campaign_id}/invite")
def invite_testers(
    campaign_id: int,
    payload: CampaignInviteRequest,
    current_user: User = Depends(require_roles("developer", "admin")),
    db: Session = Depends(get_db),
):
    c = db.query(TestingCampaign).filter(TestingCampaign.id == campaign_id, TestingCampaign.deleted_at.is_(None)).first()
    if not c:
        raise HTTPException(status_code=404, detail="Campaign not found.")

    roles = set(current_user.role_names)
    if not roles.intersection({"admin", "super_admin"}) and c.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized.")

    invited_count = 0
    for tester_id in payload.tester_ids:
        existing = (
            db.query(CampaignInvitation)
            .filter(CampaignInvitation.campaign_id == c.id, CampaignInvitation.tester_id == tester_id)
            .first()
        )
        if not existing:
            db.add(
                CampaignInvitation(
                    campaign_id=c.id,
                    tester_id=tester_id,
                    invited_by=current_user.id,
                    status="invited",
                    notes=payload.notes,
                )
            )
            invited_count += 1
            create_notification(
                db,
                user_id=tester_id,
                event_type="campaign_invitation",
                title=f"Testing invitation: {c.title}",
                message=f"You were invited to test {c.package_name}.",
                link_url=f"/campaigns/{c.id}",
            )
    db.commit()
    return {"message": f"Invited {invited_count} tester(s).", "campaign_id": c.id}


@router.post("/campaigns/{campaign_id}/respond")
def respond_to_campaign(
    campaign_id: int,
    accept: bool = Query(...),
    current_user: User = Depends(require_roles("tester", "admin")),
    db: Session = Depends(get_db),
):
    c = db.query(TestingCampaign).filter(TestingCampaign.id == campaign_id, TestingCampaign.deleted_at.is_(None)).first()
    if not c:
        raise HTTPException(status_code=404, detail="Campaign not found.")

    now = datetime.now(timezone.utc)
    invite = (
        db.query(CampaignInvitation)
        .filter(CampaignInvitation.campaign_id == c.id, CampaignInvitation.tester_id == current_user.id)
        .first()
    )
    if not invite:
        invite = CampaignInvitation(
            campaign_id=c.id,
            tester_id=current_user.id,
            invited_by=c.owner_id,
            status="accepted" if accept else "declined",
            responded_at=now,
        )
        db.add(invite)
    else:
        invite.status = "accepted" if accept else "declined"
        invite.responded_at = now

    if accept:
        part = (
            db.query(TesterParticipation)
            .filter(TesterParticipation.campaign_id == c.id, TesterParticipation.tester_id == current_user.id)
            .first()
        )
        if not part:
            db.add(
                TesterParticipation(
                    campaign_id=c.id,
                    tester_id=current_user.id,
                    accepted_invitation=True,
                    opted_in_verified=False,  # Never mark opted-in without verification
                    installed_verified=False,
                    participation_dates_json=[now.date().isoformat()],
                )
            )
        create_notification(
            db,
            user_id=c.owner_id,
            event_type="tester_joined",
            title=f"Tester joined {c.title}",
            message=f"{current_user.full_name} accepted the testing invitation.",
            link_url=f"/campaigns/{c.id}",
        )

    db.commit()
    return {"message": "Invitation response recorded.", "status": invite.status}


@router.post("/campaigns/{campaign_id}/verify-participation")
def verify_tester_participation(
    campaign_id: int,
    payload: ParticipationVerifyRequest,
    current_user: User = Depends(require_roles("developer", "admin")),
    db: Session = Depends(get_db),
):
    """Explicitly record verified Google Play opt-in or app installation with verification source."""
    part = (
        db.query(TesterParticipation)
        .filter(
            TesterParticipation.campaign_id == campaign_id,
            TesterParticipation.tester_id == payload.tester_id,
        )
        .first()
    )
    if not part:
        raise HTTPException(status_code=404, detail="Tester participation record not found.")

    now = datetime.now(timezone.utc)
    if payload.opted_in_verified is not None:
        if payload.opted_in_verified and not payload.opt_in_verification_source:
            raise HTTPException(
                status_code=400,
                detail="opt_in_verification_source is required when marking opt-in as verified.",
            )
        part.opted_in_verified = payload.opted_in_verified
        part.opt_in_verification_source = payload.opt_in_verification_source
        part.opt_in_verified_at = now if payload.opted_in_verified else None

    if payload.installed_verified is not None:
        if payload.installed_verified and not payload.install_verification_source:
            raise HTTPException(
                status_code=400,
                detail="install_verification_source is required when marking install as verified.",
            )
        part.installed_verified = payload.installed_verified
        part.install_verification_source = payload.install_verification_source
        part.installed_at = now if payload.installed_verified else None

    if payload.completed_tasks is not None:
        part.completed_tasks = payload.completed_tasks
        part.completed_at = now if payload.completed_tasks else None

    db.commit()
    return {"message": "Verification status updated."}


@router.post("/campaigns/{campaign_id}/feedback", response_model=TesterFeedbackResponse, status_code=201)
def submit_campaign_feedback(
    campaign_id: int,
    payload: TesterFeedbackCreate,
    current_user: User = Depends(require_roles("tester", "admin", "developer")),
    db: Session = Depends(get_db),
):
    c = db.query(TestingCampaign).filter(TestingCampaign.id == campaign_id, TestingCampaign.deleted_at.is_(None)).first()
    if not c:
        raise HTTPException(status_code=404, detail="Campaign not found.")

    fb = TesterFeedback(
        campaign_id=c.id,
        tester_id=current_user.id,
        rating=payload.rating,
        summary=payload.summary,
        detailed_feedback=payload.detailed_feedback,
        device_model=payload.device_model,
        android_version=payload.android_version,
    )
    db.add(fb)

    part = (
        db.query(TesterParticipation)
        .filter(TesterParticipation.campaign_id == c.id, TesterParticipation.tester_id == current_user.id)
        .first()
    )
    if part:
        part.feedback_submitted = True
        dates = list(part.participation_dates_json or [])
        today = datetime.now(timezone.utc).date().isoformat()
        if today not in dates:
            dates.append(today)
        part.participation_dates_json = dates

    db.commit()
    db.refresh(fb)

    create_notification(
        db,
        user_id=c.owner_id,
        event_type="feedback_submitted",
        title=f"New tester feedback for {c.title}",
        message=f"{current_user.full_name} submitted feedback: {payload.summary}",
        link_url=f"/campaigns/{c.id}",
    )
    return fb


@router.get("/bugs", response_model=List[BugReportResponse])
def list_bug_reports(
    application_id: Optional[int] = Query(default=None),
    severity: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(BugReport).filter(BugReport.deleted_at.is_(None))
    if application_id:
        q = q.filter(BugReport.application_id == application_id)
    if severity:
        q = q.filter(BugReport.severity == severity)
    return q.order_by(BugReport.created_at.desc()).all()


@router.post("/bugs", response_model=BugReportResponse, status_code=201)
def create_bug_report(
    payload: BugReportCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    roles = set(current_user.role_names)
    source = "human_tester" if "tester" in roles else "automated"
    bug = BugReport(
        **payload.model_dump(),
        reported_by=current_user.id,
        source=source,
    )
    db.add(bug)
    db.commit()
    db.refresh(bug)
    return bug
