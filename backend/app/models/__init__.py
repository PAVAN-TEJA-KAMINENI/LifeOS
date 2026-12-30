"""Import domain mappings for SQLAlchemy metadata registration."""

from app.models.auth import OAuthAccount, OAuthState, UserSession
from app.models.base import Base
from app.models.documents import (
    Document,
    DocumentFile,
    ExtractedField,
    ExtractionRun,
    User,
    UserSettings,
)
from app.models.obligations import (
    Action,
    ActionDependency,
    Asset,
    AssetDocument,
    Obligation,
    ObligationDocument,
    ObligationSchedule,
    ObligationSuggestion,
)
from app.models.operations import (
    AuditLog,
    BackgroundJob,
    Evidence,
    Notification,
    NotificationAttempt,
    Reminder,
    Verification,
)

__all__ = [
    "Base",
    "User",
    "UserSettings",
    "OAuthAccount",
    "UserSession",
    "OAuthState",
    "Document",
    "DocumentFile",
    "ExtractionRun",
    "ExtractedField",
    "Asset",
    "AssetDocument",
    "Obligation",
    "ObligationDocument",
    "ObligationSchedule",
    "ObligationSuggestion",
    "Action",
    "ActionDependency",
    "Evidence",
    "Verification",
    "Reminder",
    "Notification",
    "NotificationAttempt",
    "BackgroundJob",
    "AuditLog",
]
