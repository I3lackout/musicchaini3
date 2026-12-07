#!/usr/bin/env python3
"""Safely deactivate obvious junk/bot accounts from the MusicChain user table.

Default mode is dry-run, so it only prints the accounts it would target.
Use --apply to actually deactivate them.

The script is conservative:
- targets only non-admin users
- requires obvious bot/junk-like username or email patterns
- requires low-activity signals (zero uploads and no visible interactions)
- leaves the account row in place but marks it inactive/deleted to avoid FK issues
"""

import argparse
import os
import re
import sqlite3
import sys
from urllib.parse import urlparse

import pymysql


BOT_PATTERNS = [
    "bot",
    "junk",
    "spam",
    "fake",
    "faker",
    "dummy",
    "temp",
    "testbot",
    "automation",
    "automated",
    "crawler",
    "scraper",
]


def parse_args():
    parser = argparse.ArgumentParser(description="Deactivate obvious junk/bot accounts")
    parser.add_argument("--apply", action="store_true", help="Apply the deactivation changes")
    parser.add_argument("--url", default=os.getenv("DATABASE_URL", ""), help="Database URL (overrides env)")
    return parser.parse_args()


def get_connection(url):
    if not url:
        raise RuntimeError("No database URL provided. Set DATABASE_URL or pass --url")

    parsed = urlparse(url)
    if parsed.scheme.startswith("sqlite"):
        db_path = parsed.path
        if not db_path:
            raise RuntimeError("SQLite URL is missing a path")
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        return conn, "sqlite"

    if parsed.scheme.startswith("mysql"):
        host = parsed.hostname or os.getenv("MYSQL_HOST", "127.0.0.1")
        port = parsed.port or int(os.getenv("MYSQL_PORT", "3306"))
        user = parsed.username or os.getenv("MYSQL_USER", "")
        password = parsed.password or os.getenv("MYSQL_PASSWORD", "")
        database = parsed.path.lstrip("/") or os.getenv("MYSQL_DATABASE", "")
        if not user or not password or not database:
            raise RuntimeError("MySQL URL is missing credentials or database")
        conn = pymysql.connect(
            host=host,
            port=port,
            user=user,
            password=password,
            database=database,
            charset="utf8mb4",
            cursorclass=pymysql.cursors.DictCursor,
        )
        return conn, "mysql"

    raise RuntimeError(f"Unsupported database URL scheme: {parsed.scheme}")


def get_column_names(conn, dialect, table_name):
    if dialect == "sqlite":
        rows = conn.execute(f"PRAGMA table_info({table_name})").fetchall()
        return {row[1] for row in rows}
    rows = conn.execute(f"SHOW COLUMNS FROM `{table_name}`").fetchall()
    return {row["Field"] for row in rows}


def normalize_text(value):
    if value is None:
        return ""
    return str(value).strip().lower()


def looks_like_bot(username, email):
    combined = f"{normalize_text(username)} {normalize_text(email)}"
    for token in BOT_PATTERNS:
        if re.search(rf"(^|[^a-z0-9]){re.escape(token)}([^a-z0-9]|$)", combined):
            return True
    return False


def build_target_query(columns, dialect):
    # The app typically uses `is_active` and `is_deleted`; older schemas may differ.
    select_parts = ["id", "username", "email"]
    if "is_active" in columns:
        select_parts.append("is_active")
    if "is_deleted" in columns:
        select_parts.append("is_deleted")
    if "total_uploads" in columns:
        select_parts.append("total_uploads")
    if "user_total_received_listenings" in columns:
        select_parts.append("user_total_received_listenings")
    if "user_total_given_listenings" in columns:
        select_parts.append("user_total_given_listenings")
    if "profile_interactions" in columns:
        select_parts.append("profile_interactions")
    if "track_interactions" in columns:
        select_parts.append("track_interactions")
    if "is_admin" in columns:
        select_parts.append("is_admin")

    select_sql = ", ".join(select_parts)
    return f"SELECT {select_sql} FROM user"


def fetch_candidates(conn, dialect, columns):
    sql = build_target_query(columns, dialect)
    if dialect == "sqlite":
        rows = conn.execute(sql).fetchall()
    else:
        with conn.cursor() as cursor:
            cursor.execute(sql)
            rows = cursor.fetchall()

    candidates = []
    for row in rows:
        if dialect == "sqlite":
            row_dict = dict(row)
        else:
            row_dict = dict(row)

        username = row_dict.get("username") or ""
        email = row_dict.get("email") or ""

        if not looks_like_bot(username, email):
            continue

        if "is_admin" in row_dict and row_dict.get("is_admin") in (1, True):
            continue
        if "is_active" in row_dict and row_dict.get("is_active") in (0, False):
            continue
        if "is_deleted" in row_dict and row_dict.get("is_deleted") in (1, True):
            continue

        # Conservative low-activity rule: no uploads and no visible interactions
        uploads = row_dict.get("total_uploads") or 0
        received = row_dict.get("user_total_received_listenings") or 0
        given = row_dict.get("user_total_given_listenings") or 0
        profile_interactions = row_dict.get("profile_interactions") or 0
        track_interactions = row_dict.get("track_interactions") or 0
        if uploads or received or given or profile_interactions or track_interactions:
            continue

        candidates.append(row_dict)

    return candidates


def apply_deactivation(conn, dialect, candidates):
    if not candidates:
        print("No matching junk/bot accounts found.")
        return 0

    count = 0
    for row in candidates:
        user_id = row["id"]
        username = row.get("username") or f"deleted_user_{user_id}"
        email = row.get("email") or f"deleted_{user_id}@deleted.musicchain.local"

        if dialect == "sqlite":
            conn.execute(
                "UPDATE user SET is_active = 0, is_deleted = 1, username = ?, email = ? WHERE id = ?",
                (f"deleted_user_{user_id}", f"deleted_{user_id}@deleted.musicchain.local", user_id),
            )
        else:
            with conn.cursor() as cursor:
                cursor.execute(
                    "UPDATE user SET is_active = 0, is_deleted = 1, username = %s, email = %s WHERE id = %s",
                    (f"deleted_user_{user_id}", f"deleted_{user_id}@deleted.musicchain.local", user_id),
                )
        count += 1

    if dialect == "sqlite":
        conn.commit()
    else:
        conn.commit()

    return count


def main():
    args = parse_args()
    try:
        conn, dialect = get_connection(args.url)
    except Exception as exc:
        print(f"Failed to connect: {exc}", file=sys.stderr)
        return 2

    try:
        columns = get_column_names(conn, dialect, "user")
        candidates = fetch_candidates(conn, dialect, columns)
    except Exception as exc:
        print(f"Failed to inspect user table: {exc}", file=sys.stderr)
        return 2

    if not candidates:
        print("No matching junk/bot accounts found.")
        return 0

    print(f"Found {len(candidates)} suspicious account(s):")
    for row in candidates:
        print(f"- id={row['id']} username={row.get('username')} email={row.get('email')}")

    if not args.apply:
        print("Dry run only. Re-run with --apply to deactivate them.")
        return 0

    changed = apply_deactivation(conn, dialect, candidates)
    print(f"Deactivated {changed} account(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
