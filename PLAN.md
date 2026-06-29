# FlixGuard Implementation Plan

> **For Hermes:** Implemented in local skill directory with TDD policy tests first.

**Goal:** Build a separate FlixGuard skill that limits all Netflix playback on Fire TV by configurable schedule windows and daily quota.

**Architecture:** Pure policy logic lives in `src/flixguard/policy.py`; state lives in SQLite at `~/.flixguard/flixguard.db`; config lives in YAML at `~/.flixguard/config.yaml`; daemon loops over configured devices and uses ADB to detect/force-stop Netflix.

**Tech Stack:** Python 3.11, PyYAML, SQLite, ADB, launchd/systemd user daemon, pytest.

---

## Implemented Tasks

### Task 1: TDD policy tests

**Files:**
- Create: `tests/test_policy.py`

**Coverage:**
- before first slot blocks Netflix;
- Netflix foreground time is counted;
- unused morning quota carries to afternoon;
- remaining quota carries to evening;
- exhausted quota blocks;
- hard stop blocks;
- non-Netflix is not blocked;
- service day resets at 06:00.

**Verification:** `8 passed`.

### Task 2: Pure policy module

**Files:**
- Create: `src/flixguard/policy.py`

**Behavior:** `evaluate_policy()` returns allow/block decision with reason, earned, used, available, and active slot.

### Task 3: Config + DB modules

**Files:**
- Create: `src/flixguard/config.py`
- Create: `src/flixguard/db.py`

**Behavior:** configurable slots/devices, private-IP validation, daily counters in SQLite.

### Task 4: ADB device module

**Files:**
- Create: `src/flixguard/device.py`

**Behavior:** connects to Fire TV, detects Netflix foreground by resumed activity, force-stops installed Netflix package.

### Task 5: CLI + daemon

**Files:**
- Create: `src/flixguard/cli.py`
- Create: `src/flixguard/daemon.py`
- Create: `scripts/flixguard.sh`

**Behavior:** init/add/list/status/reset/history/block/install/uninstall; daemon reloads config every loop.

### Task 6: Documentation/spec

**Files:**
- Create: `SKILL.md`
- Create: `SPEC.md`
- Create: `README.md`

## Live validation status

- One configured TV connected and tested.
- FlixGuard daemon installed via launchd.
- Foreground Netflix was force-stopped outside allowed window by daemon.
- A second configured TV was not reachable over ADB during this pass, so full two-TV validation is pending.

## Remaining Work

1. Re-test tv1 when it is powered on / ADB reachable.
2. Add richer tests for config parsing and daemon decision boundaries.
3. Run security scan/package pass before GitHub/Hub publication.
4. Create/push GitHub repo after final validation.
