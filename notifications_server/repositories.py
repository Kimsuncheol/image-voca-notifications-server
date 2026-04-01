from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Iterable

from firebase_admin import firestore

from notifications_server.config import Settings
from notifications_server.models import DeviceTokenRecord, NotificationCard, NotificationState, UserProfile


class FirestoreRepository:
    def __init__(self, db, settings: Settings):
        self._db = db
        self._settings = settings

    def iter_user_profiles(self, page_size: int) -> Iterable[UserProfile]:
        last_snapshot = None
        collection = self._db.collection(self._settings.users_collection)

        while True:
            query = collection.order_by(firestore.FieldPath.document_id()).limit(page_size)
            if last_snapshot is not None:
                query = query.start_after(last_snapshot)

            batch = list(query.stream())
            if not batch:
                return

            for snapshot in batch:
                data = snapshot.to_dict() or {}
                data.setdefault("uid", snapshot.id)
                yield UserProfile.model_validate(data)

            last_snapshot = batch[-1]

    def upsert_device_token(self, uid: str, token: str, platform: str | None, app_version: str | None) -> DeviceTokenRecord:
        now = datetime.now(timezone.utc)
        token_id = self._hash_token(token)
        ref = self._device_ref(uid, token_id)
        snapshot = ref.get()
        payload = {
            "token": token,
            "platform": platform,
            "appVersion": app_version,
            "enabled": True,
            "updatedAt": now,
            "failureCount": 0,
        }

        if snapshot.exists:
            ref.set(payload, merge=True)
        else:
            payload["createdAt"] = now
            ref.set(payload, merge=True)

        return DeviceTokenRecord(
            token_id=token_id,
            token=token,
            platform=platform,
            app_version=app_version,
            enabled=True,
            updated_at=now,
        )

    def disable_device_token(self, uid: str, token: str) -> str:
        now = datetime.now(timezone.utc)
        token_id = self._hash_token(token)
        ref = self._device_ref(uid, token_id)
        ref.set({"enabled": False, "updatedAt": now}, merge=True)
        return token_id

    def mark_device_failure(self, uid: str, token_id: str, permanent: bool) -> None:
        now = datetime.now(timezone.utc)
        updates = {
            "lastFailureAt": now,
            "updatedAt": now,
            "failureCount": firestore.Increment(1),
        }
        if permanent:
            updates["enabled"] = False
        self._device_ref(uid, token_id).set(updates, merge=True)

    def mark_device_success(self, uid: str, token_id: str) -> None:
        now = datetime.now(timezone.utc)
        self._device_ref(uid, token_id).set(
            {
                "lastSuccessAt": now,
                "updatedAt": now,
                "failureCount": 0,
                "enabled": True,
            },
            merge=True,
        )

    def get_enabled_devices(self, uid: str) -> list[DeviceTokenRecord]:
        docs = (
            self._db.collection(self._settings.users_collection)
            .document(uid)
            .collection("devices")
            .where("enabled", "==", True)
            .stream()
        )

        devices: list[DeviceTokenRecord] = []
        for snapshot in docs:
            data = snapshot.to_dict() or {}
            token = data.get("token")
            if not token:
                continue
            devices.append(
                DeviceTokenRecord(
                    token_id=snapshot.id,
                    token=token,
                    platform=data.get("platform"),
                    app_version=data.get("appVersion"),
                    enabled=bool(data.get("enabled", True)),
                    created_at=data.get("createdAt"),
                    updated_at=data.get("updatedAt"),
                    last_success_at=data.get("lastSuccessAt"),
                    last_failure_at=data.get("lastFailureAt"),
                    failure_count=int(data.get("failureCount", 0)),
                )
            )
        return devices

    def get_notification_state(self, uid: str, course_key: str) -> NotificationState:
        snapshot = self._state_ref(uid, course_key).get()
        if not snapshot.exists:
            return NotificationState()
        data = snapshot.to_dict() or {}
        return NotificationState.model_validate(data)

    def update_notification_state(self, uid: str, course_key: str, payload: dict) -> None:
        self._state_ref(uid, course_key).set(payload, merge=True)

    def create_notification_log(self, payload: dict) -> str:
        ref = self._db.collection(self._settings.notification_logs_collection).document()
        ref.set(payload)
        return ref.id

    def update_notification_log(self, log_id: str, payload: dict) -> None:
        self._db.collection(self._settings.notification_logs_collection).document(log_id).set(payload, merge=True)

    def fetch_course_cards(self, course_path: str, subcollection_name: str, course_type: str) -> list[NotificationCard]:
        docs = list(self._db.document(course_path).collection(subcollection_name).stream())
        normalized_cards: list[NotificationCard] = []
        for snapshot in sorted(docs, key=lambda item: item.id):
            data = snapshot.to_dict() or {}
            card = self._normalize_card(snapshot.id, data, course_type)
            if card is not None:
                normalized_cards.append(card)
        return normalized_cards

    def _normalize_card(self, document_id: str, data: dict, course_type: str) -> NotificationCard | None:
        course = data.get("course") or data.get("courseType") or data.get("type") or ""
        course_upper = str(course).upper()

        if course_upper == "COLLOCATION" or data.get("type") == "collocation" or "collocation" in data:
            collocation = data.get("collocation") or data.get("word")
            meaning = data.get("meaning")
            example = data.get("example")
            if not collocation or not meaning or not example:
                return None
            return NotificationCard(
                id=document_id,
                word=collocation,
                meaning=meaning,
                explanation=data.get("explanation"),
                example=example,
                translation=data.get("translation"),
                imageUrl=data.get("imageUrl"),
                course="COLLOCATION",
            )

        word = data.get("word")
        meaning = data.get("meaning")
        example = data.get("example")
        inferred_course_type = data.get("course") or data.get("courseType") or course_type
        if not word or not meaning or not example or not inferred_course_type:
            return None

        return NotificationCard(
            id=document_id,
            word=word,
            meaning=meaning,
            example=example,
            course=str(inferred_course_type),
            translation=data.get("translation"),
            pronunciation=data.get("pronunciation"),
            pronunciationRoman=data.get("pronunciationRoman"),
            exampleRoman=data.get("exampleRoman"),
            imageUrl=data.get("imageUrl"),
            partOfSpeech=data.get("partOfSpeech"),
            synonyms=list(data.get("synonyms") or []),
            antonyms=list(data.get("antonyms") or []),
            relatedWords=list(data.get("relatedWords") or []),
            wordForms=dict(data.get("wordForms") or {}),
        )

    def _device_ref(self, uid: str, token_id: str):
        return self._db.collection(self._settings.users_collection).document(uid).collection("devices").document(token_id)

    def _state_ref(self, uid: str, course_key: str):
        return (
            self._db.collection(self._settings.users_collection)
            .document(uid)
            .collection("notification_state")
            .document(course_key)
        )

    @staticmethod
    def _hash_token(token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()
