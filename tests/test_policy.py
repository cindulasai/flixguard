import datetime as dt

from flixguard.policy import DailySchedule, Slot, PolicyState, evaluate_policy


def t(h, m=0):
    return dt.datetime(2026, 6, 15, h, m, 0)


def default_schedule():
    return DailySchedule(
        reset_time="06:00",
        hard_stop_time="22:00",
        slots=[
            Slot(name="morning", start="06:00", end="10:00", quota_seconds=1800),
            Slot(name="afternoon", start="14:00", end="16:00", quota_seconds=1800),
            Slot(name="evening", start="19:00", end="22:00", quota_seconds=1800),
        ],
        carry_forward=True,
    )


def test_before_first_slot_blocks_netflix_even_with_quota():
    decision = evaluate_policy(default_schedule(), PolicyState(used_seconds=0), t(5, 59), netflix_active=True)
    assert decision.allowed is False
    assert decision.reason == "outside_allowed_window"


def test_netflix_counts_inside_slot():
    decision = evaluate_policy(default_schedule(), PolicyState(used_seconds=0), t(6, 30), netflix_active=True)
    assert decision.allowed is True
    assert decision.available_seconds == 1800
    assert decision.active_slot.name == "morning"


def test_unused_morning_quota_carries_to_afternoon():
    decision = evaluate_policy(default_schedule(), PolicyState(used_seconds=0), t(14, 30), netflix_active=True)
    assert decision.allowed is True
    assert decision.available_seconds == 3600
    assert decision.active_slot.name == "afternoon"


def test_partial_usage_carries_remaining_to_evening():
    decision = evaluate_policy(default_schedule(), PolicyState(used_seconds=1200), t(19, 30), netflix_active=True)
    assert decision.allowed is True
    assert decision.available_seconds == 4200  # 90 min earned - 20 min used


def test_exhausted_quota_blocks_inside_current_slot():
    decision = evaluate_policy(default_schedule(), PolicyState(used_seconds=5400), t(19, 30), netflix_active=True)
    assert decision.allowed is False
    assert decision.reason == "quota_exhausted"


def test_hard_stop_blocks_even_if_quota_remaining():
    decision = evaluate_policy(default_schedule(), PolicyState(used_seconds=0), t(22, 0), netflix_active=True)
    assert decision.allowed is False
    assert decision.reason == "hard_stop"


def test_non_netflix_never_needs_blocking():
    decision = evaluate_policy(default_schedule(), PolicyState(used_seconds=5400), t(19, 30), netflix_active=False)
    assert decision.allowed is True
    assert decision.reason == "netflix_not_active"


def test_service_day_resets_at_6am():
    from flixguard.policy import service_date

    assert service_date(dt.datetime(2026, 6, 15, 5, 59), "06:00") == "2026-06-14"
    assert service_date(dt.datetime(2026, 6, 15, 6, 0), "06:00") == "2026-06-15"
