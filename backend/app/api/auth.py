"""Authentication and user profile endpoints."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import get_current_user, rate_limiter, record_audit_log
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models.platform import Subscription
from app.models.user import DeveloperProfile, Role, TesterProfile, User, UserRole
from app.schemas.auth import (
    AuthResponse,
    DeveloperProfileUpdate,
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TesterProfileUpdate,
    TokenResponse,
    UserResponse,
)

router = APIRouter(prefix="/auth", tags=["Authentication"], dependencies=[Depends(rate_limiter)])


def _to_user_response(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        is_active=user.is_active,
        is_verified=user.is_verified,
        roles=user.role_names,
        created_at=user.created_at,
    )


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email is already registered.")

    role = db.query(Role).filter(Role.name == payload.role).first()
    if not role:
        role = Role(name=payload.role, description=f"{payload.role} role")
        db.add(role)
        db.flush()

    user = User(
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        is_active=True,
        is_verified=False,
    )
    db.add(user)
    db.flush()

    db.add(UserRole(user_id=user.id, role_id=role.id))

    if payload.role == "developer":
        db.add(DeveloperProfile(user_id=user.id, country=payload.country))
        db.add(
            Subscription(
                user_id=user.id,
                plan_code="free",
                status="active",
                max_projects=2,
                max_monthly_jobs=10,
                max_testers_per_campaign=15,
                price_monthly_usd=0.0,
            )
        )
    elif payload.role == "tester":
        db.add(
            TesterProfile(
                user_id=user.id,
                country=payload.country or "Unspecified",
                device_model=payload.device_model or "Android Device",
                android_version=payload.android_version or "14",
                availability=payload.availability or "available",
                experience_level=payload.experience_level or "intermediate",
            )
        )

    db.commit()
    user = (
        db.query(User)
        .options(joinedload(User.user_roles).joinedload(UserRole.role))
        .filter(User.id == user.id)
        .first()
    )
    assert user is not None

    record_audit_log(
        db,
        user_id=user.id,
        action="user.register",
        resource_type="user",
        resource_id=str(user.id),
        ip_address=request.client.host if request.client else None,
        details={"role": payload.role},
    )

    tokens = TokenResponse(
        access_token=create_access_token(str(user.id), user.role_names),
        refresh_token=create_refresh_token(str(user.id)),
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )
    return AuthResponse(user=_to_user_response(user), tokens=tokens)


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = (
        db.query(User)
        .options(joinedload(User.user_roles).joinedload(UserRole.role))
        .filter(User.email == payload.email.lower(), User.deleted_at.is_(None))
        .first()
    )
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled.")

    user.last_login_at = datetime.now(timezone.utc)
    db.commit()

    record_audit_log(
        db,
        user_id=user.id,
        action="user.login",
        resource_type="user",
        resource_id=str(user.id),
        ip_address=request.client.host if request.client else None,
    )

    tokens = TokenResponse(
        access_token=create_access_token(str(user.id), user.role_names),
        refresh_token=create_refresh_token(str(user.id)),
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )
    return AuthResponse(user=_to_user_response(user), tokens=tokens)


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(payload: RefreshRequest, db: Session = Depends(get_db)):
    decoded = decode_token(payload.refresh_token)
    if not decoded or decoded.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token.")

    user = (
        db.query(User)
        .options(joinedload(User.user_roles).joinedload(UserRole.role))
        .filter(User.id == int(decoded["sub"]), User.deleted_at.is_(None), User.is_active.is_(True))
        .first()
    )
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive.")

    return TokenResponse(
        access_token=create_access_token(str(user.id), user.role_names),
        refresh_token=create_refresh_token(str(user.id)),
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


@router.post("/logout")
def logout(request: Request, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    record_audit_log(
        db,
        user_id=current_user.id,
        action="user.logout",
        resource_type="user",
        resource_id=str(current_user.id),
        ip_address=request.client.host if request.client else None,
    )
    return {"message": "Logged out successfully."}


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return _to_user_response(current_user)


@router.put("/profile/developer")
def update_developer_profile(
    payload: DeveloperProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.query(DeveloperProfile).filter(DeveloperProfile.user_id == current_user.id).first()
    if not profile:
        profile = DeveloperProfile(user_id=current_user.id)
        db.add(profile)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(profile, k, v)
    db.commit()
    db.refresh(profile)
    return {"message": "Developer profile updated.", "profile_id": profile.id}


@router.put("/profile/tester")
def update_tester_profile(
    payload: TesterProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.query(TesterProfile).filter(TesterProfile.user_id == current_user.id).first()
    if not profile:
        profile = TesterProfile(user_id=current_user.id, **payload.model_dump())
        db.add(profile)
    else:
        for k, v in payload.model_dump().items():
            setattr(profile, k, v)
    db.commit()
    db.refresh(profile)
    return {"message": "Tester profile updated.", "profile_id": profile.id}
