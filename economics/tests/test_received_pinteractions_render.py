"""Tests for Received PIAs (PInteractions) hydration and profile template rendering."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

from jinja2 import Environment, FileSystemLoader

import blockchain_models as models
from extensions import db
from routes.user.user_routes import _profile_received_pinteractions


def _extract_received_section(user_html_source: str) -> str:
    start = user_html_source.index('<div id="pinteraction-received-section"')
    end = user_html_source.index("</div>\n{% if user.biography", start)
    return user_html_source[start : end + len("</div>")]


def test_profile_received_pinteractions_hydrates_sender_and_timestamp(app):
    models.PInteraction.__table__.create(db.engine, checkfirst=True)

    target = models.User(
        id=10,
        username="I3LACKOUT",
        email="target@example.test",
        password_hash="x",
    )
    sender_a = models.User(
        id=11,
        username="alice_fan",
        email="alice@example.test",
        password_hash="x",
        badge="Gold",
    )
    sender_b = models.User(
        id=12,
        username="bob_creator",
        email="bob@example.test",
        password_hash="x",
        badge="Silver",
    )
    db.session.add_all([target, sender_a, sender_b])
    db.session.flush()

    rows = [
        models.PInteraction(
            id=1,
            user_id=sender_a.id,
            target_user_id=target.id,
            interaction_type="inspire",
            timestamp=datetime(2026, 11, 15, 18, 0),
        ),
        models.PInteraction(
            id=2,
            user_id=sender_b.id,
            target_user_id=target.id,
            interaction_type="hugg",
            timestamp=datetime(2026, 11, 14, 12, 30),
        ),
        models.PInteraction(
            id=3,
            user_id=9999,
            target_user_id=target.id,
            interaction_type="mindblown",
            timestamp=datetime(2026, 11, 13, 9, 15),
        ),
        models.PInteraction(
            id=4,
            user_id=None,
            target_user_id=target.id,
            interaction_type="stalk",
            timestamp=None,
        ),
    ]
    db.session.add_all(rows)
    db.session.flush()
    db.session.execute(
        models.PInteraction.__table__.update()
        .where(models.PInteraction.__table__.c.id == 4)
        .values(timestamp=None)
    )
    db.session.commit()

    hydrated = _profile_received_pinteractions(target)
    by_type = {p.interaction_type: p for p in hydrated}
    assert set(by_type) == {"inspire", "hugg", "mindblown", "stalk"}

    assert by_type["inspire"].sender_username == "alice_fan"
    assert by_type["inspire"].sender_user_id == sender_a.id
    assert by_type["inspire"].sender_user.id == sender_a.id
    assert by_type["inspire"].display_timestamp == "2026-11-15"

    assert by_type["hugg"].sender_username == "bob_creator"
    assert by_type["hugg"].display_timestamp == "2026-11-14"

    # Missing user row and NULL timestamp fall back gracefully instead of empty strings
    assert by_type["mindblown"].sender_user is None
    assert by_type["mindblown"].sender_username == "user-9999"
    assert by_type["mindblown"].display_timestamp == "2026-11-13"

    assert by_type["stalk"].sender_username == "Unknown"
    assert by_type["stalk"].display_timestamp == "—"


def test_user_template_renders_received_pia_data_and_app_uses_helper():
    root = Path(__file__).resolve().parents[2]
    user_html = (root / "templates" / "user.html").read_text(encoding="utf-8")
    snippet = _extract_received_section(user_html)

    env = Environment(loader=FileSystemLoader(str(root / "templates")))
    env.globals["_"] = lambda key, **kw: key
    env.globals["url_for"] = lambda endpoint, **kw: f"/{endpoint}?u={kw.get('username', '')}&id={kw.get('user_id', '')}"
    env.globals["render_user_badges"] = lambda who: f"[BADGE:{getattr(who, 'username', who)}]"

    template = env.from_string(snippet)

    # 1. Hydrated item (from _profile_received_pinteractions)
    p1 = SimpleNamespace(
        user_id=11,
        interaction_type="inspire",
        timestamp=datetime(2026, 11, 15, 18, 0),
        display_timestamp="2026-11-15",
        sender_username="alice_fan",
        sender_user_id=11,
        sender_user=SimpleNamespace(id=11, username="alice_fan"),
    )
    # 2. Unhydrated ORM-like item (even if only sender_user + timestamp exist)
    p2 = SimpleNamespace(
        user_id=12,
        interaction_type="favourite",
        timestamp=datetime(2026, 11, 14, 10, 0),
        sender_user=SimpleNamespace(id=12, username="bob_creator"),
    )
    # 3. Missing/deleted sender
    p3 = SimpleNamespace(
        user_id=9999,
        interaction_type="mindblown",
        timestamp=datetime(2026, 11, 13, 9, 0),
        display_timestamp="2026-11-13",
        sender_username="user-9999",
        sender_user_id=9999,
        sender_user=None,
    )

    rendered = template.render(
        user=SimpleNamespace(id=10, username="I3LACKOUT"),
        received_pinteractions=[p1, p2, p3],
    )

    assert "2026-11-15" in rendered
    assert "Inspire" in rendered
    assert "alice_fan" in rendered
    assert "[BADGE:alice_fan]" in rendered

    assert "2026-11-14" in rendered
    assert "Favourite" in rendered
    assert "bob_creator" in rendered
    assert "[BADGE:bob_creator]" in rendered

    assert "2026-11-13" in rendered
    assert "Mindblown" in rendered
    assert "user-9999" in rendered

    # app.py's /user/<username> route must use the shared hydration helper
    app_source = (root / "app.py").read_text(encoding="utf-8")
    assert "received_pinteractions = _profile_received_pinteractions(profile_user)" in app_source
