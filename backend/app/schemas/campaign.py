"""Schemas for Closed Testing Campaigns, Invitations, Participations, and Feedback."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class CampaignCreate(BaseModel):
    project_id: int
    application_id: int
    title: str = Field(min_length=3, max_length=180)
    package_name: str = Field(min_length=3, max_length=200)
    testing_track: str = Field(default="closed", max_length=40)
    play_testing_url: Optional[str] = Field(default=None, max_length=500)
    start_date: datetime
    end_date: datetime
    feedback_deadline: Optional[datetime] = None
    required_tester_count: int = Field(default=12, ge=1, le=500)
    testing_instructions: Optional[str] = None


class CampaignInviteRequest(BaseModel):
    tester_ids: List[int] = Field(min_length=1)
    notes: Optional[str] = None


class ParticipationVerifyRequest(BaseModel):
    tester_id: int
    opted_in_verified: Optional[bool] = None
    opt_in_verification_source: Optional[str] = Field(default=None, max_length=120)
    installed_verified: Optional[bool] = None
    install_verification_source: Optional[str] = Field(default=None, max_length=120)
    completed_tasks: Optional[bool] = None


class TesterFeedbackCreate(BaseModel):
    rating: int = Field(ge=1, le=5)
    summary: str = Field(min_length=3, max_length=200)
    detailed_feedback: str = Field(min_length=10)
    device_model: Optional[str] = Field(default=None, max_length=120)
    android_version: Optional[str] = Field(default=None, max_length=30)


class TesterFeedbackResponse(TesterFeedbackCreate):
    id: int
    campaign_id: int
    tester_id: int
    status: str
    screenshot_keys_json: Optional[List[str]]
    created_at: datetime

    model_config = {"from_attributes": True}


class CampaignProgressSummary(BaseModel):
    required_testers: int
    invited_testers: int
    accepted_invitations: int
    verified_opt_ins: int
    verified_installs: int
    feedback_submitted: int
    completed_tasks: int


class CampaignResponse(BaseModel):
    id: int
    project_id: int
    application_id: int
    owner_id: int
    title: str
    package_name: str
    testing_track: str
    play_testing_url: Optional[str]
    start_date: datetime
    end_date: datetime
    feedback_deadline: Optional[datetime]
    required_tester_count: int
    testing_instructions: Optional[str]
    status: str
    created_at: datetime
    progress: Optional[CampaignProgressSummary] = None

    model_config = {"from_attributes": True}
