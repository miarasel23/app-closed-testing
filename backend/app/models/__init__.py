"""Export all SQLAlchemy models so Alembic and metadata.create_all discover them."""

from app.models.application import Application, ApplicationBuild, TestingProject
from app.models.campaign import (
    CampaignInvitation,
    TesterFeedback,
    TesterParticipation,
    TestingCampaign,
)
from app.models.platform import (
    AuditLog,
    Notification,
    Payment,
    Subscription,
    SystemSetting,
)
from app.models.testing import (
    BugReport,
    TestDevice,
    TestExecution,
    TestJob,
    TestResult,
    TestScenario,
    TestScreenshot,
    TestStep,
)
from app.models.user import (
    DeveloperProfile,
    Permission,
    Role,
    TesterProfile,
    User,
    UserRole,
    role_permissions,
)

__all__ = [
    "User",
    "Role",
    "Permission",
    "UserRole",
    "role_permissions",
    "DeveloperProfile",
    "TesterProfile",
    "Application",
    "ApplicationBuild",
    "TestingProject",
    "TestingCampaign",
    "CampaignInvitation",
    "TesterParticipation",
    "TesterFeedback",
    "TestScenario",
    "TestStep",
    "TestDevice",
    "TestJob",
    "TestExecution",
    "TestResult",
    "TestScreenshot",
    "BugReport",
    "Notification",
    "Subscription",
    "Payment",
    "SystemSetting",
    "AuditLog",
]
