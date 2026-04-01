from __future__ import annotations

import logging
from collections import Counter
from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from firebase_admin import firestore, messaging

from notifications_server.config import DEFAULT_COURSE_BY_LANGUAGE, Settings, normalize_course_type, normalize_learning_language
from notifications_server.models import DeliveryResult, DeviceTokenRecord, DispatchOutcome, NotificationCard, NotificationState, UserProfile
from notifications_server.time_utils import compute_due_details, in_quiet_hours, parse_quiet_hours

logger = logging.getLogger(__name__)


class FcmNotificationSender:
    def send_batch(
        self,
        uid: str,
        tokens: list[DeviceTokenRecord],
        cards: list[NotificationCard],
        notification_log_id: str,
        course_type: str,
        learning_language: str,
        preview_count: int,
    ) -> list[DeliveryResult]:
        title = "Vocabulary reminder"
        preview_words = ", ".join(card.word for card in cards[:preview_count])
        body = f"{len(cards)} new words are ready"
        if preview_words:
            body = f"{body}: {preview_words}"

        payload = {
            "notificationLogId": notification_log_id,
            "uid": uid,
            "courseType": course_type,
            "learningLanguage": learning_language,
            "previewWords": preview_words,
        }

        results: list[DeliveryResult] = []
        for token in tokens:
            message = messaging.Message(
                token=token.token,
                notification=messaging.Notification(title=title, body=body),
                data=payload,
            )
            try:
                message_id = messaging.send(message)
                results.append(
                    DeliveryResult(
                        tokenId=token.token_id,
                        status="success",
                        messageId=message_id,
                    )
                )
            except Exception as exc:  # noqa: BLE001
                results.append(
                    DeliveryResult(
                        tokenId=token.token_id,
                        status="failed",
                        permanent=is_permanent_messaging_error(exc),
                        errorType=exc.__class__.__name__,
                        errorMessage=str(exc),
                    )
                )
        return results


def is_permanent_messaging_error(exc: Exception) -> bool:
    permanent_names = {"UnregisteredError", "SenderIdMismatchError", "InvalidArgumentError"}
    if exc.__class__.__name__ in permanent_names:
        return True

    message = str(exc).lower()
    permanent_signatures = (
        "requested entity was not found",
        "registration token is not a valid fcm registration token",
        "sender id mismatch",
        "not a valid fcm registration token",
    )
    return any(signature in message for signature in permanent_signatures)


class NotificationDispatchService:
    def __init__(self, repository, settings: Settings, sender: FcmNotificationSender):
        self._repository = repository
        self._settings = settings
        self._sender = sender
        self._course_cache: dict[str, tuple[datetime, list[NotificationCard]]] = {}

    def register_device(self, uid: str, token: str, platform: str | None, app_version: str | None) -> DeviceTokenRecord:
        return self._repository.upsert_device_token(uid=uid, token=token, platform=platform, app_version=app_version)

    def unregister_device(self, uid: str, token: str) -> str:
        return self._repository.disable_device_token(uid=uid, token=token)

    def dispatch_due_users(self) -> dict:
        summary = {
            "profilesScanned": 0,
            "sent": 0,
            "partial": 0,
            "skipped": 0,
            "failed": 0,
            "reasons": Counter(),
        }
        now_utc = datetime.now(timezone.utc)

        for profile in self._repository.iter_user_profiles(page_size=self._settings.dispatch_page_size):
            summary["profilesScanned"] += 1
            outcome = self._dispatch_profile(profile, now_utc)

            if outcome.status == "sent":
                summary["sent"] += 1
            elif outcome.status == "partial":
                summary["partial"] += 1
            elif outcome.status == "failed":
                summary["failed"] += 1
            else:
                summary["skipped"] += 1

            summary["reasons"][outcome.status] += 1
            if outcome.detail:
                summary["reasons"][outcome.detail] += 1

        summary["reasons"] = dict(summary["reasons"])
        return summary

    def _dispatch_profile(self, profile: UserProfile, now_utc: datetime) -> DispatchOutcome:
        uid = profile.uid
        if not uid:
            return DispatchOutcome(uid="unknown", status="invalid_config", detail="missing_uid")

        normalized_language = normalize_learning_language(profile.learningLanguage)
        if normalized_language is None:
            self._record_state_error(uid, "unknown", "invalid_learning_language")
            return DispatchOutcome(uid=uid, status="invalid_config", detail="invalid_learning_language")

        try:
            timezone_name = profile.timezone or ""
            user_tz = ZoneInfo(timezone_name)
        except ZoneInfoNotFoundError:
            self._record_state_error(uid, normalized_language, "invalid_timezone")
            return DispatchOutcome(uid=uid, status="invalid_config", detail="invalid_timezone")

        period_hours = profile.notificationPeriod or 1
        if period_hours not in {1, 2, 5}:
            self._record_state_error(uid, normalized_language, "invalid_notification_period")
            return DispatchOutcome(uid=uid, status="invalid_config", detail="invalid_notification_period")

        try:
            quiet_hours = parse_quiet_hours(profile.quietHoursStart, profile.quietHoursEnd)
        except ValueError:
            self._record_state_error(uid, normalized_language, "invalid_quiet_hours")
            return DispatchOutcome(uid=uid, status="invalid_config", detail="invalid_quiet_hours")

        course_type = self._resolve_course_type(profile, normalized_language)
        if course_type is None:
            self._record_state_error(uid, normalized_language, "missing_course")
            return DispatchOutcome(uid=uid, status="missing_course", detail="missing_course")

        course_path = self._settings.course_path_by_type.get(course_type)
        if not course_path:
            self._record_state_error(uid, course_type, "missing_course_path")
            return DispatchOutcome(uid=uid, status="missing_course", detail="missing_course_path")

        devices = self._repository.get_enabled_devices(uid)
        if not devices:
            return DispatchOutcome(uid=uid, status="missing_devices", detail="missing_enabled_devices")

        state = self._repository.get_notification_state(uid, course_type)
        now_local = now_utc.astimezone(user_tz)
        last_sent_local = state.lastSentAtUtc.astimezone(user_tz) if state.lastSentAtUtc else None
        is_due, _ = compute_due_details(now_local, last_sent_local, period_hours, quiet_hours)
        if not is_due:
            if in_quiet_hours(now_local, quiet_hours):
                return DispatchOutcome(uid=uid, status="quiet_hours", detail="quiet_hours")
            return DispatchOutcome(uid=uid, status="not_due", detail="period_not_elapsed")

        cards = self._get_course_cards(course_path, course_type)
        if not cards:
            self._record_state_error(uid, course_type, "empty_course")
            return DispatchOutcome(uid=uid, status="empty_course", detail="empty_course")

        batch_cards, next_index = select_next_cards(cards, state.nextIndex, self._settings.dispatch_batch_size)
        created_at = datetime.now(timezone.utc)
        log_payload = {
            "uid": uid,
            "coursePath": course_path,
            "courseType": course_type,
            "language": normalized_language,
            "cards": [card.model_dump(exclude_none=True) for card in batch_cards],
            "createdAt": created_at,
            "status": "pending",
            "deliveryResults": [],
        }
        log_id = self._repository.create_notification_log(log_payload)

        delivery_results = self._sender.send_batch(
            uid=uid,
            tokens=devices,
            cards=batch_cards,
            notification_log_id=log_id,
            course_type=course_type,
            learning_language=normalized_language,
            preview_count=self._settings.notification_preview_count,
        )

        success_count = sum(result.status == "success" for result in delivery_results)
        failure_count = len(delivery_results) - success_count
        status = "failed"
        if success_count and failure_count:
            status = "partial"
        elif success_count:
            status = "sent"

        self._repository.update_notification_log(
            log_id,
            {
                "sentAtUtc": datetime.now(timezone.utc),
                "status": status,
                "deliveryResults": [result.model_dump(exclude_none=True) for result in delivery_results],
            },
        )

        for result in delivery_results:
            if result.status == "success":
                self._repository.mark_device_success(uid, result.tokenId)
            else:
                self._repository.mark_device_failure(uid, result.tokenId, permanent=result.permanent)

        state_payload = {
            "coursePath": course_path,
            "updatedAt": datetime.now(timezone.utc),
        }
        if success_count:
            state_payload.update(
                {
                    "nextIndex": next_index,
                    "lastSentAtUtc": datetime.now(timezone.utc),
                    "lastNotificationLogId": log_id,
                    "lastError": firestore.DELETE_FIELD,
                }
            )
        else:
            state_payload["lastError"] = "delivery_failed"
        self._repository.update_notification_state(uid, course_type, state_payload)

        return DispatchOutcome(uid=uid, status=status, detail=None if success_count else "delivery_failed", notificationLogId=log_id)

    def _resolve_course_type(self, profile: UserProfile, normalized_language: str) -> str | None:
        recent_course_by_language = profile.recentCourseByLanguage or {}
        candidates = [
            recent_course_by_language.get(profile.learningLanguage or ""),
            recent_course_by_language.get(normalized_language),
            profile.recentCourse,
            DEFAULT_COURSE_BY_LANGUAGE.get(normalized_language),
        ]
        for candidate in candidates:
            normalized_course = normalize_course_type(candidate)
            if normalized_course is not None:
                return normalized_course
        return None

    def _get_course_cards(self, course_path: str, course_type: str) -> list[NotificationCard]:
        cached = self._course_cache.get(course_path)
        now = datetime.now(timezone.utc)
        if cached is not None:
            cached_at, cards = cached
            age_seconds = (now - cached_at).total_seconds()
            if age_seconds <= self._settings.course_cache_ttl_seconds:
                return cards

        cards = self._repository.fetch_course_cards(
            course_path,
            self._settings.course_items_subcollection,
            course_type,
        )
        self._course_cache[course_path] = (now, cards)
        return cards

    def _record_state_error(self, uid: str, course_key: str, error_code: str) -> None:
        self._repository.update_notification_state(
            uid,
            course_key,
            {
                "updatedAt": datetime.now(timezone.utc),
                "lastError": error_code,
            },
        )
        logger.warning("Skipping user notification dispatch", extra={"uid": uid, "reason": error_code})


def select_next_cards(cards: list[NotificationCard], start_index: int, batch_size: int) -> tuple[list[NotificationCard], int]:
    if not cards:
        return [], 0

    normalized_start = start_index % len(cards)
    max_items = min(batch_size, len(cards))
    selected = [cards[(normalized_start + offset) % len(cards)] for offset in range(max_items)]
    next_index = (normalized_start + max_items) % len(cards)
    return selected, next_index
