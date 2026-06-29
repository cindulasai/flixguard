# FlixGuard Live Validation Notes

Session validation pattern for FlixGuard-style Fire TV quota daemons.

## What to prove before calling it reliable

1. Unit policy tests pass for schedule windows, carry-forward, quota exhaustion, hard stop, non-Netflix foreground, and reset time.
2. `flixguard status <IP>` reports whether Netflix is foreground from resumed activity, not background history.
3. During an allowed slot with quota remaining, foreground Netflix is allowed and usage increases after at least two daemon polls.
4. Outside an allowed slot, after hard stop, or after quota exhaustion, foreground Netflix is force-stopped.
5. Non-Netflix foreground apps are not blocked.
6. Every configured TV is tested separately; if one TV is offline or ADB-unreachable, report partial validation rather than claiming complete two-TV reliability.

## Safe reporting language

- Good: “Validated on one configured TV; the second TV was unreachable over ADB, so full two-TV validation is pending.”
- Bad: “Both TVs are reliable” when only one TV produced live ADB evidence.

## Packaging reminder

Before publishing, remove real LAN IPs, chat IDs, local usernames, logs, runtime DBs, and service-state files. Package from a clean staging directory and run `hermes skills publish --to clawhub <stage>` as a safety scan before manual hub submission.
