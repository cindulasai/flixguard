"""SQLite persistence for shared Fire TV streaming quota counters.

TubeGuard, FlixGuard, and StreamGuard intentionally use the same database so
YouTube, Netflix, and other streaming apps consume one global per-device quota.

Strict per-window mode stores usage by slot name. Legacy daily rows are migrated
into a day-level slot for backward-compatible history only.
"""
from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
import sqlite3

STATE_DIR = Path.home() / ".firetv_streaming_quota"
DB_PATH = STATE_DIR / "streaming_quota.db"
DAY_SLOT = "__day__"


@contextmanager
def _db(immediate: bool = False):
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), timeout=10)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    if immediate:
        conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


def _create_schema(conn: sqlite3.Connection) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS daily_usage (
            ip TEXT NOT NULL,
            service_date TEXT NOT NULL,
            slot_name TEXT NOT NULL DEFAULT '__day__',
            seconds REAL NOT NULL DEFAULT 0.0,
            PRIMARY KEY (ip, service_date, slot_name)
        )
    """)


def _schema_has_slot_key(conn: sqlite3.Connection) -> bool:
    info = conn.execute("PRAGMA table_info(daily_usage)").fetchall()
    cols = [row[1] for row in info]
    if "slot_name" not in cols:
        return False
    pk_cols = {row[1] for row in info if row[5] > 0}
    return {"ip", "service_date", "slot_name"}.issubset(pk_cols)


def init_db() -> None:
    with _db(immediate=True) as conn:
        exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='daily_usage'"
        ).fetchone()
        if exists and not _schema_has_slot_key(conn):
            conn.execute("ALTER TABLE daily_usage RENAME TO daily_usage_legacy")
            _create_schema(conn)
            conn.execute("""
                INSERT INTO daily_usage(ip, service_date, slot_name, seconds)
                SELECT ip, service_date, ?, COALESCE(seconds, 0)
                FROM daily_usage_legacy
            """, (DAY_SLOT,))
            conn.execute("DROP TABLE daily_usage_legacy")
        else:
            _create_schema(conn)
    try:
        DB_PATH.chmod(0o600)
    except OSError:
        pass


def add_seconds(ip: str, service_date: str, seconds: float, slot_name: str | None = None) -> None:
    if seconds <= 0:
        return
    init_db()
    slot = slot_name or DAY_SLOT
    with _db(immediate=True) as conn:
        conn.execute("""
            INSERT INTO daily_usage(ip, service_date, slot_name, seconds)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(ip, service_date, slot_name) DO UPDATE SET
                seconds = seconds + excluded.seconds
        """, (ip, service_date, slot, float(seconds)))


def get_seconds(ip: str, service_date: str, slot_name: str | None = None) -> float:
    init_db()
    conn = sqlite3.connect(str(DB_PATH), timeout=5, isolation_level=None)
    try:
        if slot_name is None:
            row = conn.execute(
                "SELECT COALESCE(SUM(seconds), 0) FROM daily_usage WHERE ip=? AND service_date=?",
                (ip, service_date),
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT seconds FROM daily_usage WHERE ip=? AND service_date=? AND slot_name=?",
                (ip, service_date, slot_name),
            ).fetchone()
        return float(row[0]) if row else 0.0
    finally:
        conn.close()


def reset(ip: str | None = None, service_date: str | None = None, slot_name: str | None = None) -> None:
    init_db()
    with _db(immediate=True) as conn:
        clauses = []
        params = []
        if ip:
            clauses.append("ip=?"); params.append(ip)
        if service_date:
            clauses.append("service_date=?"); params.append(service_date)
        if slot_name:
            clauses.append("slot_name=?"); params.append(slot_name)
        sql = "DELETE FROM daily_usage"
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        conn.execute(sql, tuple(params))


def history(limit: int = 30) -> list[tuple[str, str, float]]:
    init_db()
    conn = sqlite3.connect(str(DB_PATH), timeout=5, isolation_level=None)
    try:
        return [(r[0], r[1], float(r[2])) for r in conn.execute(
            """
            SELECT service_date, ip, COALESCE(SUM(seconds), 0)
            FROM daily_usage
            GROUP BY service_date, ip
            ORDER BY service_date DESC, ip
            LIMIT ?
            """,
            (int(limit),),
        ).fetchall()]
    finally:
        conn.close()
