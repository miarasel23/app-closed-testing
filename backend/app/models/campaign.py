"""Closed Testing Campaigns, Invitations, Tester Participations, and Feedback."""

from datetime import datetime
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, SoftDeleteMixin, TimestampMixin


class TestingCampaign(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "testing_campaigns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("testing_projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    application_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    owner_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    package_name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    testing_track: Mapped[str] = mapped_column(String(40), default="closed", nullable=False)
    play_testing_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    start_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    feedback_deadline: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    required_tester_count: Mapped[int] = mapped_column(Integer, default=12, nullable=False)
    testing_instructions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="draft", nullable=False, index=True)  # draft, active, completed, paused

    invitations: Mapped[List["CampaignInvitation"]] = relationship(
        "CampaignInvitation", back_populates="campaign", cascade="all, delete-orphan"
    )
    participations: Mapped[List["TesterParticipation"]] = relationship(
        "TesterParticipation", back_populates="campaign", cascade="all, delete-orphan"
    )


class CampaignInvitation(Base, TimestampMixin):
    __tablename__ = "campaign_invitations"
    __table_args__ = (
        UniqueConstraint("campaign_id", "tester_id", name="uq_campaign_tester_invite"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campaign_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("testing_campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tester_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    invited_by: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(30), default="invited", nullable=False, index=True
    )  # invited, accepted, declined, expired
    responded_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    campaign: Mapped["TestingCampaign"] = relationship("TestingCampaign", back_populates="invitations")


class TesterParticipation(Base, TimestampMixin):
    __tablename__ = "tester_participations"
    __table_args__ = (
        UniqueConstraint("campaign_id", "tester_id", name="uq_campaign_tester_participation"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campaign_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("testing_campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tester_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Tracked separately — never conflate acceptance with verified Google Play opt-in
    accepted_invitation: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    opted_in_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    opt_in_verification_source: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    opt_in_verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    installed_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    install_verification_source: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    installed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    feedback_submitted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    completed_tasks: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    participation_dates_json: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)

    campaign: Mapped["TestingCampaign"] = relationship("TestingCampaign", back_populates="participations")


class TesterFeedback(Base, TimestampMixin):
    __tablename__ = "tester_feedback"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campaign_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("testing_campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tester_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    rating: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    summary: Mapped[str] = mapped_column(String(200), nullable=False)
    detailed_feedback: Mapped[str] = mapped_column(Text, nullable=False)
    device_model: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    android_version: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    screenshot_keys_json: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="submitted", nullable=False)  # submitted, reviewed, acknowledged
