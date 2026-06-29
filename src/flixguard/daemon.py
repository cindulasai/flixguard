"""FlixGuard daemon."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import argparse
import logging
import logging.handlers
import signal
import sys
import time

from . import db
from .config import STATE_DIR, load_config
from .device import ensure_connected, force_stop_netflix, netflix_foreground
from .notice import (
    FINAL_NOTICE_GRACE_SECONDS,
    WARNING_SECONDS,
    final_message,
    followup_message,
    send_notice,
    warning_message,
)
from .policy import PolicyState, evaluate_policy, service_date

LOG_FILE = STATE_DIR / "daemon.log"
MAX_DELTA_SECONDS = 120.0


def setup_logging(debug: bool) -> logging.Logger:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("flixguard")
    logger.handlers.clear()
    logger.setLevel(logging.DEBUG)
    fmt = logging.Formatter("[%(asctime)s] %(levelname)-7s %(message)s", "%Y-%m-%d %H:%M:%S")
    fh = logging.handlers.RotatingFileHandler(LOG_FILE, maxBytes=1_048_576, backupCount=3, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(fmt)
    logger.addHandler(fh)
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.DEBUG if debug else logging.INFO)
    ch.setFormatter(fmt)
    logger.addHandler(ch)
    return logger


class Daemon:
    def __init__(self, debug: bool = False) -> None:
        self.log = setup_logging(debug)
        self.shutdown = False
        self.last_seen: dict[str, float] = {}
        self.last_warning_key: dict[str, str] = {}
        self.last_block_notice_at: dict[str, float] = {}
        self.last_heartbeat = time.time()

    def request_shutdown(self, *_args: object) -> None:
        self.shutdown = True

    def process_device(self, dev, cfg, now: datetime) -> None:
        if not dev.enabled:
            return
        if not ensure_connected(dev.ip):
            self.last_seen[dev.ip] = 0.0
            self.log.warning("%s — not connected", dev.ip)
            return

        netflix_active, activity = netflix_foreground(dev.ip)
        today = service_date(now, cfg.reset_time)
        schedule = cfg.schedule()
        probe = evaluate_policy(schedule, PolicyState(0), now, netflix_active=netflix_active)
        usage_slot = None if cfg.carry_forward else (probe.active_slot.name if probe.active_slot else None)
        used = db.get_seconds(dev.ip, today, usage_slot)
        decision = evaluate_policy(schedule, PolicyState(used), now, netflix_active=netflix_active)

        if not netflix_active:
            self.last_seen[dev.ip] = 0.0
            self.log.debug("%s — Netflix inactive", dev.ip)
            return

        if not decision.allowed:
            now_mono = time.monotonic()
            last_notice = self.last_block_notice_at.get(dev.ip, 0.0)
            notice_ok = False
            if now_mono - last_notice >= 60:
                title, body = final_message("Netflix", decision, schedule, now)
                notice_ok = send_notice(dev.ip, title, body, full_screen=True, tag="flixguard_final")
                self.last_block_notice_at[dev.ip] = now_mono
                time.sleep(FINAL_NOTICE_GRACE_SECONDS)
            stopped = force_stop_netflix(dev.ip)
            if now_mono - last_notice >= 60:
                title, body = followup_message("Netflix", decision, schedule, now)
                send_notice(dev.ip, title, body, full_screen=False, tag="flixguard_next")
            self.last_seen[dev.ip] = 0.0
            self.log.info(
                "%s — blocked Netflix (%s). used=%.0fs earned=%.0fs notice=%s stopped=%s activity=%s",
                dev.ip, decision.reason, decision.used_seconds, decision.earned_seconds,
                notice_ok, ",".join(stopped) or "none", activity,
            )
            return

        now_mono = time.monotonic()
        previous = self.last_seen.get(dev.ip, 0.0)
        self.last_seen[dev.ip] = now_mono
        if previous > 0:
            delta = now_mono - previous
            if 0 < delta <= MAX_DELTA_SECONDS:
                db.add_seconds(dev.ip, today, delta, usage_slot)
                used = db.get_seconds(dev.ip, today, usage_slot)
                decision = evaluate_policy(schedule, PolicyState(used), now, netflix_active=True)
        if 0 < decision.available_seconds <= WARNING_SECONDS and decision.active_slot:
            warning_key = f"{today}:{decision.active_slot.name}:5min"
            if self.last_warning_key.get(dev.ip) != warning_key:
                title, body = warning_message("Netflix", decision, schedule, now)
                notice_ok = send_notice(dev.ip, title, body, full_screen=False, tag="flixguard_warning")
                self.last_warning_key[dev.ip] = warning_key
                self.log.info("%s — sent Netflix 5-minute warning notice=%s", dev.ip, notice_ok)
        self.log.info(
            "%s — allowed Netflix slot=%s used=%.0fs earned=%.0fs available=%.0fs",
            dev.ip,
            decision.active_slot.name if decision.active_slot else "none",
            decision.used_seconds,
            decision.earned_seconds,
            decision.available_seconds,
        )

    def run(self) -> None:
        db.init_db()
        signal.signal(signal.SIGINT, self.request_shutdown)
        signal.signal(signal.SIGTERM, self.request_shutdown)
        self.log.info("FlixGuard daemon started")
        while not self.shutdown:
            cfg = load_config()
            tz = ZoneInfo(cfg.timezone)
            now = datetime.now(tz)
            for dev in cfg.devices:
                try:
                    self.process_device(dev, cfg, now)
                except Exception:
                    self.log.exception("Unexpected error processing %s", getattr(dev, "ip", "unknown"))
            time.sleep(cfg.poll_interval_seconds)
            if time.time() - self.last_heartbeat >= 30:
                self.log.info("HEARTBEAT — daemon alive")
                self.last_heartbeat = time.time()
        self.log.info("FlixGuard daemon stopped")


def main() -> None:
    parser = argparse.ArgumentParser(description="FlixGuard Netflix quota daemon")
    parser.add_argument("--debug", action="store_true")
    args = parser.parse_args()
    Daemon(debug=args.debug).run()


if __name__ == "__main__":
    main()
