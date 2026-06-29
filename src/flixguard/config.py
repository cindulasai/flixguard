"""FlixGuard configuration."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import ipaddress
import yaml

from .policy import DailySchedule, Slot

STATE_DIR = Path.home() / ".flixguard"
CONFIG_PATH = STATE_DIR / "config.yaml"

DEFAULT_CONFIG = {
    "timezone": "America/New_York",
    "reset_time": "06:00",
    "hard_stop_time": "22:00",
    "poll_interval_seconds": 5,
    "carry_forward": False,
    "slots": [
        {"name": "morning", "start": "06:00", "end": "10:00", "quota_minutes": 30},
        {"name": "afternoon", "start": "14:00", "end": "16:00", "quota_minutes": 30},
        {"name": "evening", "start": "19:00", "end": "22:00", "quota_minutes": 30},
    ],
    "devices": [],
}


@dataclass(frozen=True)
class DeviceConfig:
    ip: str
    name: str
    enabled: bool = True


@dataclass(frozen=True)
class FlixGuardConfig:
    timezone: str
    reset_time: str
    hard_stop_time: str
    poll_interval_seconds: int
    carry_forward: bool
    slots: list[Slot]
    devices: list[DeviceConfig]

    def schedule(self) -> DailySchedule:
        return DailySchedule(
            reset_time=self.reset_time,
            hard_stop_time=self.hard_stop_time,
            slots=self.slots,
            carry_forward=self.carry_forward,
        )


def is_private_ip(value: str) -> bool:
    try:
        ip = ipaddress.ip_address(value)
    except ValueError:
        return False
    return bool(ip.is_private)


def ensure_default_config() -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    if not CONFIG_PATH.exists():
        CONFIG_PATH.write_text(yaml.safe_dump(DEFAULT_CONFIG, sort_keys=False), encoding="utf-8")
        try:
            CONFIG_PATH.chmod(0o600)
        except OSError:
            pass


def _read_raw() -> dict:
    ensure_default_config()
    data = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8")) or {}
    merged = dict(DEFAULT_CONFIG)
    merged.update(data)
    return merged


def load_config() -> FlixGuardConfig:
    data = _read_raw()
    slots = []
    for item in data.get("slots", []):
        minutes = float(item.get("quota_minutes", 30))
        slots.append(Slot(
            name=str(item["name"]),
            start=str(item["start"]),
            end=str(item["end"]),
            quota_seconds=minutes * 60,
        ))
    devices = []
    for item in data.get("devices", []):
        ip = str(item.get("ip", ""))
        if not is_private_ip(ip):
            raise ValueError(f"FlixGuard refuses non-private or invalid device IP: {ip}")
        devices.append(DeviceConfig(
            ip=ip,
            name=str(item.get("name") or ip),
            enabled=bool(item.get("enabled", True)),
        ))
    return FlixGuardConfig(
        timezone=str(data.get("timezone", "America/New_York")),
        reset_time=str(data.get("reset_time", "06:00")),
        hard_stop_time=str(data.get("hard_stop_time", "22:00")),
        poll_interval_seconds=int(data.get("poll_interval_seconds", 5)),
        carry_forward=bool(data.get("carry_forward", True)),
        slots=slots,
        devices=devices,
    )


def save_config(config: dict) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
    try:
        CONFIG_PATH.chmod(0o600)
    except OSError:
        pass


def add_or_update_device(ip: str, name: str | None = None, enabled: bool = True) -> None:
    if not is_private_ip(ip):
        raise ValueError("FlixGuard only accepts private LAN IPs")
    data = _read_raw()
    devices = [d for d in data.get("devices", []) if str(d.get("ip")) != ip]
    devices.append({"ip": ip, "name": name or ip, "enabled": enabled})
    data["devices"] = devices
    save_config(data)


def set_slots(slots: list[dict]) -> None:
    data = _read_raw()
    data["slots"] = slots
    save_config(data)
