"""SQLite DB: settings and observations. Enforces UNIQUE(station_id, observed_at_utc)."""
import json
import sqlite3
from pathlib import Path
from typing import Any

from app.config import SQLITE_PATH


def get_conn() -> sqlite3.Connection:
    Path(SQLITE_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(SQLITE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_conn()
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS observations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                station_id INTEGER NOT NULL,
                observed_at_utc INTEGER NOT NULL,
                payload TEXT NOT NULL,
                UNIQUE(station_id, observed_at_utc)
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS ix_observations_station_time ON observations(station_id, observed_at_utc)")
        conn.commit()
    finally:
        conn.close()


# --- Settings (key/value) ---

def get_setting(key: str) -> str | None:
    conn = get_conn()
    try:
        row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else None
    finally:
        conn.close()


def set_setting(key: str, value: str) -> None:
    conn = get_conn()
    try:
        conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))
        conn.commit()
    finally:
        conn.close()


def get_token() -> str | None:
    return get_setting("token")


def set_token(token: str) -> None:
    set_setting("token", token)


def get_poll_interval_minutes() -> int:
    try:
        v = get_setting("poll_interval_minutes")
        if v is None or v == "":
            return 15
        return max(1, min(1440, int(v)))
    except (TypeError, ValueError):
        return 15


def set_poll_interval_minutes(minutes: int) -> None:
    set_setting("poll_interval_minutes", str(minutes))


def get_observed_station_ids() -> list[int]:
    v = get_setting("observed_station_ids")
    if not v:
        return []
    try:
        return json.loads(v)
    except json.JSONDecodeError:
        return []


def set_observed_station_ids(ids: list[int]) -> None:
    set_setting("observed_station_ids", json.dumps(ids))


def get_observed_station_names() -> dict[int, str]:
    """Maps station_id -> display name (stored when station is validated on add)."""
    v = get_setting("observed_station_names")
    if not v:
        return {}
    try:
        return {int(k): str(val) for k, val in json.loads(v).items()}
    except (json.JSONDecodeError, TypeError, ValueError):
        return {}


def set_observed_station_names(names: dict[int, str]) -> None:
    set_setting("observed_station_names", json.dumps(names))


def reset_database() -> None:
    """Clear all data: observations and all settings. Use to restart from zero."""
    conn = get_conn()
    try:
        conn.execute("DELETE FROM observations")
        conn.execute("DELETE FROM settings")
        conn.commit()
    finally:
        conn.close()


# --- Observations: insert with duplicate handling ---

def insert_observation(station_id: int, observed_at_utc: int, payload: str) -> bool:
    """Insert one observation. Returns True if inserted, False if duplicate (conflict)."""
    conn = get_conn()
    try:
        cur = conn.execute(
            "INSERT OR IGNORE INTO observations (station_id, observed_at_utc, payload) VALUES (?, ?, ?)",
            (station_id, observed_at_utc, payload),
        )
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def insert_observations_batch(rows: list[tuple[int, int, str]]) -> tuple[int, int]:
    """Insert many (station_id, observed_at_utc, payload). Returns (inserted_count, duplicates_skipped)."""
    if not rows:
        return 0, 0
    conn = get_conn()
    try:
        inserted = 0
        for station_id, observed_at_utc, payload in rows:
            cur = conn.execute(
                "INSERT OR IGNORE INTO observations (station_id, observed_at_utc, payload) VALUES (?, ?, ?)",
                (station_id, observed_at_utc, payload),
            )
            if cur.rowcount > 0:
                inserted += 1
        conn.commit()
        return inserted, len(rows) - inserted
    finally:
        conn.close()


def get_all_observations(
    limit: int = 10000,
    station_ids: list[int] | None = None,
    time_start_utc: int | None = None,
    time_end_utc: int | None = None,
) -> list[dict[str, Any]]:
    """Return observations for export/list. Filter by station_ids and/or time range (inclusive)."""
    conn = get_conn()
    try:
        conditions = []
        params: list[Any] = []
        if station_ids:
            placeholders = ",".join("?" * len(station_ids))
            conditions.append(f"station_id IN ({placeholders})")
            params.extend(station_ids)
        if time_start_utc is not None:
            conditions.append("observed_at_utc >= ?")
            params.append(time_start_utc)
        if time_end_utc is not None:
            conditions.append("observed_at_utc <= ?")
            params.append(time_end_utc)
        where = (" WHERE " + " AND ".join(conditions)) if conditions else ""
        params.append(limit)
        rows = conn.execute(
            f"SELECT id, station_id, observed_at_utc, payload FROM observations{where} ORDER BY observed_at_utc DESC LIMIT ?",
            params,
        ).fetchall()
        out = []
        for r in rows:
            try:
                payload = json.loads(r["payload"]) if isinstance(r["payload"], str) else r["payload"]
            except (TypeError, json.JSONDecodeError):
                payload = {}
            out.append({
                "id": r["id"],
                "station_id": r["station_id"],
                "observed_at_utc": r["observed_at_utc"],
                "payload": payload,
            })
        return out
    finally:
        conn.close()
