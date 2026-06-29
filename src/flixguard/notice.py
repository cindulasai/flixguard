"""Polished Fire TV quota notices and exact next-window calculations."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
import html
import shlex
import subprocess
from urllib.parse import quote

from .device import device_addr, run_adb
from .policy import DailySchedule, PolicyDecision

WARNING_SECONDS = 5 * 60
FINAL_NOTICE_GRACE_SECONDS = 7


@dataclass(frozen=True)
class WatchWindow:
    slot_name: str
    start: datetime
    end: datetime
    quota_seconds: float


def _combine(now: datetime, hhmm: str, *, add_days: int = 0) -> datetime:
    hour, minute = [int(part) for part in hhmm.split(":", 1)]
    base = now.date() + timedelta(days=add_days)
    return datetime(base.year, base.month, base.day, hour, minute, tzinfo=now.tzinfo)


def next_watch_window(schedule: DailySchedule, now: datetime) -> WatchWindow | None:
    """Return the next configured watch window after now."""
    now_t = now.time()
    if now_t < schedule.hard_stop_clock:
        for slot in sorted(schedule.slots, key=lambda s: s.start_time):
            if now_t < slot.start_time:
                return WatchWindow(slot.name, _combine(now, slot.start), _combine(now, slot.end), slot.quota_seconds)
    if not schedule.slots:
        return None
    first = sorted(schedule.slots, key=lambda s: s.start_time)[0]
    return WatchWindow(first.name, _combine(now, first.start, add_days=1), _combine(now, first.end, add_days=1), first.quota_seconds)


def active_or_next_window(schedule: DailySchedule, decision: PolicyDecision, now: datetime) -> WatchWindow | None:
    if decision.active_slot and decision.available_seconds > 0:
        slot = decision.active_slot
        return WatchWindow(slot.name, _combine(now, slot.start), _combine(now, slot.end), slot.quota_seconds)
    return next_watch_window(schedule, now)


def format_clock(dt: datetime) -> str:
    return dt.strftime("%I:%M %p").lstrip("0")


def format_window(window: WatchWindow | None) -> str:
    if window is None:
        return "No watch window is configured"
    return f"{format_clock(window.start)} – {format_clock(window.end)}"


def warning_message(app_name: str, decision: PolicyDecision, schedule: DailySchedule, now: datetime) -> tuple[str, str]:
    window = active_or_next_window(schedule, decision, now)
    return (
        f"5 minutes left for {app_name}",
        f"Heads up: about 5 minutes left in the shared streaming quota. Current window: {format_window(window)}. Please finish your video.",
    )


def final_message(app_name: str, decision: PolicyDecision, schedule: DailySchedule, now: datetime) -> tuple[str, str]:
    nxt = next_watch_window(schedule, now)
    if decision.reason == "hard_stop":
        reason = "The daily hard stop time has arrived."
    elif decision.reason == "outside_allowed_window":
        reason = "Streaming is outside the allowed watch window right now."
    elif decision.reason == "quota_exhausted":
        reason = "The shared streaming quota is complete for this time window."
    else:
        reason = "Streaming is not available right now."
    return (
        f"{app_name} time is complete",
        f"{reason} {app_name} will close now. Next watch window: {format_window(nxt)}. Save your choice for then — good luck next time!",
    )


def followup_message(app_name: str, decision: PolicyDecision, schedule: DailySchedule, now: datetime) -> tuple[str, str]:
    nxt = next_watch_window(schedule, now)
    return (
        "Next streaming window",
        f"{app_name} was closed because the shared streaming limit is active. Next watch window: {format_window(nxt)}.",
    )


def _notification_command(title: str, body: str, tag: str) -> str:
    return " ".join([
        "cmd", "notification", "post", "-S", "bigtext",
        "-t", shlex.quote(title[:80]),
        shlex.quote(tag[:40]),
        shlex.quote(body[:240]),
    ])


def _view_intent_command(title: str, body: str) -> str:
    page = f"""<!doctype html><html><head><meta name='viewport' content='width=device-width,initial-scale=1'><title>{html.escape(title)}</title><style>body{{margin:0;background:#111827;color:white;font-family:sans-serif;display:flex;align-items:center;justify-content:center;height:100vh}}.card{{max-width:900px;padding:48px;border-radius:28px;background:#1f2937;box-shadow:0 20px 60px #0008;text-align:center}}h1{{font-size:54px;margin:0 0 24px}}p{{font-size:34px;line-height:1.35;margin:0}}</style></head><body><div class='card'><h1>{html.escape(title)}</h1><p>{html.escape(body)}</p></div></body></html>"""
    data_url = "data:text/html;charset=utf-8," + quote(page)
    return f"am start -a android.intent.action.VIEW -d {shlex.quote(data_url)}"


def send_notice(ip: str, title: str, body: str, *, full_screen: bool = False, tag: str = "firetv_quota") -> bool:
    """Best-effort TV notice; blocking still proceeds if Fire OS hides notices."""
    commands = [_notification_command(title, body, tag)]
    if full_screen:
        commands.append(_view_intent_command(title, body))
    ok = False
    for cmd in commands:
        try:
            result = run_adb(["-s", device_addr(ip), "shell", cmd], timeout=8)
            ok = ok or result.returncode == 0
        except (subprocess.TimeoutExpired, OSError):
            continue
    return ok
