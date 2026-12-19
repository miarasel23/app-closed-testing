"""Schemas for Managed Devices, Device Groups, and Secure Pairing."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class DeviceGroupCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: Optional[str] = Field(default=None, max_length=255)
    color: str = Field(default="#635BFF", max_length=20)


class DeviceGroupResponse(DeviceGroupCreate):
    id: int
    owner_id: int
    created_at: datetime

    model_config = {"from_attributes": True}


class PairingCreateRequest(BaseModel):
    group_id: Optional[int] = None
    expires_in_minutes: int = Field(default=15, ge=1, le=120)


class PairingTokenResponse(BaseModel):
    id: int
    code: str
    group_id: Optional[int]
    expires_at: datetime
    qr_payload: str

    model_config = {"from_attributes": True}


class PairingAuthorizeRequest(BaseModel):
    pairing_code: str = Field(min_length=4, max_length=12)
    device_uid: str = Field(min_length=4, max_length=64)
    device_name: str = Field(min_length=1, max_length=140)
    device_type: str = Field(default="android", pattern="^(android|windows|macos|linux)$")
    model: str = Field(default="Unknown", max_length=120)
    os_version: str = Field(default="Unknown", max_length=60)
    network_type: Optional[str] = Field(default="wifi", max_length=40)
    screen_width: Optional[int] = None
    screen_height: Optional[int] = None
    battery_level: Optional[int] = Field(default=None, ge=0, le=100)
    accessibility_enabled: bool = False
    screen_capture_granted: bool = False


class PairingAuthorizeResponse(BaseModel):
    device_id: int
    device_uid: str
    device_token: str
    ws_url: str
    message: str


class ManagedDeviceUpdate(BaseModel):
    device_name: Optional[str] = Field(default=None, min_length=1, max_length=140)
    group_id: Optional[int] = None


class ManagedDeviceResponse(BaseModel):
    id: int
    device_uid: str
    owner_id: int
    group_id: Optional[int]
    device_name: str
    device_type: str
    model: str
    os_version: str
    ip_address: Optional[str]
    network_type: Optional[str]
    connection_status: str
    battery_level: Optional[int]
    screen_width: Optional[int]
    screen_height: Optional[int]
    is_authorized: bool
    accessibility_enabled: bool
    screen_capture_granted: bool
    last_active_at: Optional[datetime]
    created_at: datetime

    model_config = {"from_attributes": True}
