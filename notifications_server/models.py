from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class UserProfile(BaseModel):
    model_config = ConfigDict(extra="ignore")

    uid: str | None = None
    learningLanguage: str | None = None
    recentCourse: str | None = None
    recentCourseByLanguage: dict[str, str] = Field(default_factory=dict)
    timezone: str | None = None
    notificationPeriod: int | None = None
    quietHoursStart: str | None = None
    quietHoursEnd: str | None = None


class NotificationCard(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    word: str
    meaning: str
    example: str
    course: str
    translation: str | None = None
    pronunciation: str | None = None
    pronunciationRoman: str | None = None
    exampleRoman: str | None = None
    imageUrl: str | None = None
    partOfSpeech: str | None = None
    synonyms: list[str] = Field(default_factory=list)
    antonyms: list[str] = Field(default_factory=list)
    relatedWords: list[str] = Field(default_factory=list)
    wordForms: dict[str, Any] = Field(default_factory=dict)
    explanation: str | None = None


class DeviceTokenRecord(BaseModel):
    model_config = ConfigDict(extra="ignore")

    token_id: str
    token: str
    platform: str | None = None
    app_version: str | None = None
    enabled: bool = True
    created_at: datetime | None = None
    updated_at: datetime | None = None
    last_success_at: datetime | None = None
    last_failure_at: datetime | None = None
    failure_count: int = 0


class NotificationState(BaseModel):
    model_config = ConfigDict(extra="ignore")

    coursePath: str | None = None
    nextIndex: int = 0
    lastSentAtUtc: datetime | None = None
    lastNotificationLogId: str | None = None
    lastError: str | None = None
    updatedAt: datetime | None = None


class DeliveryResult(BaseModel):
    tokenId: str
    status: Literal["success", "failed"]
    permanent: bool = False
    messageId: str | None = None
    errorType: str | None = None
    errorMessage: str | None = None


class DispatchOutcome(BaseModel):
    uid: str
    status: Literal[
        "sent",
        "partial",
        "not_due",
        "quiet_hours",
        "invalid_config",
        "missing_devices",
        "missing_course",
        "empty_course",
        "failed",
    ]
    detail: str | None = None
    notificationLogId: str | None = None
