"""Testing Scenarios, Steps, Devices, Jobs, Executions, Results, Screenshots, and BugReports."""

from datetime import datetime
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, SoftDeleteMixin, TimestampMixin


class TestScenario(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "test_scenarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    application_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_by: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    starting_screen: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    expected_result: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    success_conditions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    failure_conditions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    steps: Mapped[List["TestStep"]] = relationship(
        "TestStep",
        back_populates="scenario",
        order_by="TestStep.step_order",
        cascade="all, delete-orphan",
    )


class TestStep(Base, TimestampMixin):
    __tablename__ = "test_steps"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    scenario_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("test_scenarios.id", ondelete="CASCADE"), nullable=False, index=True
    )
    step_order: Mapped[int] = mapped_column(Integer, nullable=False)
    action: Mapped[str] = mapped_column(String(60), nullable=False)  # launch, tap, input, scroll, back, assert_text, wait
    target_selector: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    selector_type: Mapped[str] = mapped_column(String(40), default="id", nullable=False)  # id, xpath, accessibility_id, text
    input_value: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    expected_outcome: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    capture_screenshot: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    timeout_seconds: Mapped[int] = mapped_column(Integer, default=15, nullable=False)

    scenario: Mapped["TestScenario"] = relationship("TestScenario", back_populates="steps")


class TestDevice(Base, TimestampMixin):
    __tablename__ = "test_devices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    serial_number: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    device_name: Mapped[str] = mapped_column(String(120), nullable=False)
    device_type: Mapped[str] = mapped_column(String(30), default="emulator", nullable=False)  # emulator or physical
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    android_version: Mapped[str] = mapped_column(String(30), nullable=False)
    api_level: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    screen_resolution: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    screen_density: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    cpu_abi: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="offline", nullable=False, index=True)  # available, busy, offline, maintenance
    appium_port: Mapped[int] = mapped_column(Integer, default=4723, nullable=False)
    last_heartbeat_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class TestJob(Base, TimestampMixin):
    __tablename__ = "test_jobs"
    __table_args__ = (
        Index("ix_test_jobs_status_created", "status", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_uid: Mapped[str] = mapped_column(String(36), unique=True, nullable=False, index=True)
    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("testing_projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    application_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    build_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("application_builds.id", ondelete="SET NULL"), nullable=True
    )
    device_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("test_devices.id", ondelete="SET NULL"), nullable=True
    )
    triggered_by: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(30), default="pending", nullable=False, index=True
    )  # pending, queued, running, passed, failed, cancelled, timed_out
    current_test_case: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    progress_percent: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    test_suites_json: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    scenario_ids_json: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    celery_task_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)

    executions: Mapped[List["TestExecution"]] = relationship(
        "TestExecution", back_populates="job", cascade="all, delete-orphan"
    )
    results: Mapped[Optional["TestResult"]] = relationship(
        "TestResult", back_populates="job", uselist=False, cascade="all, delete-orphan"
    )
    screenshots: Mapped[List["TestScreenshot"]] = relationship(
        "TestScreenshot", back_populates="job", cascade="all, delete-orphan"
    )


class TestExecution(Base, TimestampMixin):
    __tablename__ = "test_executions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("test_jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    suite_name: Mapped[str] = mapped_column(String(80), nullable=False)
    case_name: Mapped[str] = mapped_column(String(160), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False)  # passed, failed, skipped, error
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    startup_time_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    memory_mb: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    cpu_percent: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    logcat_excerpt: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_detail: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    job: Mapped["TestJob"] = relationship("TestJob", back_populates="executions")


class TestResult(Base, TimestampMixin):
    __tablename__ = "test_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("test_jobs.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    total_cases: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    passed_cases: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    failed_cases: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    skipped_cases: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    crash_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    anr_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    avg_startup_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    peak_memory_mb: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    avg_cpu_percent: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    summary_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    job: Mapped["TestJob"] = relationship("TestJob", back_populates="results")


class TestScreenshot(Base, TimestampMixin):
    __tablename__ = "test_screenshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("test_jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    execution_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("test_executions.id", ondelete="SET NULL"), nullable=True
    )
    step_name: Mapped[str] = mapped_column(String(160), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    job: Mapped["TestJob"] = relationship("TestJob", back_populates="screenshots")


class BugReport(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "bug_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    application_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    job_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("test_jobs.id", ondelete="SET NULL"), nullable=True, index=True
    )
    campaign_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("testing_campaigns.id", ondelete="SET NULL"), nullable=True, index=True
    )
    reported_by: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    source: Mapped[str] = mapped_column(String(30), default="automated", nullable=False)  # automated or human_tester
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(20), default="medium", nullable=False, index=True)  # critical, high, medium, low
    status: Mapped[str] = mapped_column(String(30), default="open", nullable=False, index=True)  # open, in_review, resolved, closed
    reproduction_steps: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_logs: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    screenshot_keys_json: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    device_info: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
