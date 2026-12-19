"""Authentication, User, and Profile Pydantic schemas."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field, field_validator


ALLOWED_SELF_ROLES = {"developer", "tester"}


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=150)
    role: str = Field(default="developer")
    # Optional tester fields when registering as a tester
    country: Optional[str] = Field(default=None, max_length=80)
    device_model: Optional[str] = Field(default=None, max_length=120)
    android_version: Optional[str] = Field(default=None, max_length=30)
    availability: Optional[str] = Field(default="available", max_length=50)
    experience_level: Optional[str] = Field(default="intermediate", max_length=40)

    @field_validator("role")
    @classmethod
    def validate_role(cls, v: str) -> str:
        if v not in ALLOWED_SELF_ROLES:
            raise ValueError("Self-registration role must be 'developer' or 'tester'.")
        return v


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class UserResponse(BaseModel):
    id: int
    email: EmailStr
    full_name: str
    is_active: bool
    is_verified: bool
    roles: List[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class AuthResponse(BaseModel):
    user: UserResponse
    tokens: TokenResponse


class DeveloperProfileUpdate(BaseModel):
    company_name: Optional[str] = Field(default=None, max_length=150)
    website_url: Optional[str] = Field(default=None, max_length=255)
    google_play_developer_id: Optional[str] = Field(default=None, max_length=120)
    country: Optional[str] = Field(default=None, max_length=80)
    bio: Optional[str] = None


class TesterProfileUpdate(BaseModel):
    country: str = Field(min_length=2, max_length=80)
    device_model: str = Field(min_length=2, max_length=120)
    android_version: str = Field(min_length=1, max_length=30)
    availability: str = Field(default="available", max_length=50)
    experience_level: str = Field(default="intermediate", max_length=40)
    devices_json: Optional[dict] = None
