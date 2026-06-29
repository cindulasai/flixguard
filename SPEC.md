# FlixGuard Specification

## Goal

FlixGuard limits total Netflix watch time on Fire TV devices. If a Netflix package is foreground, it counts as Netflix time.

## Default Policy

- Service day resets at `06:00` local time.
- Hard stop at `22:00`: Netflix is blocked regardless of unused quota.
- Default timezone: `America/New_York`.
- Default slots:
  1. `morning` — `06:00` to `10:00`, 30 minutes
  2. `afternoon` — `14:00` to `16:00`, 30 minutes
  3. `evening` — `19:00` to `22:00`, 30 minutes
- Carry-forward is enabled within the same service day.
- No quota carries into the next service day.

## Carry-forward Examples

| Scenario | Result |
|---|---|
| Morning uses 0/30 min | Afternoon can use up to 60 min total used for day |
| Morning uses 10, afternoon uses 0 | Evening can use remaining 80 min |
| Total used reaches 90 min before 22:00 | Netflix is blocked for the rest of the day |
| Time is 22:00 or later | Netflix is blocked even if quota remains |

## Blocking Rules

FlixGuard blocks Netflix when all are true:

1. Device is configured and enabled.
2. ADB is connected/authorized.
3. A known Netflix package is the foreground/resumed activity.
4. Current time is outside an allowed slot, at/after hard stop, or quota is exhausted.

FlixGuard does not block when Netflix is not foreground.

## Device Scope

- Only private LAN IPs are accepted.
- Works with Fire TV devices that expose ADB on port `5555`.
- Supported Netflix packages include Amazon Fire TV Netflix and Google Netflix TV variants.

## Configuration

Config lives at `~/.flixguard/config.yaml` and is intentionally simple YAML:

```yaml
timezone: America/New_York
reset_time: "06:00"
hard_stop_time: "22:00"
poll_interval_seconds: 5
carry_forward: true
slots:
  - name: morning
    start: "06:00"
    end: "10:00"
    quota_minutes: 30
  - name: afternoon
    start: "14:00"
    end: "16:00"
    quota_minutes: 30
  - name: evening
    start: "19:00"
    end: "22:00"
    quota_minutes: 30
devices:
  - ip: 192.168.1.100
    name: tv1
    enabled: true
```

Future changes such as 200 minutes/day or four windows should require config edits only, not code changes.

## State

- Database: `~/.flixguard/flixguard.db`
- Table: `daily_usage(ip, service_date, seconds)`
- Logs: `~/.flixguard/daemon.log`

## Reliability Requirements

- Unit tests cover schedule/quota policy.
- Status command must show connection, foreground Netflix state, decision, slot, used, earned, and available quota.
- Daemon must reload config each loop so schedule/device changes apply without restart.
- Daemon must cap time deltas to prevent huge jumps after sleep/resume.
- Live validation must check both configured TVs before calling the skill reliable.
