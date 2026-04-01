from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from notifications_server.time_utils import compute_due_details, parse_quiet_hours


def test_due_immediately_without_last_sent():
    now = datetime(2026, 4, 1, 9, 0, tzinfo=ZoneInfo("Asia/Seoul"))
    is_due, due_at = compute_due_details(now, None, 1, None)
    assert is_due is True
    assert due_at == now


def test_quiet_hours_same_day_defers_until_end():
    quiet_hours = parse_quiet_hours("22:00", "23:00")
    now = datetime(2026, 4, 1, 22, 15, tzinfo=ZoneInfo("Asia/Seoul"))
    is_due, due_at = compute_due_details(now, None, 1, quiet_hours)
    assert is_due is False
    assert due_at.hour == 23
    assert due_at.minute == 0


def test_quiet_hours_overnight_defers_until_next_morning():
    quiet_hours = parse_quiet_hours("22:00", "08:00")
    now = datetime(2026, 4, 1, 23, 30, tzinfo=ZoneInfo("Asia/Seoul"))
    is_due, due_at = compute_due_details(now, None, 1, quiet_hours)
    assert is_due is False
    assert due_at.day == 2
    assert due_at.hour == 8
    assert due_at.minute == 0


def test_period_must_elapse_before_due():
    quiet_hours = parse_quiet_hours("22:00", "08:00")
    last_sent = datetime(2026, 4, 1, 9, 0, tzinfo=ZoneInfo("Asia/Seoul"))
    now = datetime(2026, 4, 1, 10, 30, tzinfo=ZoneInfo("Asia/Seoul"))
    is_due, _ = compute_due_details(now, last_sent, 2, quiet_hours)
    assert is_due is False


def test_due_after_quiet_hours_end_when_period_elapsed_inside_quiet_window():
    quiet_hours = parse_quiet_hours("22:00", "08:00")
    last_sent = datetime(2026, 4, 1, 21, 0, tzinfo=ZoneInfo("Asia/Seoul"))
    now = datetime(2026, 4, 2, 8, 5, tzinfo=ZoneInfo("Asia/Seoul"))
    is_due, due_at = compute_due_details(now, last_sent, 2, quiet_hours)
    assert is_due is True
    assert due_at.hour == 8
    assert due_at.minute == 0
