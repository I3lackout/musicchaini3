"""SQLite continuity vault — survives MySQL truncate / refresh."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def continuity_store_path() -> Path:
    return PROJECT_ROOT / "instance" / "continuity_store.db"


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(tzinfo=None).isoformat(timespec="seconds")


def normalize_email(email: str) -> str:
    return (email or "").strip().lower()


@dataclass
class ActiveReset:
    reset_id: int
    reset_at: str
    platform_version: str
    user_count: int


class ContinuityStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or continuity_store_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS continuity_reset (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    reset_at TEXT NOT NULL,
                    platform_version TEXT NOT NULL,
                    previous_platform_version TEXT,
                    user_count INTEGER NOT NULL DEFAULT 0,
                    notes TEXT
                );

                CREATE TABLE IF NOT EXISTS continuity_user_snapshot (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    reset_id INTEGER NOT NULL,
                    email_normalized TEXT NOT NULL,
                    username TEXT,
                    legacy_user_id INTEGER,
                    payload_json TEXT NOT NULL,
                    restored_at TEXT,
                    restored_user_id INTEGER,
                    UNIQUE(reset_id, email_normalized),
                    FOREIGN KEY(reset_id) REFERENCES continuity_reset(id)
                );

                CREATE INDEX IF NOT EXISTS idx_cus_email
                    ON continuity_user_snapshot(email_normalized);
                """
            )
            conn.commit()

    def begin_reset(
        self,
        platform_version: str,
        *,
        previous_platform_version: str | None = None,
        notes: str | None = None,
    ) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO continuity_reset
                    (reset_at, platform_version, previous_platform_version, notes)
                VALUES (?, ?, ?, ?)
                """,
                (_utc_now(), platform_version, previous_platform_version, notes),
            )
            conn.commit()
            return int(cur.lastrowid)

    def upsert_user_snapshot(
        self,
        reset_id: int,
        *,
        email: str,
        username: str | None,
        legacy_user_id: int | None,
        payload: dict[str, Any],
    ) -> None:
        email_key = normalize_email(email)
        if not email_key:
            return
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO continuity_user_snapshot
                    (reset_id, email_normalized, username, legacy_user_id, payload_json)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(reset_id, email_normalized) DO UPDATE SET
                    username = excluded.username,
                    legacy_user_id = excluded.legacy_user_id,
                    payload_json = excluded.payload_json
                """,
                (
                    int(reset_id),
                    email_key,
                    username,
                    legacy_user_id,
                    json.dumps(payload, default=str),
                ),
            )
            conn.commit()

    def finalize_reset(self, reset_id: int, user_count: int) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE continuity_reset SET user_count = ? WHERE id = ?",
                (int(user_count), int(reset_id)),
            )
            conn.commit()

    def active_reset(self) -> ActiveReset | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT r.id, r.reset_at, r.platform_version, r.user_count
                FROM continuity_reset r
                ORDER BY r.id DESC
                LIMIT 1
                """
            ).fetchone()
        if not row:
            return None
        return ActiveReset(
            reset_id=int(row["id"]),
            reset_at=str(row["reset_at"]),
            platform_version=str(row["platform_version"]),
            user_count=int(row["user_count"] or 0),
        )

    def snapshot_for_email(self, email: str, *, reset_id: int | None = None) -> dict[str, Any] | None:
        email_key = normalize_email(email)
        if not email_key:
            return None
        active = self.active_reset()
        rid = reset_id or (active.reset_id if active else None)
        if not rid:
            return None
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT email_normalized, username, legacy_user_id, payload_json,
                       restored_at, restored_user_id
                FROM continuity_user_snapshot
                WHERE reset_id = ? AND email_normalized = ?
                """,
                (int(rid), email_key),
            ).fetchone()
        if not row:
            return None
        payload = json.loads(row["payload_json"] or "{}")
        return {
            "reset_id": int(rid),
            "email": row["email_normalized"],
            "username": row["username"],
            "legacy_user_id": row["legacy_user_id"],
            "restored_at": row["restored_at"],
            "restored_user_id": row["restored_user_id"],
            "payload": payload,
        }

    def mark_restored(self, reset_id: int, email: str, new_user_id: int) -> None:
        email_key = normalize_email(email)
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE continuity_user_snapshot
                SET restored_at = ?, restored_user_id = ?
                WHERE reset_id = ? AND email_normalized = ?
                """,
                (_utc_now(), int(new_user_id), int(reset_id), email_key),
            )
            conn.commit()

    def list_snapshots(self, reset_id: int) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT email_normalized, username, legacy_user_id, payload_json,
                       restored_at, restored_user_id
                FROM continuity_user_snapshot
                WHERE reset_id = ?
                ORDER BY username COLLATE NOCASE
                """,
                (int(reset_id),),
            ).fetchall()
        out: list[dict[str, Any]] = []
        for row in rows:
            out.append(
                {
                    "email": row["email_normalized"],
                    "username": row["username"],
                    "legacy_user_id": row["legacy_user_id"],
                    "restored_at": row["restored_at"],
                    "restored_user_id": row["restored_user_id"],
                    "payload": json.loads(row["payload_json"] or "{}"),
                }
            )
        return out
