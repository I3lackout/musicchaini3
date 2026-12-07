#!/usr/bin/env python3
"""
Small helper CLI to inspect or initialize the MusicChain DB configuration.

Usage examples:
  python tools/db_helper.py show
  python tools/db_helper.py show --uri sqlite:///musicchain.db
  python tools/db_helper.py create --uri sqlite:///musicchain.db
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Tuple


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Inspect or initialize the MusicChain database.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--uri",
        help=(
            "Override DATABASE_URL for this run "
            "(e.g. sqlite:///musicchain.db or mysql+pymysql://user:pass@host/db)"
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    show = sub.add_parser("show", help="Print the resolved SQLAlchemy configuration.")
    show.set_defaults(func=cmd_show)

    create = sub.add_parser("create", help="Run db.create_all() on the chosen database.")
    create.add_argument(
        "--echo",
        action="store_true",
        help="Temporarily enable SQLALCHEMY_ECHO to see emitted statements.",
    )
    create.set_defaults(func=cmd_create)

    return parser


def load_app(uri_override: str | None) -> Tuple["Flask", "SQLAlchemy"]:
    if uri_override:
        os.environ["DATABASE_URL"] = uri_override

    # Import lazily so the env override (if any) is visible to app.py.
    from app import app
    from extensions import db

    if uri_override:
        app.config["SQLALCHEMY_DATABASE_URI"] = uri_override

    return app, db


def cmd_show(args: argparse.Namespace, app, db) -> int:
    uri = app.config.get("SQLALCHEMY_DATABASE_URI", "<not-set>")
    print("Resolved SQLALCHEMY_DATABASE_URI:", uri)
    print("Session directory:", app.config.get("SESSION_FILE_DIR") or "<default>")
    print("SQLALCHEMY_ENGINE_OPTIONS:", app.config.get("SQLALCHEMY_ENGINE_OPTIONS"))
    print("SQLALCHEMY_ECHO:", app.config.get("SQLALCHEMY_ECHO", False))

    sqlite_path = _maybe_sqlite_path(uri)
    if sqlite_path:
        print("SQLite file location:", sqlite_path)

    return 0


def cmd_create(args: argparse.Namespace, app, db) -> int:
    if getattr(args, "echo", False):
        app.config["SQLALCHEMY_ECHO"] = True

    sqlite_path = _maybe_sqlite_path(app.config.get("SQLALCHEMY_DATABASE_URI"))
    if sqlite_path:
        Path(sqlite_path).parent.mkdir(parents=True, exist_ok=True)

    with app.app_context():
        db.create_all()

    print("✅ db.create_all() completed.")
    if sqlite_path:
        print(f"   → SQLite database path: {sqlite_path}")

    return 0


def _maybe_sqlite_path(uri: str | None) -> str | None:
    if not uri or not uri.startswith("sqlite:///"):
        return None
    raw = uri.replace("sqlite:///", "", 1)
    if raw == ":memory:":
        return raw
    return str(Path(raw).expanduser().resolve())


def main(argv: list[str]) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    app, db = load_app(args.uri)
    return args.func(args, app, db)


if __name__ == "__main__":  # pragma: no cover - CLI entrypoint
    raise SystemExit(main(sys.argv[1:]))
