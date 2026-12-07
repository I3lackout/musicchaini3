"""Tests for membership + triad role badges rendered next to usernames."""

from pathlib import Path
from types import SimpleNamespace

from flask import Flask
from jinja2 import Environment, FileSystemLoader
from markupsafe import Markup

from routes.helpers.user_badges import (
    get_user_badge_and_role,
    render_user_badges,
)


def _make_user(**kwargs):
    defaults = {
        "id": 1,
        "username": "alice",
        "badge": "Gold",
        "total_uploads": 0,
        "total_sent_interactions": 0,
        "track_interactions": 0,
        "profile_interactions": 0,
        "pinteraction_balance": 0,
        "tinteraction_balance": 0,
        "total_available_interaction_balance": 0,
        "user_total_given_listenings": 0,
        "user_total_received_listenings": 0,
        "total_playtime_given": 0,
        "total_playtime_combined": 0,
        "user_total_given_playtime": 0,
        "user_total_received_playtime": 0,
        "role_in_music_industry": None,
        "label": None,
        "wallet_address": None,
    }
    defaults.update(kwargs)
    return SimpleNamespace(**defaults)


def test_render_user_badges_for_activist_creator_contributor(monkeypatch):
    import routes.helpers.helpers_complete as hc

    monkeypatch.setattr(hc, "_count_user_uploads", lambda u: int(getattr(u, "total_uploads", 0) or 0))

    activist = _make_user(username="act1", badge="Iron", total_uploads=0, user_total_given_listenings=3)
    creator = _make_user(username="cre1", badge="Gold-User", total_uploads=2, user_total_given_listenings=0)
    contributor = _make_user(username="con1", badge="Diamond", total_uploads=2, total_sent_interactions=5)

    act_html = str(render_user_badges(activist))
    assert "Iron" in act_html
    assert "Activist" in act_html
    assert "mc-role-activist" in act_html

    cre_html = str(render_user_badges(creator))
    assert "Gold" in cre_html
    assert "Creator" in cre_html
    assert "mc-role-creator" in cre_html

    con_html = str(render_user_badges(contributor))
    assert "Diamond" in con_html
    assert "Contributor" in con_html
    assert "mc-role-contributor" in con_html


def test_render_user_badges_ignores_empty_and_unknown():
    assert render_user_badges(None) == Markup("")
    assert render_user_badges("") == Markup("")
    assert render_user_badges("Unknown") == Markup("")
    assert render_user_badges("N/A") == Markup("")


def test_render_user_badges_uses_request_cache(monkeypatch):
    import routes.helpers.user_badges as umod
    import routes.helpers.helpers_complete as hc

    monkeypatch.setattr(hc, "_count_user_uploads", lambda u: int(getattr(u, "total_uploads", 0) or 0))

    fake_user = _make_user(username="cached_user", badge="Silver", total_uploads=1)
    lookups = {"count": 0}

    def fake_lookup(username):
        lookups["count"] += 1
        return fake_user if username == "cached_user" else None

    monkeypatch.setattr(umod, "_lookup_user_by_username", fake_lookup)

    app = Flask(__name__)
    app.jinja_env.globals["render_user_badges"] = render_user_badges

    with app.test_request_context("/"):
        first = get_user_badge_and_role("cached_user")
        second = get_user_badge_and_role("cached_user")
        assert first == second
        assert lookups["count"] == 1


def test_updated_templates_compile_cleanly():
    templates_dir = Path(__file__).resolve().parents[2] / "templates"
    env = Environment(loader=FileSystemLoader(str(templates_dir)))
    env.globals["render_user_badges"] = render_user_badges
    env.globals["_"] = lambda key, **kw: key
    env.globals["url_for"] = lambda endpoint, **kw: f"/{endpoint}"

    updated_templates = [
        "listenings.html",
        "listeneds.html",
        "musicchain.html",
        "stream.html",
        "tracklikenings.html",
        "likedtracks.html",
        "boostings.html",
        "boosted.html",
        "trackfollowings.html",
        "track_followed.html",
        "downloadings.html",
        "downloaded.html",
        "commentings.html",
        "commented.html",
        "user_commentings.html",
        "user_track_listenings.html",
        "user_track_likenings.html",
        "user_track_boostings.html",
        "user_track_followings.html",
        "user_track_downloadings.html",
        "user_track_commentings.html",
        "PInteractions.html",
        "SInteractions.html",
        "TInteractions.html",
        "analytics/general.html",
        "user.html",
        "profilefollowers.html",
        "profilefollowings.html",
        "profile_follows.html",
    ]
    for rel_path in updated_templates:
        source = (templates_dir / rel_path).read_text(encoding="utf-8")
        env.parse(source)
