"""Idempotent database seeding for roles, permissions, and default system settings."""

from sqlalchemy.orm import Session

from app.models.platform import SystemSetting
from app.models.user import Permission, Role


DEFAULT_ROLES = {
    "super_admin": "Full platform control, pricing, infrastructure, and system configuration",
    "admin": "Manage testing projects, testers, test execution, and review reports",
    "developer": "Create projects, submit Android apps, run tests, and manage campaigns",
    "tester": "Join testing campaigns, install builds, execute scenarios, and submit feedback",
}

DEFAULT_PERMISSIONS = [
    ("platform:manage", "Manage entire platform and system settings"),
    ("users:manage", "Manage user accounts and roles"),
    ("projects:manage", "Create and manage testing projects"),
    ("apps:submit", "Submit Android applications and builds"),
    ("tests:execute", "Start and monitor automated Android test jobs"),
    ("tests:cancel", "Cancel running test jobs"),
    ("scenarios:manage", "Create and edit test scenarios"),
    ("campaigns:manage", "Create and manage closed testing campaigns"),
    ("campaigns:participate", "Join campaigns and submit tester feedback"),
    ("reports:view", "View and download testing reports"),
    ("billing:manage", "Manage subscriptions and pricing plans"),
]

DEFAULT_SETTINGS = [
    ("platform_name", "AppTestHub", "string", "Public platform name", True),
    ("max_upload_size_mb", "250", "int", "Maximum APK/AAB upload size in MB", True),
    ("google_play_closed_testing_min_testers", "12", "int", "Google Play closed testing minimum testers reference", True),
    ("google_play_closed_testing_min_days", "14", "int", "Google Play closed testing minimum consecutive days reference", True),
    ("allow_new_registrations", "true", "bool", "Allow public user registration", True),
]


def seed_defaults(db: Session) -> None:
    """Create default roles, permissions, and system settings if they do not exist."""
    existing_perms = {p.code: p for p in db.query(Permission).all()}
    for code, desc in DEFAULT_PERMISSIONS:
        if code not in existing_perms:
            perm = Permission(code=code, description=desc)
            db.add(perm)
            existing_perms[code] = perm
    db.flush()

    existing_roles = {r.name: r for r in db.query(Role).all()}
    for name, desc in DEFAULT_ROLES.items():
        if name not in existing_roles:
            role = Role(name=name, description=desc)
            db.add(role)
            existing_roles[name] = role
    db.flush()

    existing_settings = {s.setting_key for s in db.query(SystemSetting).all()}
    for key, val, val_type, desc, is_pub in DEFAULT_SETTINGS:
        if key not in existing_settings:
            db.add(
                SystemSetting(
                    setting_key=key,
                    setting_value=val,
                    value_type=val_type,
                    description=desc,
                    is_public=is_pub,
                )
            )
    db.commit()
