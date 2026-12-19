"""Schemas for Test Scenarios, Steps, Devices, Jobs, Executions, Results, and Bug Reports."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class TestStepCreate(BaseModel):
    step_order: int = Field(ge=1)
    action: str = Field(max_length=60)  # launch, tap, input, scroll, back, assert_text, wait
    target_selector: Optional[str] = Field(default=None, max_length=255)
    selector_type: str = Field(default="id", max_length=40)
    input_value: Optional[str] = Field(default=None, max_length=500)
    expected_outcome: Optional[str] = Field(default=None, max_length=255)
    capture_screenshot: bool = True
    timeout_seconds: int = Field(default=15, ge=1, le=120)


class TestStepResponse(TestStepCreate):
    id: int
    scenario_id: int

    model_config = {"from_attributes": True}


class TestScenarioCreate(BaseModel):
    application_id: int
    name: str = Field(min_length=2, max_length=160)
    description: Optional[str] = None
    starting_screen: Optional[str] = Field(default=None, max_length=150)
    expected_result: Optional[str] = None
    success_conditions: Optional[str] = None
    failure_conditions: Optional[str] = None
    steps: List[TestStepCreate] = []


class TestScenarioUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    description: Optional[str] = None
    starting_screen: Optional[str] = Field(default=None, max_length=150)
    expected_result: Optional[str] = None
    success_conditions: Optional[str] = None
    failure_conditions: Optional[str] = None
    is_active: Optional[bool] = None
    steps: Optional[List[TestStepCreate]] = None


class TestScenarioResponse(BaseModel):
    id: int
    application_id: int
    created_by: int
    name: str
    description: Optional[str]
    starting_screen: Optional[str]
    expected_result: Optional[str]
    success_conditions: Optional[str]
    failure_conditions: Optional[str]
    is_active: bool
    created_at: datetime
    steps: List[TestStepResponse] = []

    model_config = {"from_attributes": True}


class TestDeviceCreate(BaseModel):
    serial_number: str = Field(min_length=2, max_length=120)
    device_name: str = Field(min_length=2, max_length=120)
    device_type: str = Field(default="emulator", max_length=30)
    model: str = Field(min_length=2, max_length=120)
    android_version: str = Field(min_length=1, max_length=30)
    api_level: Optional[int] = None
    screen_resolution: Optional[str] = None
    screen_density: Optional[int] = None
    cpu_abi: Optional[str] = None
    appium_port: int = 4723


class TestDeviceResponse(TestDeviceCreate):
    id: int
    status: str
    last_heartbeat_at: Optional[datetime]
    created_at: datetime

    model_config = {"from_attributes": True}


class TestJobStartRequest(BaseModel):
    project_id: int
    application_id: int
    build_id: Optional[int] = None
    device_id: Optional[int] = None
    test_suites: List[str] = Field(
        default=["installation", "launch", "ui", "stability", "compatibility", "performance", "network"]
    )
    scenario_ids: List[int] = Field(default=[])


class TestExecutionResponse(BaseModel):
    id: int
    job_id: int
    suite_name: str
    case_name: str
    status: str
    duration_ms: int
    startup_time_ms: Optional[int]
    memory_mb: Optional[float]
    cpu_percent: Optional[float]
    logcat_excerpt: Optional[str]
    error_detail: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class TestResultResponse(BaseModel):
    id: int
    job_id: int
    total_cases: int
    passed_cases: int
    failed_cases: int
    skipped_cases: int
    crash_count: int
    anr_count: int
    avg_startup_ms: Optional[int]
    peak_memory_mb: Optional[float]
    avg_cpu_percent: Optional[float]
    total_duration_ms: int
    summary_json: Optional[Dict[str, Any]]

    model_config = {"from_attributes": True}


class TestScreenshotResponse(BaseModel):
    id: int
    job_id: int
    execution_id: Optional[int]
    step_name: str
    storage_key: str
    captured_at: datetime

    model_config = {"from_attributes": True}


class TestJobResponse(BaseModel):
    id: int
    job_uid: str
    project_id: int
    application_id: int
    build_id: Optional[int]
    device_id: Optional[int]
    triggered_by: int
    status: str
    current_test_case: Optional[str]
    progress_percent: int
    test_suites_json: Optional[List[str]]
    scenario_ids_json: Optional[List[int]]
    started_at: Optional[datetime]
    ended_at: Optional[datetime]
    error_message: Optional[str]
    created_at: datetime
    executions: List[TestExecutionResponse] = []
    results: Optional[TestResultResponse] = None
    screenshots: List[TestScreenshotResponse] = []

    model_config = {"from_attributes": True}


class BugReportCreate(BaseModel):
    application_id: int
    job_id: Optional[int] = None
    campaign_id: Optional[int] = None
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=5)
    severity: str = Field(default="medium")
    reproduction_steps: Optional[str] = None
    error_logs: Optional[str] = None
    device_info: Optional[str] = None


class BugReportResponse(BugReportCreate):
    id: int
    reported_by: int
    source: str
    status: str
    screenshot_keys_json: Optional[List[str]]
    created_at: datetime

    model_config = {"from_attributes": True}
