from __future__ import annotations

import re
from functools import lru_cache
from typing import Literal

from pydantic import Field, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

COURSE_TYPE_ALIASES = {
    "CSAT": "CSAT",
    "IELTS": "IELTS",
    "OPIC": "OPIC",
    "OPIC_": "OPIC",
    "TOEFL": "TOEFL",
    "TOEIC": "TOEIC",
    "TOEIC_SPEAKING": "TOEIC_SPEAKING",
    "COLLOCATION": "COLLOCATION",
    "COLLOCATIONS": "COLLOCATION",
    "TOEFL_IELTS": "TOEFL_IELTS",
    "JLPT_N1": "JLPT_N1",
    "JLPT_N2": "JLPT_N2",
    "JLPT_N3": "JLPT_N3",
    "JLPT_N4": "JLPT_N4",
    "JLPT_N5": "JLPT_N5",
}

DEFAULT_COURSE_BY_LANGUAGE = {
    "ENGLISH": "CSAT",
    "JAPANESE": "JLPT_N5",
}

LANGUAGE_ALIASES = {
    "ENGLISH": "ENGLISH",
    "EN": "ENGLISH",
    "JAPANESE": "JAPANESE",
    "JP": "JAPANESE",
    "JA": "JAPANESE",
}


def normalize_course_type(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = re.sub(r"[^A-Za-z0-9]+", "_", value).strip("_").upper()
    return COURSE_TYPE_ALIASES.get(normalized)


def normalize_learning_language(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = re.sub(r"[^A-Za-z0-9]+", "_", value).strip("_").upper()
    return LANGUAGE_ALIASES.get(normalized)


def normalize_firestore_document_path(value: str) -> str:
    normalized = value.strip().strip("/")
    if not normalized:
        raise ValueError("Firestore document path cannot be empty.")
    if len(normalized.split("/")) % 2 != 0:
        raise ValueError("Firestore course path must point to a document, not a collection.")
    return normalized


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    app_name: str = "image-voca-notifications-server"
    environment: Literal["development", "staging", "production"] = "development"
    users_collection: str = "users"
    notification_logs_collection: str = "notification_logs"
    course_items_subcollection: str = "words"
    dispatch_page_size: int = Field(default=100, ge=1, le=500)
    dispatch_batch_size: int = Field(default=5, ge=1, le=20)
    course_cache_ttl_seconds: int = Field(default=300, ge=60, le=3600)
    notification_preview_count: int = Field(default=2, ge=1, le=5)
    firebase_credentials_path: str | None = None
    scheduler_audience: str | None = None
    scheduler_service_account_email: str | None = None
    internal_dispatch_token: str | None = None

    public_course_path_csat: str
    public_course_path_ielts: str
    public_course_path_opic: str
    public_course_path_toefl: str
    public_course_path_toeic: str
    public_course_path_toeic_speaking: str
    public_course_path_collocation: str
    public_course_path_toefl_ielts: str
    public_course_path_jlpt_n1: str
    public_course_path_jlpt_n2: str
    public_course_path_jlpt_n3: str
    public_course_path_jlpt_n4: str
    public_course_path_jlpt_n5: str

    @field_validator(
        "public_course_path_csat",
        "public_course_path_ielts",
        "public_course_path_opic",
        "public_course_path_toefl",
        "public_course_path_toeic",
        "public_course_path_toeic_speaking",
        "public_course_path_collocation",
        "public_course_path_toefl_ielts",
        "public_course_path_jlpt_n1",
        "public_course_path_jlpt_n2",
        "public_course_path_jlpt_n3",
        "public_course_path_jlpt_n4",
        "public_course_path_jlpt_n5",
    )
    @classmethod
    def validate_course_path(cls, value: str) -> str:
        return normalize_firestore_document_path(value)

    @property
    def course_path_by_type(self) -> dict[str, str]:
        return {
            "CSAT": self.public_course_path_csat,
            "IELTS": self.public_course_path_ielts,
            "OPIC": self.public_course_path_opic,
            "TOEFL": self.public_course_path_toefl,
            "TOEIC": self.public_course_path_toeic,
            "TOEIC_SPEAKING": self.public_course_path_toeic_speaking,
            "COLLOCATION": self.public_course_path_collocation,
            "TOEFL_IELTS": self.public_course_path_toefl_ielts,
            "JLPT_N1": self.public_course_path_jlpt_n1,
            "JLPT_N2": self.public_course_path_jlpt_n2,
            "JLPT_N3": self.public_course_path_jlpt_n3,
            "JLPT_N4": self.public_course_path_jlpt_n4,
            "JLPT_N5": self.public_course_path_jlpt_n5,
        }


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as exc:
        raise RuntimeError(f"Invalid application configuration: {exc}") from exc
