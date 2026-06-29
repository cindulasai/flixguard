# FlixGuard

> A Fire TV Netflix watch-time quota daemon. Counts Netflix foreground time, then blocks Netflix outside your configured schedule or after your daily quota is used up.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](pyproject.toml)
[![Platform: Fire TV / ADB](https://img.shields.io/badge/platform-Fire%20TV%20%2F%20ADB-orange.svg)](#requirements)

## Why FlixGuard

FlixGuard gives families a simple, dependable way to cap *total* Netflix time on a Fire TV. It works entirely at the device level via ADB — nothing to install on the TV beyond enabling ADB debugging once.

It pairs naturally with:

- **[ClawShorts](../clawshorts)** — limits YouTube Shorts only.
- **[TubeGuard](../tubeguard)** — limits all YouTube playback.
- **[StreamGuard](../streamguard)** — generic broad streamer for any video app.

## Features

- **Per-device quota** — each Fire TV tracks its own daily Netflix time in SQLite.
- **Schedule windows** — define morning/afternoon/evening slots; Netflix is blocked outside them.
- **Hard-stop times** — force stop at a specific clock time (e.g. bedtime).
- **Foreground polling** — uses `dumpsys window` to detect the real foreground activity.
- **Grace + final notices** — pops Netflix to show a 5-minute warning, then a final next-window notice.
- **No TV-side install** — 100% daemon-driven via ADB over your LAN.

## How it decides

Every poll tick, FlixGuard checks:

1. Is the device reachable over ADB?
2. Is Netflix (or a recognized Netflix activity) the foreground app?
3. Is the current time inside an active schedule slot?
4. Is today's accumulated usage below the earned quota?
5. Has the hard-stop time been reached?

If any check fails → fire the block path (5-minute notice, then `am force-stop` on the Netflix package).

## Install

```bash
git clone https://github.com/cindulasai/flixguard
cd flixguard
pip install -e .
```

Enable ADB debugging on the Fire TV: **Settings → My Fire TV → Developer Options → ADB Debugging → ON**. Note the TV's IP address (e.g. `192.168.1.100`).

Add your first device:

```bash
./scripts/flixguard.sh add 192.168.1.100 tv1
./scripts/flixguard.sh start tv1
```

## CLI quick reference

```bash
flixguard add <ip> <name>          # register a Fire TV
flixguard remove <name>            # unregister
flixguard start <name>             # start the daemon for one device
flixguard stop <name>              # stop one device's daemon
flixguard status                   # show all devices, slots, usage, decisions
flixguard test <ip>                # dump live decision output for a device
flixguard reset <name>             # zero today's usage counter
```

## Configuration

Default config lives at `~/.flixguard/config.yaml`. Schedule windows and quotas are per-device.

```yaml
devices:
  tv1:
    ip: 192.168.1.100
    name: living-room
    morning:
      start: "07:00"
      end:   "08:30"
      minutes: 30
    evening:
      start: "18:00"
      end:   "20:30"
      minutes: 90
    hard_stop: "20:30"
```

## Requirements

- Python 3.11+
- `adb` on your PATH (or `~/.local/bin/adb`)
- Fire TV on the same LAN with ADB debugging enabled
- Trusted, password-protected Wi-Fi (ADB has no authentication — see [SECURITY](#security))

## Security

> ⚠️ ADB debugging on Fire TV has **no built-in authentication**. Anyone on the same network who can reach your TV's ADB port can connect without a password. Only run FlixGuard on a trusted, password-protected home network. Disable ADB debugging when the limiter isn't needed.

FlixGuard does not store credentials, does not call home, and does not write outside `~/.flixguard/`. No Telegram IDs, tokens, or personal data are collected.

## Testing

```bash
pip install -e ".[test]"
pytest -v
```

The test suite covers the SQLite quota engine, slot resolution, foreground detection, and force-stop logic with monkeypatched ADB calls — no real TV required.

## License

MIT — see [LICENSE](LICENSE).