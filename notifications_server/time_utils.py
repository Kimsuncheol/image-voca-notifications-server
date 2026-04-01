from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time, timedelta


@dataclass(frozen=True)
class QuietHours:
    start: time
    end: time

    @property
    def spans_midnight(self) -> bool:
        return self.start >= self.end


def parse_hhmm(value: str) -> time:
    try:
        hour_text, minute_text = value.split(":", maxsplit=1)
        hour = int(hour_text)
        minute = int(minute_text)
    except (AttributeError, ValueError) as exc:
        raise ValueError(f"Invalid HH:MM time value: {value!r}") from exc

    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError(f"Invalid HH:MM time value: {value!r}")
    return time(hour=hour, minute=minute)


def parse_quiet_hours(start: str | None, end: str | None) -> QuietHours | None:
    if start is None and end is None:
        return None
    if not start or not end:
        raise ValueError("Both quiet hour boundaries must be provided together.")

    quiet_hours = QuietHours(start=parse_hhmm(start), end=parse_hhmm(end))
    if quiet_hours.start == quiet_hours.end:
        raise ValueError("Quiet hours start and end must differ.")
    return quiet_hours


def quiet_window_for(local_dt: datetime, quiet_hours: QuietHours) -> tuple[datetime, datetime] | None:
    current_time = local_dt.timetz().replace(tzinfo=None)

    if not quiet_hours.spans_midnight:
        if quiet_hours.start <= current_time < quiet_hours.end:
            start_dt = local_dt.replace(
                hour=quiet_hours.start.hour,
                minute=quiet_hours.start.minute,
                second=0,
                microsecond=0,
            )
            end_dt = local_dt.replace(
                hour=quiet_hours.end.hour,
                minute=quiet_hours.end.minute,
                second=0,
                microsecond=0,
            )
            return start_dt, end_dt
        return None

    if current_time >= quiet_hours.start:
        start_dt = local_dt.replace(
            hour=quiet_hours.start.hour,
            minute=quiet_hours.start.minute,
            second=0,
            microsecond=0,
        )
        end_dt = (start_dt + timedelta(days=1)).replace(
            hour=quiet_hours.end.hour,
            minute=quiet_hours.end.minute,
            second=0,
            microsecond=0,
        )
        return start_dt, end_dt

    if current_time < quiet_hours.end:
        end_dt = local_dt.replace(
            hour=quiet_hours.end.hour,
            minute=quiet_hours.end.minute,
            second=0,
            microsecond=0,
        )
        start_dt = (end_dt - timedelta(days=1)).replace(
            hour=quiet_hours.start.hour,
            minute=quiet_hours.start.minute,
            second=0,
            microsecond=0,
        )
        return start_dt, end_dt

    return None


def in_quiet_hours(local_dt: datetime, quiet_hours: QuietHours | None) -> bool:
    if quiet_hours is None:
        return False
    return quiet_window_for(local_dt, quiet_hours) is not None


def adjust_out_of_quiet_hours(local_dt: datetime, quiet_hours: QuietHours | None) -> datetime:
    if quiet_hours is None:
        return local_dt

    window = quiet_window_for(local_dt, quiet_hours)
    if window is None:
        return local_dt
    return window[1]


def compute_due_details(
    now_local: datetime,
    last_sent_local: datetime | None,
    period_hours: int,
    quiet_hours: QuietHours | None,
) -> tuple[bool, datetime]:
    base_due = now_local if last_sent_local is None else last_sent_local + timedelta(hours=period_hours)
    candidate_due = adjust_out_of_quiet_hours(base_due, quiet_hours)

    if quiet_hours is not None:
        current_window = quiet_window_for(now_local, quiet_hours)
        if current_window is not None:
            return False, max(candidate_due, current_window[1])

    return now_local >= candidate_due, candidate_due
