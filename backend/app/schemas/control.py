"""Schemas for Remote Sessions, Synchronized Control, File Transfers, and Dashboard."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class SessionCreateRequest(BaseModel):
    control_mode: str = Field(default="single", pattern="^(all|selected|single)$")
    target_device_ids: List[int] = Field(default_factory=list)
    master_device_id: Optional[int] = None


class SessionResponse(BaseModel):
    id: int
    session_uid: str
    operator_id: int
    control_mode: str
    target_device_ids_json: List[int]
    master_device_id: Optional[int]
    status: str
    started_at: datetime
    ended_at: Optional[datetime]

    model_config = {"from_attributes": True}


class ControlDispatchRequest(BaseModel):
    control_mode: str = Field(default="single", pattern="^(all|selected|single)$")
    target_device_ids: List[int] = Field(default_factory=list)
    session_id: Optional[int] = None
    action_type: str = Field(
        pattern="^(tap|swipe|text|keyevent|launch_app|check_app|screenshot|record_start|record_stop|clipboard|home|back|recents)$"
    )
    payload: Dict[str, Any] = Field(default_factory=dict)


class DeviceCheckReport(BaseModel):
    device_id: int
    device_name: str
    model: str
    installed: bool
    launch_ok: bool
    ui_ok: bool
    stability_ok: bool
    crash_count: int = 0
    anr_count: int = 0
    status: str  # passed, failed, not_installed
    detail: str


class AutoCheckSummary(BaseModel):
    package_name: str
    total_target_devices: int
    installed_count: int
    checked_count: int
    passed_count: int
    failed_count: int
    device_reports: List[DeviceCheckReport]


class ControlDispatchResponse(BaseModel):
    dispatched_count: int
    target_device_ids: List[int]
    offline_device_ids: List[int]
    action_type: str
    check_report: Optional[AutoCheckSummary] = None


class ActivityLogResponse(BaseModel):
    id: int
    user_id: Optional[int]
    device_id: Optional[int]
    event_type: str
    message: str
    ip_address: Optional[str]
    metadata_json: Optional[Dict[str, Any]]
    created_at: datetime

    model_config = {"from_attributes": True}


class DashboardSummaryResponse(BaseModel):
    total_registered_devices: int
    online_devices: int
    offline_devices: int
    active_remote_sessions: int
    total_groups: int
    recent_commands_count: int


class PricingUpdateRequest(BaseModel):
    price_per_package: float = Field(gt=0)


class AppSubmissionCreate(BaseModel):
    phone_number: str = Field(min_length=5, max_length=40)
    package_names: List[str] = Field(min_length=1)


class AppSubmissionResponse(BaseModel):
    id: int
    phone_number: str
    package_names_json: List[str]
    package_count: int
    unit_price: float
    total_price: float
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class SavedPackageCreate(BaseModel):
    package_name: str = Field(min_length=3, max_length=500)


class SavedPackageResponse(BaseModel):
    id: int
    package_name: str
    source_url: Optional[str] = None
    created_at: datetime
    expires_at: datetime
    days_remaining: int

    model_config = {"from_attributes": True}


class BatchCheckRequest(BaseModel):
    package_names: List[str] = Field(min_length=1)
    runs_per_package: int = Field(default=15, ge=15, le=100)
    uninstall_after_test: bool = True
    control_mode: str = Field(default="all", pattern="^(all|selected|single)$")
    target_device_ids: List[int] = Field(default_factory=list)
