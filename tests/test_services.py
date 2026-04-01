from __future__ import annotations

from notifications_server.config import Settings
from notifications_server.models import DeliveryResult, DeviceTokenRecord, NotificationCard, NotificationState, UserProfile
from notifications_server.services import NotificationDispatchService, select_next_cards


class FakeRepository:
    def __init__(self):
        self.devices: dict[str, list[DeviceTokenRecord]] = {}
        self.states: dict[tuple[str, str], NotificationState] = {}
        self.course_cards: dict[str, list[NotificationCard]] = {}
        self.logs: dict[str, dict] = {}
        self.updated_states: list[tuple[str, str, dict]] = []
        self.user_profiles: list[UserProfile] = []
        self.successes: list[tuple[str, str]] = []
        self.failures: list[tuple[str, str, bool]] = []
        self.created_log_id = 0

    def upsert_device_token(self, uid, token, platform, app_version):
        record = DeviceTokenRecord(token_id=f"token-{len(self.devices.get(uid, []))}", token=token, enabled=True)
        self.devices.setdefault(uid, []).append(record)
        return record

    def disable_device_token(self, uid, token):
        return "disabled-token"

    def mark_device_failure(self, uid, token_id, permanent):
        self.failures.append((uid, token_id, permanent))

    def mark_device_success(self, uid, token_id):
        self.successes.append((uid, token_id))

    def get_enabled_devices(self, uid):
        return self.devices.get(uid, [])

    def get_notification_state(self, uid, course_key):
        return self.states.get((uid, course_key), NotificationState())

    def update_notification_state(self, uid, course_key, payload):
        self.updated_states.append((uid, course_key, payload))
        state = self.states.get((uid, course_key), NotificationState())
        merged = state.model_dump(exclude_none=True)
        merged.update(payload)
        if not isinstance(merged.get("lastError"), str):
            merged.pop("lastError", None)
        self.states[(uid, course_key)] = NotificationState.model_validate(merged)

    def create_notification_log(self, payload):
        self.created_log_id += 1
        log_id = f"log-{self.created_log_id}"
        self.logs[log_id] = dict(payload)
        return log_id

    def update_notification_log(self, log_id, payload):
        self.logs.setdefault(log_id, {}).update(payload)

    def fetch_course_cards(self, course_path, subcollection_name, course_type):
        return self.course_cards.get(course_path, [])

    def iter_user_profiles(self, page_size):
        return iter(self.user_profiles)


class FakeSender:
    def __init__(self, results):
        self.results = results
        self.calls = []

    def send_batch(self, **kwargs):
        self.calls.append(kwargs)
        return self.results


def build_settings() -> Settings:
    return Settings.model_validate(
        {
            "public_course_path_csat": "voca/a/course/csat",
            "public_course_path_ielts": "voca/a/course/ielts",
            "public_course_path_opic": "voca/a/course/opic",
            "public_course_path_toefl": "voca/a/course/toefl",
            "public_course_path_toeic": "voca/a/course/toeic",
            "public_course_path_toeic_speaking": "voca/a/course/toeicspeaking",
            "public_course_path_collocation": "voca/a/course/collocation",
            "public_course_path_toefl_ielts": "voca/a/course/toeflielts",
            "public_course_path_jlpt_n1": "voca/a/jlpt/n1",
            "public_course_path_jlpt_n2": "voca/a/jlpt/n2",
            "public_course_path_jlpt_n3": "voca/a/jlpt/n3",
            "public_course_path_jlpt_n4": "voca/a/jlpt/n4",
            "public_course_path_jlpt_n5": "voca/a/jlpt/n5",
            "internal_dispatch_token": "test-token",
        }
    )


def test_select_next_cards_wraps_after_course_end():
    cards = [
        NotificationCard(id="1", word="alpha", meaning="a", example="a", course="CSAT"),
        NotificationCard(id="2", word="beta", meaning="b", example="b", course="CSAT"),
        NotificationCard(id="3", word="gamma", meaning="c", example="c", course="CSAT"),
    ]
    selected, next_index = select_next_cards(cards, start_index=2, batch_size=5)
    assert [card.id for card in selected] == ["3", "1", "2"]
    assert next_index == 2


def test_dispatch_uses_recent_course_by_language_and_updates_state():
    repository = FakeRepository()
    repository.devices["user-1"] = [DeviceTokenRecord(token_id="token-1", token="abc" * 50)]
    repository.course_cards["voca/a/course/toeic"] = [
        NotificationCard(id="1", word="apple", meaning="사과", example="I ate an apple", course="TOEIC"),
        NotificationCard(id="2", word="banana", meaning="바나나", example="I ate a banana", course="TOEIC"),
        NotificationCard(id="3", word="pear", meaning="배", example="I ate a pear", course="TOEIC"),
    ]
    repository.user_profiles = [
        UserProfile(
            uid="user-1",
            learningLanguage="english",
            recentCourseByLanguage={"ENGLISH": "TOEIC"},
            timezone="Asia/Seoul",
            notificationPeriod=1,
        )
    ]
    sender = FakeSender([DeliveryResult(tokenId="token-1", status="success", messageId="msg-1")])
    service = NotificationDispatchService(repository=repository, settings=build_settings(), sender=sender)

    result = service.dispatch_due_users()

    assert result["sent"] == 1
    assert sender.calls[0]["course_type"] == "TOEIC"
    state = repository.states[("user-1", "TOEIC")]
    assert state.lastNotificationLogId == "log-1"
    assert state.nextIndex == 0


def test_dispatch_marks_permanent_failures_without_advancing_state():
    repository = FakeRepository()
    repository.devices["user-1"] = [DeviceTokenRecord(token_id="token-1", token="abc" * 50)]
    repository.course_cards["voca/a/course/csat"] = [
        NotificationCard(id="1", word="apple", meaning="사과", example="I ate an apple", course="CSAT"),
    ]
    repository.user_profiles = [
        UserProfile(
            uid="user-1",
            learningLanguage="english",
            timezone="Asia/Seoul",
            notificationPeriod=1,
        )
    ]
    sender = FakeSender(
        [DeliveryResult(tokenId="token-1", status="failed", permanent=True, errorType="UnregisteredError")]
    )
    service = NotificationDispatchService(repository=repository, settings=build_settings(), sender=sender)

    result = service.dispatch_due_users()

    assert result["failed"] == 1
    assert repository.failures == [("user-1", "token-1", True)]
    state = repository.states[("user-1", "CSAT")]
    assert state.lastNotificationLogId is None
    assert state.lastError == "delivery_failed"


def test_register_and_unregister_device_delegate_to_repository():
    repository = FakeRepository()
    service = NotificationDispatchService(repository=repository, settings=build_settings(), sender=FakeSender([]))

    registered = service.register_device("user-1", "abc" * 50, "ios", "1.0.0")
    unregistered = service.unregister_device("user-1", "abc" * 50)

    assert registered.enabled is True
    assert unregistered == "disabled-token"
