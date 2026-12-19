"""Idempotent seeding of default RBAC roles."""

from sqlalchemy.orm import Session

from app.models.core import Role

DEFAULT_ROLES = {
    "admin": "Full access to manage devices, groups, pairing, remote sessions, and users",
    "operator": "Pair devices, create groups, and run synchronized or individual remote control sessions",
    "viewer": "View online devices, telemetry, and activity logs (read-only)",
}


def seed_defaults(db: Session) -> None:
    existing = {r.name for r in db.query(Role).all()}
    for name, desc in DEFAULT_ROLES.items():
        if name not in existing:
            db.add(Role(name=name, description=desc))
    db.commit()
