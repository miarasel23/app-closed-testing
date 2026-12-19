"""Schemas for Notifications, Subscriptions, Payments, System Settings, and Dashboard."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class NotificationResponse(BaseModel):
    id: int
    user_id: int
    event_type: str
    title: str
    message: str
    link_url: Optional[str]
    is_read: bool
    email_sent: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class SubscriptionPlanInfo(BaseModel):
    plan_code: str
    name: str
    price_monthly_usd: float
    max_projects: int
    max_monthly_jobs: int
    max_testers_per_campaign: int
    features: List[str]


class SubscriptionResponse(BaseModel):
    id: int
    user_id: int
    plan_code: str
    status: str
    max_projects: int
    max_monthly_jobs: int
    max_testers_per_campaign: int
    price_monthly_usd: float
    current_period_start: datetime
    current_period_end: Optional[datetime]

    model_config = {"from_attributes": True}


class SubscriptionChangeRequest(BaseModel):
    plan_code: str = Field(pattern="^(free|starter|professional|enterprise)$")


class SystemSettingUpdate(BaseModel):
    setting_value: str
    description: Optional[str] = None


class DashboardOverview(BaseModel):
    total_projects: int
    active_testing_projects: int
    completed_campaigns: int
    automated_tests_executed: int
    tests_passed: int
    tests_failed: int
    real_registered_testers: int
    verified_tester_participation: int


class DashboardAnalytics(BaseModel):
    testing_activity: List[Dict[str, Any]]
    test_success_rate: List[Dict[str, Any]]
    failed_test_distribution: List[Dict[str, Any]]
    device_compatibility: List[Dict[str, Any]]
    campaign_progress: List[Dict[str, Any]]
