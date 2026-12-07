"""Normalize resource + playtime rows for continuity vault and Me³r views."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any


def _playtime_stats_without_flask(user_id: int, user: Any | None = None) -> dict[str, float | int]:
    """Query playtime via pymysql when Flask app context is unavailable."""
    import pymysql

    project_root = Path(__file__).resolve().parents[2]
    try:
        from dotenv import load_dotenv

        load_dotenv(project_root / ".env")
    except ImportError:
        pass

    conn = pymysql.connect(
        host=os.getenv("MYSQL_HOST", os.getenv("DB_HOST", "127.0.0.1")),
        user=os.getenv("MYSQL_USER", os.getenv("DB_USER")),
        password=os.getenv("MYSQL_PASSWORD", os.getenv("DB_PASSWORD", "")),
        database=os.getenv("MYSQL_DATABASE", os.getenv("DB_NAME", "MusicChainDatabase")),
        charset="utf8mb4",
        connect_timeout=8,
    )
    try:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT COALESCE(SUM(listenings), 0), COALESCE(SUM(playtime), 0)
            FROM user_listening
            WHERE user_id = %s
            """,
            (user_id,),
        )
        given_listenings, given_playtime = cur.fetchone() or (0, 0)
        cur.execute(
            """
            SELECT COALESCE(SUM(ul.listenings), 0), COALESCE(SUM(ul.playtime), 0)
            FROM user_listening ul
            JOIN track t ON ul.track_id = t.id
            WHERE t.user_id = %s AND t.is_deleted = 0
            """,
            (user_id,),
        )
        received_listenings, received_playtime = cur.fetchone() or (0, 0)
    finally:
        conn.close()

    given_listenings = int(given_listenings or 0)
    given_playtime = float(given_playtime or 0)
    received_listenings = int(received_listenings or 0)
    received_playtime = float(received_playtime or 0)

    if user is not None:
        if given_listenings <= 0:
            given_listenings = int(getattr(user, "user_total_given_listenings", 0) or 0)
        if given_playtime <= 0:
            given_playtime = float(getattr(user, "user_total_given_playtime", 0) or 0)
        if received_playtime <= 0:
            received_playtime = float(getattr(user, "user_total_received_playtime", 0) or 0)

    return {
        "total_given_listenings": given_listenings,
        "total_given_playtime": given_playtime,
        "total_received_listenings": received_listenings,
        "total_received_playtime": received_playtime,
    }


def playtime_snapshot_for_user(user) -> dict[str, float | int]:
    user_id = int(getattr(user, "id", 0) or 0)
    try:
        from flask import has_app_context

        if has_app_context():
            from routes.user.listening_stats import listening_stats_for_user

            stats = listening_stats_for_user(user)
        else:
            stats = _playtime_stats_without_flask(user_id, user)
    except RuntimeError:
        stats = _playtime_stats_without_flask(user_id, user)

    return {
        "total_given_listenings": int(stats.get("total_given_listenings") or 0),
        "total_given_playtime": float(stats.get("total_given_playtime") or 0),
        "total_received_listenings": int(stats.get("total_received_listenings") or 0),
        "total_received_playtime": float(stats.get("total_received_playtime") or 0),
    }


def resource_summary_from_dict(resources: dict[str, Any]) -> dict[str, float | int]:
    return {
        "mccc": float(resources.get("mccc_balance") or 0),
        "fuel": float(resources.get("fuel_balance") or 0),
        "gas": float(resources.get("gas_balance") or 0),
        "itc": float(resources.get("itc_balance") or 0),
        "pia": int(resources.get("pinteraction_balance") or 0),
        "tia": int(resources.get("tinteraction_balance") or 0),
    }


def member_row_from_user(user: Any) -> dict[str, Any]:
    playtime = playtime_snapshot_for_user(user)
    track_count = 0
    interactions: dict[str, int] = {}
    try:
        from flask import has_app_context

        if has_app_context():
            from blockchain_models import Track
            from musicchain.continuity.snapshots import capture_interaction_snapshot

            track_count = (
                Track.query.filter_by(user_id=int(getattr(user, "id", 0) or 0), is_deleted=False).count()
            )
            interactions = capture_interaction_snapshot(user)
    except Exception:
        pass
    return {
        "id": int(getattr(user, "id", 0) or 0),
        "username": (getattr(user, "username", "") or "").strip(),
        "email": (getattr(user, "email", "") or "").strip(),
        "mccc": float(getattr(user, "mccc_balance", 0) or 0),
        "fuel": float(getattr(user, "fuel_balance", 0) or 0),
        "gas": float(getattr(user, "gas_balance", 0) or 0),
        "itc": float(getattr(user, "itc_balance", 0) or 0),
        "pia": int(getattr(user, "pinteraction_balance", 0) or 0),
        "tia": int(getattr(user, "tinteraction_balance", 0) or 0),
        "given_playtime": playtime["total_given_playtime"],
        "received_playtime": playtime["total_received_playtime"],
        "given_listenings": playtime["total_given_listenings"],
        "received_listenings": playtime["total_received_listenings"],
        "like_count": int(interactions.get("like_count") or 0),
        "boost_count": int(interactions.get("boost_count") or 0),
        "download_count": int(interactions.get("download_count") or 0),
        "comment_count": int(interactions.get("comment_count") or 0),
        "is_verified": bool(getattr(user, "is_verified", False)),
        "track_count": track_count,
    }


def member_row_from_vault(row: dict[str, Any]) -> dict[str, Any]:
    payload = row.get("payload") or {}
    resources = payload.get("resources") or {}
    summary = payload.get("resource_summary") or resource_summary_from_dict(resources)
    playtime = payload.get("playtime_snapshot") or {}
    interactions = payload.get("interaction_snapshot") or {}
    tracks = payload.get("tracks_snapshot") or []
    return {
        "username": row.get("username") or "",
        "email": row.get("email") or "",
        "mccc": float(summary.get("mccc") or resources.get("mccc_balance") or 0),
        "fuel": float(summary.get("fuel") or resources.get("fuel_balance") or 0),
        "gas": float(summary.get("gas") or resources.get("gas_balance") or 0),
        "itc": float(summary.get("itc") or resources.get("itc_balance") or 0),
        "pia": int(summary.get("pia") or resources.get("pinteraction_balance") or 0),
        "tia": int(summary.get("tia") or resources.get("tinteraction_balance") or 0),
        "given_playtime": float(playtime.get("total_given_playtime") or 0),
        "received_playtime": float(playtime.get("total_received_playtime") or 0),
        "given_listenings": int(playtime.get("total_given_listenings") or 0),
        "received_listenings": int(playtime.get("total_received_listenings") or 0),
        "like_count": int(interactions.get("like_count") or 0),
        "boost_count": int(interactions.get("boost_count") or 0),
        "download_count": int(interactions.get("download_count") or 0),
        "comment_count": int(interactions.get("comment_count") or 0),
        "track_count": len(tracks),
        "restored": bool(row.get("restored_at")),
        "legacy_user_id": row.get("legacy_user_id"),
    }
