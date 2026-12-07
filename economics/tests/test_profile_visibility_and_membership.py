"""Tests for audience-configurable profile membership & non-private economics visibility."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pytest
from flask import Flask
from flask_login import LoginManager, login_user
from jinja2 import Environment, FileSystemLoader

import blockchain_models as models
from extensions import db
from musicchain.models.test_pilot_store import TestPilotContribution as PilotContribution
from routes.helpers.profile_visibility import (
    AUDIENCE_ROLES,
    VISIBILITY_KEYS,
    effective_visibility_for_viewer,
    get_user_visibility_prefs,
    parse_visibility_form,
    save_user_visibility_prefs,
)
from routes.i3ank.i3ank_routes import i3ank_bp
from routes.user.profile_routes import profile_bp


@pytest.fixture()
def visibility_db(app):
    for model in (
        models.BlockModel,
        models.TransactionModel,
        models.TInteraction,
        PilotContribution,
        models.UserProfileVisibilityPreference,
    ):
        model.__table__.create(db.engine, checkfirst=True)
    return app


def _seed_subject_and_viewers():
    subject = models.User(
        id=1,
        username="sol_creator",
        email="sol@example.test",
        password_hash="test",
        badge="Silver",
        tier="Silver",
        tier_history={"legacy": {"Silver": "2025-01-01"}},
        signed_up_at=datetime(2025, 1, 1),
        money_balance=987.65,
        money_usd_balance=1234.56,
        mccc_balance=42.0,
        total_uploads=3,
        total_sent_interactions=12,
    )
    activist = models.User(
        id=2,
        username="act_viewer",
        email="act@example.test",
        password_hash="test",
        badge="Iron",
        total_uploads=0,
        user_total_given_listenings=8,
    )
    contributor = models.User(
        id=3,
        username="con_viewer",
        email="con@example.test",
        password_hash="test",
        badge="Gold",
        total_uploads=2,
        total_sent_interactions=15,
    )
    creator = models.User(
        id=4,
        username="cre_viewer",
        email="cre@example.test",
        password_hash="test",
        badge="Bronze",
        total_uploads=4,
        total_sent_interactions=0,
        user_total_given_listenings=0,
    )
    db.session.add_all([subject, activist, contributor, creator])
    db.session.add(
        models.TransactionModel(
            id=1,
            user_id=subject.id,
            block=models.BlockModel(index=1, block_type="listenings"),
            tx_type="listen_summary",
            timestamp=datetime(2025, 1, 2),
            data=json.dumps(
                {
                    "delta_playtime": 1200 * 600,
                    "membership_economics_snapshot": {
                        "thermodynamic_field_projection": {
                            "state_before_event": {"heat_state": "hot", "pressure_final": 0.5}
                        }
                    },
                }
            ),
        )
    )
    db.session.add(
        models.TInteraction(
            id=1,
            user_id=subject.id,
            track_id=1,
            interaction_type="like",
            timestamp=datetime(2025, 1, 2),
            data={"economic_snapshot": True},
        )
    )
    db.session.commit()
    return subject, activist, contributor, creator


def test_default_visibility_is_public_across_all_three_levels(visibility_db):
    subject, activist, contributor, creator = _seed_subject_and_viewers()
    prefs = get_user_visibility_prefs(subject.id)
    assert prefs["general_mode"] == "public_all"
    for role in AUDIENCE_ROLES:
        assert prefs["audiences"][role] == {key: True for key in VISIBILITY_KEYS}

    for viewer in (activist, contributor, creator):
        vis = effective_visibility_for_viewer(subject, viewer)
        assert not vis["is_owner"]
        assert vis["next_tier"] is True
        assert vis["stage_xp"] is True
        assert vis["public_economics"] is True


def test_custom_per_audience_visibility_and_presets(visibility_db):
    subject, activist, contributor, creator = _seed_subject_and_viewers()

    saved = save_user_visibility_prefs(
        subject.id,
        {
            "general_mode": "custom",
            "audiences": {
                "activist": {"next_tier": True, "stage_xp": False, "public_economics": False},
                "contributor": {"next_tier": True, "stage_xp": True, "public_economics": False},
                "creator": {"next_tier": True, "stage_xp": True, "public_economics": True},
            },
        },
    )
    assert saved["general_mode"] == "custom"

    act_vis = effective_visibility_for_viewer(subject, activist)
    assert act_vis["viewer_role"] == "activist"
    assert act_vis["next_tier"] is True
    assert act_vis["stage_xp"] is False
    assert act_vis["public_economics"] is False

    con_vis = effective_visibility_for_viewer(subject, contributor)
    assert con_vis["viewer_role"] == "contributor"
    assert con_vis["next_tier"] is True
    assert con_vis["stage_xp"] is True
    assert con_vis["public_economics"] is False

    cre_vis = effective_visibility_for_viewer(subject, creator)
    assert cre_vis["viewer_role"] == "creator"
    assert cre_vis["next_tier"] is True
    assert cre_vis["stage_xp"] is True
    assert cre_vis["public_economics"] is True

    # Switching back to a general preset applies uniformly across all three audiences.
    preset_saved = save_user_visibility_prefs(
        subject.id, {"general_mode": "tier_only", "apply_preset": True}
    )
    assert preset_saved["general_mode"] == "tier_only"
    for role in AUDIENCE_ROLES:
        assert preset_saved["audiences"][role] == {
            "next_tier": False,
            "stage_xp": False,
            "public_economics": False,
        }


def _setup_test_auth(app: Flask) -> None:
    """Attach LoginManager user loader and test login endpoint compatible with Flask-Session."""
    LoginManager(app).user_loader(lambda uid: db.session.get(models.User, int(uid)))

    if "_test_login_user" not in app.view_functions:

        @app.get("/_test_login/<int:uid>")
        def _test_login_user(uid: int):
            user = db.session.get(models.User, uid)
            assert user is not None
            login_user(user)
            return "ok"


def _login_client(app: Flask, user_id: int):
    client = app.test_client()
    resp = client.get(f"/_test_login/{user_id}")
    assert resp.status_code == 200
    return client


def test_profile_membership_api_enforces_audience_permissions_and_excludes_private_balances(
    visibility_db, monkeypatch
):
    subject, activist, contributor, creator = _seed_subject_and_viewers()
    monkeypatch.setattr(
        models,
        "collect_membership_stats",
        lambda user_id: {"uploads": 3, "interactions": 100, "playtime": 720000},
    )

    save_user_visibility_prefs(
        subject.id,
        {
            "general_mode": "custom",
            "audiences": {
                "activist": {"next_tier": True, "stage_xp": False, "public_economics": False},
                "contributor": {"next_tier": True, "stage_xp": True, "public_economics": False},
                "creator": {"next_tier": False, "stage_xp": False, "public_economics": False},
            },
        },
    )

    _setup_test_auth(visibility_db)
    visibility_db.register_blueprint(i3ank_bp)

    # 1. Activist sees next_tier + progress_pct, NOT exact XP totals or economics
    act_client = _login_client(visibility_db, activist.id)
    resp = act_client.get(f"/api/ithree/profile-membership/{subject.username}")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["visibility"]["viewer_role"] == "activist"
    assert data["upgrade_check"]["next_tier"] == "Gold"
    assert isinstance(data["upgrade_check"]["xp_requirement"]["progress_pct"], float)
    assert "total_xp" not in data["upgrade_check"]["xp_requirement"]
    assert "target_xp" not in data["upgrade_check"]["xp_requirement"]
    assert data["activity_preview"] is None
    assert data["public_economics"] is None

    # Non-owner cannot spoof owner preview query parameter
    spoof = act_client.get(f"/api/ithree/profile-membership/{subject.username}?as_role=contributor")
    assert spoof.get_json()["activity_preview"] is None

    # 2. Contributor sees Stage XP + Library Thermal XP, NOT public_economics
    con_client = _login_client(visibility_db, contributor.id)
    resp = con_client.get(f"/api/ithree/profile-membership/{subject.username}")
    data = resp.get_json()
    assert data["visibility"]["viewer_role"] == "contributor"
    assert data["upgrade_check"]["xp_requirement"]["total_xp"] > 0
    assert data["upgrade_check"]["xp_requirement"]["target_xp"] == 5931
    assert data["activity_preview"]["xp_by_thermal_state"]["hot"] > 0
    assert data["public_economics"] is None

    # 3. Creator was demarked completely (tier_only) -> nothing beyond current tier
    cre_client = _login_client(visibility_db, creator.id)
    resp = cre_client.get(f"/api/ithree/profile-membership/{subject.username}")
    data = resp.get_json()
    assert data["visibility"]["viewer_role"] == "creator"
    assert data["upgrade_check"] is None
    assert data["activity_preview"] is None
    assert data["public_economics"] is None

    # 4. Owner sees all 3 levels (including non-private economics, never cash/money balances)
    #    and can preview as activist.
    owner_client = _login_client(visibility_db, subject.id)
    resp = owner_client.get(f"/api/ithree/profile-membership/{subject.username}")
    data = resp.get_json()
    assert data["visibility"]["is_owner"] is True
    assert data["public_economics"]["stage_listening_hours"] == 200.0
    assert data["public_economics"]["tier_multipliers"]["mccc_listener"] == 1.7
    serialized = json.dumps(data)
    assert "987.65" not in serialized
    assert "1234.56" not in serialized
    assert "money_balance" not in serialized

    preview_resp = owner_client.get(f"/api/ithree/profile-membership/{subject.username}?as_role=activist")
    preview_data = preview_resp.get_json()
    assert preview_data["visibility"]["preview_role"] == "activist"
    assert preview_data["activity_preview"] is None
    assert "total_xp" not in preview_data["upgrade_check"]["xp_requirement"]


def test_settings_api_and_form_save_mark_and_demark(visibility_db):
    subject, *_ = _seed_subject_and_viewers()
    _setup_test_auth(visibility_db)
    visibility_db.register_blueprint(profile_bp)
    client = _login_client(visibility_db, subject.id)

    get_resp = client.get("/api/settings/profile-visibility")
    assert get_resp.status_code == 200
    assert get_resp.get_json()["general_mode"] == "public_all"

    post_resp = client.post(
        "/api/settings/profile-visibility",
        json={
            "general_mode": "custom",
            "audiences": {
                "activist": {"next_tier": True, "stage_xp": False, "public_economics": False},
                "contributor": {"next_tier": True, "stage_xp": True, "public_economics": True},
                "creator": {"next_tier": False, "stage_xp": False, "public_economics": False},
            },
        },
    )
    assert post_resp.status_code == 200
    body = post_resp.get_json()
    assert body["ok"] is True
    assert body["general_mode"] == "custom"
    assert body["audiences"]["activist"]["stage_xp"] is False
    assert body["audiences"]["contributor"]["public_economics"] is True
    assert body["audiences"]["creator"]["next_tier"] is False

    # Form POST /settings/profile-visibility persists marked/demarked checkboxes
    form_resp = client.post(
        "/settings/profile-visibility",
        data={
            "general_mode": "custom",
            "audiences.activist.next_tier": "1",
            "audiences.contributor.next_tier": "1",
            "audiences.contributor.stage_xp": "1",
            "next_url": "/settings/creator_identity#profile-visibility-settings",
        },
        follow_redirects=False,
    )
    assert form_resp.status_code in (302, 303)
    assert form_resp.headers["Location"].endswith("/settings/creator_identity#profile-visibility-settings")
    saved_after_form = get_user_visibility_prefs(subject.id)
    assert saved_after_form["audiences"]["activist"]["stage_xp"] is False
    assert saved_after_form["audiences"]["contributor"]["stage_xp"] is True
    assert saved_after_form["audiences"]["creator"]["next_tier"] is False

    # Omitting next_url falls back cleanly to profile_visibility_settings endpoint
    fallback_resp = client.post(
        "/settings/profile-visibility",
        data={"general_mode": "tier_only"},
        follow_redirects=False,
    )
    assert fallback_resp.status_code in (302, 303)
    assert fallback_resp.headers["Location"].endswith(
        ("/settings/profile-visibility", "/settings/profile_visibility")
    )
    assert get_user_visibility_prefs(subject.id)["general_mode"] == "tier_only"

    # Form parser properly demarks omitted checkboxes
    parsed = parse_visibility_form(
        {
            "general_mode": "custom",
            "audiences.activist.next_tier": "1",
            "audiences.creator.next_tier": "1",
            "audiences.creator.stage_xp": "1",
        }
    )
    assert parsed["audiences"]["activist"] == {
        "next_tier": True,
        "stage_xp": False,
        "public_economics": False,
    }
    assert parsed["audiences"]["contributor"] == {
        "next_tier": False,
        "stage_xp": False,
        "public_economics": False,
    }
    assert parsed["audiences"]["creator"] == {
        "next_tier": True,
        "stage_xp": True,
        "public_economics": False,
    }


def test_visibility_and_creator_identity_templates_compile_cleanly():
    templates_dir = Path(__file__).resolve().parents[2] / "templates"
    env = Environment(loader=FileSystemLoader(str(templates_dir)))
    env.globals["_"] = lambda key, **kw: key
    env.globals["url_for"] = lambda endpoint, **kw: f"/{endpoint}"
    env.globals["safe_url_for"] = lambda endpoint, **kw: f"/{endpoint}"
    env.globals["csrf_token"] = lambda: "test-csrf"

    for rel_path in (
        "partials/profile_visibility_settings.html",
        "partials/settings_index_summary.html",
        "partials/settings_subnav.html",
        "settings.html",
        "settings_creator_identity.html",
        "settings_profile_visibility.html",
        "user.html",
        "MusicChain_user.html",
    ):
        source = (templates_dir / rel_path).read_text(encoding="utf-8")
        env.parse(source)

    # Confirm the visibility section sits after the MC-I3 verification panel in settings_creator_identity.html
    cid_source = (templates_dir / "settings_creator_identity.html").read_text(encoding="utf-8")
    assert cid_source.index("partials/creator_identity_panel.html") < cid_source.index(
        "partials/profile_visibility_settings.html"
    )

    # Confirm 04 Economics Analytics slide includes the Membership XP charts mount
    user_source = (templates_dir / "user.html").read_text(encoding="utf-8")
    slide3_start = user_source.index('data-profile-slide="3"')
    slide4_start = user_source.index('data-profile-slide="4"', slide3_start)
    slide3_html = user_source[slide3_start:slide4_start]
    assert 'id="profileMembershipXpCharts"' in slide3_html
    assert "data-profile-mxp-charts" in slide3_html

    # Confirm Jump Back to Top is removed from first profile view / mid-sections and sits only at bottom
    for mid_id in ("Jump-One", "Jump-Two", "Jump-Three"):
        assert mid_id not in user_source
    assert user_source.index('id="Jump-To-Top"') > user_source.index('id="followers-section"')
    perspectives_js = (
        Path(__file__).resolve().parents[2] / "static" / "js" / "profile_perspectives.js"
    ).read_text(encoding="utf-8")
    assert "Jump-Three" not in perspectives_js

    mc_user_source = (templates_dir / "MusicChain_user.html").read_text(encoding="utf-8")
    assert mc_user_source.count('data-i18n="MusicChain_user.jump_back_to_top"') == 1
    assert mc_user_source.index('data-i18n="MusicChain_user.jump_back_to_top"') > mc_user_source.index(
        'id="kai-chat-section"'
    )


def test_creator_identity_route_renders_visibility_after_mci3_panel(visibility_db, monkeypatch):
    import routes.user.profile_routes as profile_routes_mod

    subject, *_ = _seed_subject_and_viewers()
    save_user_visibility_prefs(subject.id, {"general_mode": "progress_xp"})
    _setup_test_auth(visibility_db)
    visibility_db.register_blueprint(profile_bp)

    templates_dir = Path(__file__).resolve().parents[2] / "templates"
    env = Environment(loader=FileSystemLoader(str(templates_dir)))
    env.globals["_"] = lambda key, **kw: key
    env.globals["url_for"] = lambda endpoint, **kw: f"/{endpoint}"
    env.globals["safe_url_for"] = lambda endpoint, **kw: f"/{endpoint}"
    env.globals["csrf_token"] = lambda: "test-csrf"

    def _render_panels(template_name, **ctx):
        assert template_name == "settings_creator_identity.html"
        mci3_html = env.get_template("partials/creator_identity_panel.html").render(**ctx)
        vis_html = env.get_template("partials/profile_visibility_settings.html").render(**ctx)
        return mci3_html + "\n" + vis_html

    monkeypatch.setattr(profile_routes_mod, "render_template", _render_panels)

    client = _login_client(visibility_db, subject.id)
    resp = client.get("/settings/creator_identity")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    mci3_idx = html.index("creator-identity-panel")
    vis_idx = html.index("profile-visibility-settings")
    assert mci3_idx < vis_idx
    assert "Profile &amp; Membership Visibility" in html
    assert 'value="progress_xp"' in html
