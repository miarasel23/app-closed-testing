"""Application, ApplicationBuild, and TestingProject models."""

from typing import List, Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, SoftDeleteMixin, TimestampMixin


class Application(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "applications"
    __table_args__ = (
        UniqueConstraint("owner_id", "package_name", name="uq_owner_package"),
        Index("ix_applications_package_name", "package_name"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    app_name: Mapped[str] = mapped_column(String(160), nullable=False)
    package_name: Mapped[str] = mapped_column(String(200), nullable=False)
    play_store_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    closed_testing_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    version_name: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    version_code: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    testing_track: Mapped[str] = mapped_column(String(40), default="closed", nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    icon_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    developer_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    test_instructions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    test_credentials_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    play_store_metadata_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    play_store_url_valid: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    builds: Mapped[List["ApplicationBuild"]] = relationship(
        "ApplicationBuild", back_populates="application", cascade="all, delete-orphan"
    )
    projects: Mapped[List["TestingProject"]] = relationship(
        "TestingProject", back_populates="application", cascade="all, delete-orphan"
    )


class ApplicationBuild(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "application_builds"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    application_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_type: Mapped[str] = mapped_column(String(10), nullable=False)  # apk or aab
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    extracted_package_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    extracted_version_name: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    extracted_version_code: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    min_sdk_version: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    target_sdk_version: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    package_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    permissions_json: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    validation_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    application: Mapped["Application"] = relationship("Application", back_populates="builds")


class TestingProject(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "testing_projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    application_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True
    )
    owner_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="active", nullable=False, index=True)

    application: Mapped["Application"] = relationship("Application", back_populates="projects")
