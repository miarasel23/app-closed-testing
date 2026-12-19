"""Application, Build, and TestingProject Pydantic schemas."""

import re
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator

PACKAGE_NAME_REGEX = re.compile(r"^[a-zA-Z][a-zA-Z0-9_]*(\.[a-zA-Z][a-zA-Z0-9_]*)+$")


class ApplicationCreate(BaseModel):
    app_name: str = Field(min_length=2, max_length=160)
    package_name: str = Field(min_length=3, max_length=200)
    play_store_url: Optional[str] = Field(default=None, max_length=500)
    closed_testing_url: Optional[str] = Field(default=None, max_length=500)
    version_name: Optional[str] = Field(default=None, max_length=60)
    version_code: Optional[int] = Field(default=None, ge=1)
    testing_track: str = Field(default="closed", max_length=40)
    description: Optional[str] = None
    developer_notes: Optional[str] = None
    test_instructions: Optional[str] = None
    test_credentials_json: Optional[Dict[str, Any]] = None

    @field_validator("package_name")
    @classmethod
    def validate_package_name(cls, v: str) -> str:
        v = v.strip()
        if not PACKAGE_NAME_REGEX.match(v):
            raise ValueError(
                "Invalid Android package name format. Example: com.example.myapp"
            )
        return v


class ApplicationUpdate(BaseModel):
    app_name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    play_store_url: Optional[str] = Field(default=None, max_length=500)
    closed_testing_url: Optional[str] = Field(default=None, max_length=500)
    version_name: Optional[str] = Field(default=None, max_length=60)
    version_code: Optional[int] = Field(default=None, ge=1)
    testing_track: Optional[str] = Field(default=None, max_length=40)
    description: Optional[str] = None
    developer_notes: Optional[str] = None
    test_instructions: Optional[str] = None
    test_credentials_json: Optional[Dict[str, Any]] = None


class ApplicationBuildResponse(BaseModel):
    id: int
    application_id: int
    file_name: str
    file_type: str
    file_size_bytes: int
    sha256_hash: str
    extracted_package_name: Optional[str]
    extracted_version_name: Optional[str]
    extracted_version_code: Optional[int]
    min_sdk_version: Optional[int]
    target_sdk_version: Optional[int]
    package_verified: bool
    permissions_json: Optional[List[str]]
    validation_error: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class TestingProjectResponse(BaseModel):
    id: int
    project_code: str
    application_id: int
    owner_id: int
    name: str
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ApplicationResponse(BaseModel):
    id: int
    owner_id: int
    app_name: str
    package_name: str
    play_store_url: Optional[str]
    closed_testing_url: Optional[str]
    version_name: Optional[str]
    version_code: Optional[int]
    testing_track: str
    description: Optional[str]
    icon_path: Optional[str]
    developer_notes: Optional[str]
    test_instructions: Optional[str]
    play_store_url_valid: bool
    play_store_metadata_json: Optional[Dict[str, Any]]
    created_at: datetime
    updated_at: datetime
    builds: List[ApplicationBuildResponse] = []
    projects: List[TestingProjectResponse] = []

    model_config = {"from_attributes": True}
