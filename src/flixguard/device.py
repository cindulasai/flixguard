"""ADB helpers for FlixGuard."""
from __future__ import annotations

from pathlib import Path
import shutil
import subprocess

ADB_PORT = 5555
ADB_TIMEOUT = 8
ADB_BIN = shutil.which("adb") or str(Path.home() / ".local" / "bin" / "adb") or "adb"

NETFLIX_PACKAGES = (
    "com.netflix.ninja",
    "com.netflix.mediaclient",
)

def device_addr(ip: str) -> str:
    return f"{ip}:{ADB_PORT}"


def run_adb(args: list[str], timeout: int = ADB_TIMEOUT) -> subprocess.CompletedProcess[str]:
    return subprocess.run([ADB_BIN, *args], capture_output=True, text=True, timeout=timeout)


def ensure_connected(ip: str) -> bool:
    try:
        result = run_adb(["devices"], timeout=ADB_TIMEOUT)
        if f"{device_addr(ip)}\tdevice" in result.stdout:
            return True
        result = run_adb(["connect", device_addr(ip)], timeout=15)
        text = (result.stdout + result.stderr).lower()
        return "connected" in text or "already connected" in text
    except (subprocess.TimeoutExpired, OSError):
        return False


def shell(ip: str, command: str, timeout: int = ADB_TIMEOUT) -> str:
    try:
        result = run_adb(["-s", device_addr(ip), "shell", command], timeout=timeout)
        return result.stdout or ""
    except (subprocess.TimeoutExpired, OSError):
        return ""


def netflix_foreground(ip: str) -> tuple[bool, str]:
    """Return whether Netflix is foreground and the raw activity line."""
    out = shell(ip, "dumpsys activity activities | grep -m1 'mResumedActivity'", timeout=10)
    active = any(pkg in out for pkg in NETFLIX_PACKAGES)
    return active, out.strip()


def installed_netflix_packages(ip: str) -> list[str]:
    out = shell(ip, "pm list packages", timeout=10)
    return [pkg for pkg in NETFLIX_PACKAGES if f"package:{pkg}" in out]


def force_stop_netflix(ip: str) -> list[str]:
    stopped: list[str] = []
    for pkg in installed_netflix_packages(ip):
        try:
            run_adb(["-s", device_addr(ip), "shell", "am", "force-stop", pkg], timeout=8)
            stopped.append(pkg)
        except (subprocess.TimeoutExpired, OSError):
            continue
    return stopped
