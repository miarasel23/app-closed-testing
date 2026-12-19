"""Notifications, Subscriptions, Billing, Admin, and Super Admin endpoints."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.deps import get_current_user, record_audit_log, require_roles
from app.models.platform import AuditLog, Notification, Payment, Subscription, SystemSetting
from app.models.user import Role, User, UserRole
from app.schemas.platform import (
    NotificationResponse,
    SubscriptionChangeRequest,
    SubscriptionPlanInfo,
    SubscriptionResponse,
    SystemSettingUpdate,
)

router = APIRouter(tags=["Platform, Subscriptions & Admin"])

SUBSCRIPTION_PLANS = {
    "free": SubscriptionPlanInfo(
        plan_code="free",
        name="Free",
        price_monthly_usd=0.0,
        max_projects=2,
        max_monthly_jobs=10,
        max_testers_per_campaign=15,
        features=["2 testing projects", "Basic automated testing", "Basic JSON/PDF reports"],
    ),
    "starter": SubscriptionPlanInfo(
        plan_code="starter",
        name="Starter",
        price_monthly_usd=29.0,
        max_projects=10,
        max_monthly_jobs=100,
        max_testers_per_campaign=30,
        features=["10 testing projects", "Extended device testing", "Detailed PDF & JSON reports"],
    ),
    "professional": SubscriptionPlanInfo(
        plan_code="professional",
        name="Professional",
        price_monthly_usd=79.0,
        max_projects=50,
        max_monthly_jobs=500,
        max_testers_per_campaign=100,
        features=["Multiple testing environments", "Appium scenario automation", "Team access"],
    ),
    "enterprise": SubscriptionPlanInfo(
        plan_code="enterprise",
        name="Enterprise",
        price_monthly_usd=249.0,
        max_projects=999,
        max_monthly_jobs=5000,
        max_testers_per_campaign=500,
        features=["Custom device infrastructure", "API access", "Dedicated testing workers"],
    ),
}


@router.get("/notifications", response_model=List[NotificationResponse])
def list_notifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(50)
        .all()
    )


@router.post("/notifications/{notif_id}/read")
def mark_notification_read(
    notif_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    n = (
        db.query(Notification)
        .filter(Notification.id == notif_id, Notification.user_id == current_user.id)
        .first()
    )
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found.")
    n.is_read = True
    db.commit()
    return {"message": "Marked as read."}


@router.get("/subscriptions/plans", response_model=List[SubscriptionPlanInfo])
def get_plans():
    return list(SUBSCRIPTION_PLANS.values())


@router.get("/subscriptions/me", response_model=SubscriptionResponse)
def get_my_subscription(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sub = db.query(Subscription).filter(Subscription.user_id == current_user.id).first()
    if not sub:
        free = SUBSCRIPTION_PLANS["free"]
        sub = Subscription(
            user_id=current_user.id,
            plan_code="free",
            status="active",
            max_projects=free.max_projects,
            max_monthly_jobs=free.max_monthly_jobs,
            max_testers_per_campaign=free.max_testers_per_campaign,
            price_monthly_usd=free.price_monthly_usd,
        )
        db.add(sub)
        db.commit()
        db.refresh(sub)
    return sub


@router.post("/subscriptions/change", response_model=SubscriptionResponse)
def change_subscription(
    payload: SubscriptionChangeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    plan = SUBSCRIPTION_PLANS[payload.plan_code]
    sub = db.query(Subscription).filter(Subscription.user_id == current_user.id).first()
    if not sub:
        sub = Subscription(user_id=current_user.id)
        db.add(sub)

    sub.plan_code = plan.plan_code
    sub.max_projects = plan.max_projects
    sub.max_monthly_jobs = plan.max_monthly_jobs
    sub.max_testers_per_campaign = plan.max_testers_per_campaign
    sub.price_monthly_usd = plan.price_monthly_usd
    sub.status = "active"
    db.commit()
    db.refresh(sub)
    return sub


@router.get("/billing/payments")
def list_my_payments(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return (
        db.query(Payment)
        .filter(Payment.user_id == current_user.id)
        .order_by(Payment.created_at.desc())
        .all()
    )


@router.get("/admin/users")
def admin_list_users(
    current_user: User = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
):
    users = (
        db.query(User)
        .options(joinedload(User.user_roles).joinedload(UserRole.role))
        .filter(User.deleted_at.is_(None))
        .order_by(User.created_at.desc())
        .all()
    )
    return [
        {
            "id": u.id,
            "email": u.email,
            "full_name": u.full_name,
            "is_active": u.is_active,
            "roles": u.role_names,
            "created_at": u.created_at,
        }
        for u in users
    ]


@router.put("/super-admin/users/{user_id}/role")
def super_admin_assign_role(
    user_id: int,
    role_name: str,
    current_user: User = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    role = db.query(Role).filter(Role.name == role_name).first()
    if not user or not role:
        raise HTTPException(status_code=404, detail="User or role not found.")
    existing = db.query(UserRole).filter(UserRole.user_id == user.id, UserRole.role_id == role.id).first()
    if not existing:
        db.add(UserRole(user_id=user.id, role_id=role.id))
        db.commit()
    record_audit_log(
        db,
        user_id=current_user.id,
        action="super_admin.assign_role",
        resource_type="user",
        resource_id=str(user.id),
        details={"role": role_name},
    )
    return {"message": f"Role '{role_name}' assigned to user {user.email}."}


@router.get("/super-admin/settings")
def get_system_settings(
    current_user: User = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
):
    return db.query(SystemSetting).order_by(SystemSetting.setting_key.asc()).all()


@router.put("/super-admin/settings/{setting_key}")
def update_system_setting(
    setting_key: str,
    payload: SystemSettingUpdate,
    current_user: User = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
):
    setting = db.query(SystemSetting).filter(SystemSetting.setting_key == setting_key).first()
    if not setting:
        setting = SystemSetting(
            setting_key=setting_key,
            setting_value=payload.setting_value,
            description=payload.description,
        )
        db.add(setting)
    else:
        setting.setting_value = payload.setting_value
        if payload.description is not None:
            setting.description = payload.description
    db.commit()
    return setting


@router.get("/super-admin/audit-logs")
def get_audit_logs(
    current_user: User = Depends(require_roles("super_admin", "admin")),
    db: Session = Depends(get_db),
):
    return db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(100).all()
