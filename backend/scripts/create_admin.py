"""CLI helper to create or promote an Admin / Super Admin user."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password
from app.core.seed import seed_defaults
from app.models.user import Role, User, UserRole


def create_admin_user(email: str, password: str, full_name: str, role_name: str = "super_admin") -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_defaults(db)
        email_norm = email.strip().lower()
        user = db.query(User).filter(User.email == email_norm).first()
        if not user:
            user = User(
                email=email_norm,
                password_hash=hash_password(password),
                full_name=full_name,
                is_active=True,
                is_verified=True,
            )
            db.add(user)
            db.flush()
        else:
            user.password_hash = hash_password(password)
            user.is_active = True

        role = db.query(Role).filter(Role.name == role_name).first()
        if not role:
            raise ValueError(f"Unknown role: {role_name}")

        existing_ur = (
            db.query(UserRole)
            .filter(UserRole.user_id == user.id, UserRole.role_id == role.id)
            .first()
        )
        if not existing_ur:
            db.add(UserRole(user_id=user.id, role_id=role.id))

        db.commit()
        print(f"Created/updated {role_name} user: {email_norm}")
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Create an AppTestHub admin user.")
    parser.add_argument("--email", required=True)
    parser.add_argument("--password", required=True)
    parser.add_argument("--name", default="Platform Super Admin")
    parser.add_argument("--role", default="super_admin", choices=["admin", "super_admin"])
    args = parser.parse_args()
    create_admin_user(args.email, args.password, args.name, args.role)
