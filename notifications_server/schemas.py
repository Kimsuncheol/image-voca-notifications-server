from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class DeviceRegistrationRequest(BaseModel):
    uid: str = Field(min_length=1)
    fcmToken: str = Field(min_length=10)
    platform: str | None = None
    appVersion: str | None = None


class DeviceRegistrationResponse(BaseModel):
    status: str
    uid: str
    tokenId: str
    enabled: bool


class DeviceUnregisterRequest(BaseModel):
    uid: str = Field(min_length=1)
    fcmToken: str = Field(min_length=10)


class DispatchResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    status: str = "ok"
    profilesScanned: int = 0
    sent: int = 0
    partial: int = 0
    skipped: int = 0
    failed: int = 0
    reasons: dict[str, int] = Field(default_factory=dict)
