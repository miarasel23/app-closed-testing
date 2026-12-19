"""FastAPI dependencies: authentication, RBAC permissions, rate limiting, and activity logging."""

from collections import defaultdict
import time
from typing import Callable, Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.core.database import get_db
from app.core.security import decode_token
from app.models.core import ActivityLog, User, UserRole

bearer_scheme = HTTPBearer(auto_error=False)
_rate_limit_buckets: dict[str, list[float]] = defaultdict(list)


def rate_limiter(request: Request) -> None:
    client_ip = request.client.host if request.client else "unknown"
    now = time.time()
    window_start = now - 60.0
    bucket = [ts for ts in _rate_limit_buckets[client_ip] if ts > window_start]
    if len(bucket) >= settings.RATE_LIMIT_REQUESTS_PER_MINUTE:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded.",
        )
    bucket.append(now)
    _rate_limit_buckets[client_ip] = bucket


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials required.",
        )

    payload = decode_token(credentials.credentials)
    if not payload or payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
        )

    try:
        user_id = int(payload["sub"])
    except (KeyError, ValueError, TypeError):
        raise HTTPException(status_code=401, detail="Invalid token subject.")

    user = (
        db.query(User)
        .options(joinedload(User.user_roles).joinedload(UserRole.role))
        .filter(User.id == user_id, User.deleted_at.is_(None))
        .first()
    )
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User account inactive or missing.")
    return user


def require_roles(*allowed_roles: str) -> Callable[[User], User]:
    def _checker(current_user: User = Depends(get_current_user)) -> User:
        user_roles = set(current_user.role_names)
        if "admin" in user_roles:
            return current_user
        if not user_roles.intersection(allowed_roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires one of roles: {', '.join(allowed_roles)}",
            )
        return current_user

    return _checker


def log_activity(
    db: Session,
    *,
    event_type: str,
    message: str,
    user_id: Optional[int] = None,
    device_id: Optional[int] = None,
    ip_address: Optional[str] = None,
    metadata: Optional[dict] = None,
) -> ActivityLog:
    entry = ActivityLog(
        user_id=user_id,
        device_id=device_id,
        event_type=event_type,
        message=message,
        ip_address=ip_address,
        metadata_json=metadata,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry
