"""Isolated test harness for the Economics module.

The production app imports several optional Flask extensions. For these unit
tests we only need the shared SQLAlchemy extension, so missing optional modules
are stubbed before ``extensions`` is imported.
"""

from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def _ensure_module(name: str, force: bool = False, **attributes):
    if not force:
        try:
            if importlib.util.find_spec(name) is not None:
                importlib.import_module(name)
                return
        except Exception:
            pass
    module = types.ModuleType(name)
    for key, value in attributes.items():
        setattr(module, key, value)
    sys.modules[name] = module


class _CSRFProtectStub:
    def __init__(self, app=None):
        self.app = app

    def init_app(self, app):
        self.app = app

    def exempt(self, target):
        return target


class _MailStub:
    def __init__(self, app=None):
        self.app = app

    def init_app(self, app):
        self.app = app


_ensure_module("flask_wtf", CSRFProtect=_CSRFProtectStub)
_ensure_module("flask_mail", Mail=_MailStub)
class _DummyCodec:
    def encode(self, obj):
        return b""
    def decode(self, b):
        return {}

class _DummyMsgspecMod:
    Encoder = _DummyCodec
    Decoder = _DummyCodec

_ensure_module("msgspec", force=True, msgpack=_DummyMsgspecMod, json=_DummyMsgspecMod)
_ensure_module("msgspec._core", force=True)

from flask import Flask  # noqa: E402
from sqlalchemy import BigInteger, Column, Table  # noqa: E402

from extensions import db  # noqa: E402
from economics.models import ECONOMICS_TABLES  # noqa: E402

try:  # Register the real User/Track/Bridge tables so resource tests use the same models.
    import blockchain_models  # noqa: F401,E402
    import hybrid_bridge_models  # noqa: F401,E402
    from routes.track.track_routes import Playlist  # noqa: F401,E402
except Exception:  # pragma: no cover - only for very stripped environments
    Table(
        "user",
        db.metadata,
        Column("id", BigInteger, primary_key=True),
        extend_existing=True,
    )


@pytest.fixture()
def app():
    application = Flask(__name__)
    application.config.update(
        SQLALCHEMY_DATABASE_URI="sqlite:///:memory:",
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SECRET_KEY="economics-test",
        TESTING=True,
    )
    db.init_app(application)

    with application.app_context():
        test_tables = list(ECONOMICS_TABLES)
        for name in ("user", "track", "playlists", "ix3_swap_log", "bridge_transaction", "tradehistory", "music_chain_log"):
            table = db.metadata.tables.get(name)
            if table is not None:
                test_tables.append(table)
        db.metadata.create_all(bind=db.engine, tables=test_tables)
        yield application
        db.session.remove()
        db.metadata.drop_all(bind=db.engine, tables=test_tables)


@pytest.fixture()
def session(app):
    return db.session
