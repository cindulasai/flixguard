"""Pure scheduling policy for FlixGuard.

This module has no ADB or SQLite dependency so quota semantics are easy to test.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time
from typing import Optional


@dataclass(frozen=True)
class Slot:
    name: str
    start: str  # HH:MM
    end: str    # HH:MM
    quota_seconds: float

    @property
    def start_time(self) -> time:
        return _parse_hhmm(self.start)

    @property
    def end_time(self) -> time:
        return _parse_hhmm(self.end)


@dataclass(frozen=True)
class DailySchedule:
    reset_time: str
    hard_stop_time: str
    slots: list[Slot]
    carry_forward: bool = True

    @property
    def reset_clock(self) -> time:
        return _parse_hhmm(self.reset_time)

    @property
    def hard_stop_clock(self) -> time:
        return _parse_hhmm(self.hard_stop_time)


@dataclass(frozen=True)
class PolicyState:
    used_seconds: float


@dataclass(frozen=True)
class PolicyDecision:
    allowed: bool
    reason: str
    earned_seconds: float
    used_seconds: float
    available_seconds: float
    active_slot: Optional[Slot]


def _parse_hhmm(value: str) -> time:
    hour, minute = value.split(":", 1)
    return time(int(hour), int(minute))


def _in_slot(now_t: time, slot: Slot) -> bool:
    # Same-day slots only. Overnight slots are deliberately unsupported for safety.
    return slot.start_time <= now_t < slot.end_time


def _slot_has_started(now_t: time, slot: Slot) -> bool:
    return now_t >= slot.start_time


def _active_slot(schedule: DailySchedule, now_t: time) -> Slot | None:
    for slot in schedule.slots:
        if _in_slot(now_t, slot):
            return slot
    return None


def _earned_quota(schedule: DailySchedule, now_t: time) -> float:
    if not schedule.carry_forward:
        slot = _active_slot(schedule, now_t)
        return float(slot.quota_seconds) if slot else 0.0
    return float(sum(slot.quota_seconds for slot in schedule.slots if _slot_has_started(now_t, slot)))


def service_date(now: datetime, reset_time: str) -> str:
    """Return the quota service date.

    A day starts at reset_time. For the default 06:00 reset, 05:59 belongs to the
    previous service day, and 06:00 starts a fresh day.
    """
    reset = _parse_hhmm(reset_time)
    current = now.date()
    if now.time() < reset:
        current = current.fromordinal(current.toordinal() - 1)
    return current.isoformat()


def evaluate_policy(schedule: DailySchedule, state: PolicyState, now: datetime, *, netflix_active: bool) -> PolicyDecision:
    """Decide whether Netflix should be allowed at this moment.

    Netflix is allowed only inside an active slot, before hard stop, and while
    earned quota exceeds used quota. Non-Netflix foreground state is always
    allowed because there is nothing for FlixGuard to block.
    """
    now_t = now.time()
    active = _active_slot(schedule, now_t)
    earned = _earned_quota(schedule, now_t)
    used = float(state.used_seconds)
    available = max(0.0, earned - used)

    if not netflix_active:
        return PolicyDecision(True, "netflix_not_active", earned, used, available, active)

    if now_t >= schedule.hard_stop_clock:
        return PolicyDecision(False, "hard_stop", earned, used, available, active)

    if active is None:
        return PolicyDecision(False, "outside_allowed_window", earned, used, available, active)

    if available <= 0:
        return PolicyDecision(False, "quota_exhausted", earned, used, 0.0, active)

    return PolicyDecision(True, "allowed", earned, used, available, active)
