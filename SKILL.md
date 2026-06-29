---
name: flixguard
description: Use when asked to manage, configure, test, start, stop, or troubleshoot FlixGuard, a Fire TV Netflix watch-time quota daemon that blocks all Netflix playback outside configured schedule slots or after daily quota is exhausted.
version: 0.1.0
author: Hermes Agent + community
license: MIT
metadata:
  hermes:
    tags: [fire-tv, adb, netflix, parental-controls, smart-home, quotas]
    related_skills: [clawshorts, hermes-agent]
---

# FlixGuard

## Overview

FlixGuard limits total Netflix watch time on Fire TV devices. It counts Netflix foreground time, then blocks Netflix when the current schedule window is closed, the earned daily quota is exhausted, or hard stop time is reached.

This is separate from TubeGuard and ClawShorts:

- **ClawShorts** limits YouTube Shorts only.
- **TubeGuard** limits all YouTube playback.
- **FlixGuard** limits Netflix playback.

## When to Use

Use this skill when the user asks to:

- limit total Netflix watch time on Fire TV;
- configure schedule windows or daily quotas;
- add/test TV devices for Netflix blocking;
- start/stop/check the FlixGuard daemon;
- reset or inspect usage counters;
- package FlixGuard for GitHub, Hermes Hub, or OpenClaw/ClawHub.

## Commands

Primary entry point:

```bash
~/.hermes/skills/smart-home/flixguard/scripts/flixguard.sh <command>
```

Common commands:

| Command | Purpose |
|---|---|
| `init` | Create default config and database |
| `add <IP> <NAME>` | Add or update a Fire TV device |
| `list` | List configured devices |
| `status [IP]` | Show connection, Netflix foreground state, quota, and allow/block decision |
| `reset [IP]` | Reset today's usage for all devices or one device |
| `history` | Show usage history |
| `block <IP>` | Force-stop Netflix immediately on one TV |
| `config` | Print YAML config |
| `install` | Install user daemon (launchd/systemd user service) |
| `uninstall` | Remove user daemon |

## Default Policy

- Service day resets at `06:00`.
- Hard stop at `22:00`.
- Default slots:
  - `06:00–10:00`, 30 minutes
  - `14:00–16:00`, 30 minutes
  - `19:00–22:00`, 30 minutes
- FlixGuard shares one global per-device streaming quota database with TubeGuard and StreamGuard: `~/.firetv_streaming_quota/streaming_quota.db`.
- `carry_forward: false` is the strict production policy: each window has its own 30-minute quota across all streaming apps combined.
- Watching 20 minutes of Netflix plus 10 minutes of YouTube exhausts the current window.
- Unused time does not carry to later windows.
- Next day starts fresh.
- The daemon sends a 5-minute warning, then a polished final message with the exact next watch window before force-stopping Netflix.

Config file:

```text
~/.flixguard/config.yaml
```

## Reliability Rules

Before saying FlixGuard is reliable, verify the full live checklist in `references/live-validation.md`. Minimum checks:

1. `adb devices -l` shows each TV as `device`.
2. `flixguard status <IP>` correctly reports Netflix foreground state.
3. During an allowed slot with quota remaining, Netflix is allowed and usage increases after two polls.
4. Outside slots, after hard stop, or after quota exhaustion, Netflix is force-stopped.
5. Non-Netflix apps are not blocked.
6. Both TV1 and TV2 are tested.
7. Unit tests pass:

```bash
cd ~/.hermes/skills/smart-home/flixguard
PYTHONPATH=src pytest -q tests
```



## Fire TV Guard Security Watchdog

A Hermes cron watchdog monitors guard logs and ADB state every 5 minutes and notifies the user only when suspicious activity appears. It watches for block events, daemon errors, repeated TV connection failures, ADB `offline`/`unauthorized` states, and accidental activation of broad generic blockers that should remain inactive.

Watchdog script:

```text
~/.hermes/scripts/fire_tv_guard_watchdog.py
```

Cron job:

```text
fire-tv-guard-security-watchdog
```

## Safety Notes

- Only private LAN IPs are accepted.
- ADB must be enabled only on a trusted private network.
- Do not publish real user IPs, logs, Telegram IDs, or local usernames.
- Keep schedule/quota changes in config so future adjustments do not require code changes.
