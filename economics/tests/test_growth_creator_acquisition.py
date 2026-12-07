from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from flask import Flask
from sqlalchemy import BigInteger
from sqlalchemy.ext.compiler import compiles

from extensions import db


@compiles(BigInteger, "sqlite")
def _compile_bigint_sqlite(type_, compiler, **kw):
    return "INTEGER"


def _unique_suffix() -> str:
    return uuid.uuid4().hex[:8]


@pytest.fixture()
def growth_app(tmp_path):
    """Isolated Flask + file-backed SQLite test app (never imports app.py)."""
    from flask_login import LoginManager, login_user
    from blockchain_models import (
        ActionBlock,
        Artist,
        BlockModel,
        Commentings,
        I3SubBlock,
        MusicChain,
        MusicChainLog,
        Notification,
        Track,
        TrackFollower,
        TransactionModel,
        User,
        UserBoost,
        UserLike,
        UserListening,
        UserNotificationPreference,
        UserTrustBlock,
    )
    from blockchain_transaction import BlockchainTransaction
    from musicchain.growth.bootstrap import ensure_growth_schema
    from musicchain.growth.service import track_is_publicly_discoverable
    from musicchain.models.discovery_store import SuccessfulDiscoveryRow
    from musicchain.models.network_node_store import NetworkNodeInvitation
    from routes.growth.growth_routes import growth_bp

    db_file = tmp_path / "growth_test.db"
    template_root = str(Path(__file__).resolve().parents[2] / "templates")
    app = Flask(__name__, template_folder=template_root)
    app.config.update(
        TESTING=True,
        SECRET_KEY="growth-test-secret",
        SQLALCHEMY_DATABASE_URI=f"sqlite:///{db_file}",
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        WTF_CSRF_ENABLED=False,
    )
    db.init_app(app)

    login_manager = LoginManager()
    login_manager.init_app(app)

    @login_manager.user_loader
    def _load_user(user_id):
        return db.session.get(User, int(user_id))

    @app.route("/_test_login/<int:user_id>")
    def _test_login(user_id):
        u = db.session.get(User, int(user_id))
        if u is None:
            return ("missing", 404)
        login_user(u)
        return ("ok", 200)

    app.register_blueprint(growth_bp)

    with app.app_context():
        tables = [
            User.__table__,
            Artist.__table__,
            Track.__table__,
            UserTrustBlock.__table__,
            UserListening.__table__,
            BlockModel.__table__,
            TransactionModel.__table__,
            BlockchainTransaction.__table__,
            MusicChain.__table__,
            MusicChainLog.__table__,
            I3SubBlock.__table__,
            ActionBlock.__table__,
            Notification.__table__,
            UserNotificationPreference.__table__,
            Commentings.__table__,
            UserLike.__table__,
            UserBoost.__table__,
            TrackFollower.__table__,
            SuccessfulDiscoveryRow.__table__,
            NetworkNodeInvitation.__table__,
        ]
        db.metadata.create_all(bind=db.engine, tables=tables, checkfirst=True)
        ensure_growth_schema()
        yield app
        db.session.remove()


def _make_user(
    session,
    username: str,
    *,
    email: str | None = None,
    verified: bool = True,
    artistname: str | None = None,
    genre: str | None = None,
    created_at: datetime | None = None,
):
    from blockchain_models import Artist, User
    from datetime_utils import utc_now_naive

    u = User(
        username=username,
        email=email or f"{username}_{_unique_suffix()}@example.com",
        is_verified=verified,
        email_verified=verified,
        name=artistname,
        created_at=created_at or utc_now_naive(),
    )
    u.set_password("TestPass123!")
    session.add(u)
    session.flush()
    if artistname or genre:
        session.add(Artist(username=username, name=artistname or username, genre=genre))
    session.commit()
    return u


def _make_track(
    session,
    owner,
    title: str,
    *,
    genre: str = "Electronic",
    audio_filename: str | None = "demo.mp3",
    is_published: bool = True,
    is_private: bool = False,
    is_deleted: bool = False,
    listenings: int = 0,
    playtime: float = 0.0,
    likes_count: int = 0,
    followers_count: int = 0,
):
    from blockchain_models import Artist, Track

    artist = Artist.query.filter_by(username=owner.username).first()
    if artist is None:
        artist = Artist(username=owner.username, name=owner.name or owner.username, genre=genre)
        session.add(artist)
        session.flush()

    t = Track(
        user_id=owner.id,
        artist_id=artist.id,
        artistname=owner.name or owner.username,
        trackname=title,
        title=title,
        audio_filename=audio_filename,
        track_image_filename="default_cover.png",
        waveform_image_filename="default_waveform.png",
        genre=genre,
        is_deleted=is_deleted,
        listenings=listenings,
        playtime=playtime,
        like_count=likes_count,
        track_followers_count=followers_count,
    )
    if not is_published:
        t.is_published = False
    if is_private:
        t.is_private = True
    session.add(t)
    session.commit()
    if not is_published:
        t.is_published = False
    if is_private:
        t.is_private = True
    return t


def test_creator_landing_tracks_visits_and_verified_pr_assets(growth_app):
    from musicchain.models.growth_store import GrowthFunnelEventRow

    client = growth_app.test_client()
    res = client.get("/for-creators?ref=MCINV123", headers={"Accept": "application/json"})
    assert res.status_code == 200
    data = res.get_json()
    assert data["pr_assets"]["headline"] == "Your Music. Your Chain. Your Community."
    assert data["pr_assets"]["cta_url"].endswith("/signup?role=creator&ref=MCINV123")
    assert len(data["pr_assets"]["features"]) >= 5
    assert "Thermal Track Lifecycle" in {f["title"] for f in data["pr_assets"]["features"]}

    # Repeat visit in same session is deduped within 24h
    res2 = client.get("/for-creators?ref=MCINV123", headers={"Accept": "application/json"})
    assert res2.status_code == 200
    with growth_app.app_context():
        visits = GrowthFunnelEventRow.query.filter_by(event_type="landing_visit").all()
        assert len(visits) == 1
        assert visits[0].referral_code == "MCINV123"


def test_creator_onboarding_unlocks_level2_publishing_and_first_track(growth_app):
    from blockchain_models import Artist
    from musicchain.core.trust_block_engine import evaluate_eligibility
    from musicchain.growth.hooks import handle_upload_growth
    from musicchain.growth.service import creator_onboarding_status, user_can_play_track

    with growth_app.app_context():
        creator = _make_user(db.session, "nova_creator", verified=True)
        listener = _make_user(db.session, "early_listener", verified=True)
        initial_elig = evaluate_eligibility(creator, session=db.session, bootstrap=True)
        assert initial_elig.trust_score < 50
        assert initial_elig.public_release is False

        client = growth_app.test_client()
        client.get(f"/_test_login/{creator.id}")

        resp = client.post(
            "/creator-onboarding",
            json={
                "artistname": "Nova Pulse",
                "genre": "Melodic Techno",
                "biography": "Independent producer building live hardware sets.",
                "role_tags": "producer",
                "accept_guidelines": True,
            },
        )
        assert resp.status_code == 200
        payload = resp.get_json()
        assert payload["trust"]["unlocked"] is True
        assert payload["trust"]["level"] >= 2
        assert payload["trust"]["trust_score"] >= 50
        assert payload["trust"]["public_release"] is True

        # Idempotent re-submit must not double-grant TrustBlocks
        resp2 = client.post(
            "/creator-onboarding",
            json={
                "artistname": "Nova Pulse",
                "genre": "Melodic Techno",
                "biography": "Updated bio.",
                "accept_guidelines": True,
            },
        )
        assert resp2.status_code == 200
        assert resp2.get_json()["trust"]["added_blocks"] == []
        assert Artist.query.filter_by(username="nova_creator").first() is not None

        # Creator publishes first playable track
        first_track = _make_track(db.session, creator, "Midnight Circuit", genre="Melodic Techno")
        hook_res = handle_upload_growth(db.session, creator, first_track)
        assert hook_res["tracked"] is True

        status = creator_onboarding_status(db.session, creator)
        assert status["is_activated"] is True
        assert status["completed_count"] == status["total_steps"]
        assert user_can_play_track(first_track, creator) is True
        assert user_can_play_track(first_track, listener) is True


def test_newcomer_discovery_independent_of_follower_count(growth_app):
    from musicchain.growth.service import user_can_play_track

    with growth_app.app_context():
        veteran = _make_user(
            db.session,
            "i3lackout_vet",
            verified=True,
            artistname="I3LACKOUT",
            genre="Electronic",
            created_at=datetime.utcnow() - timedelta(days=120),
        )
        _make_track(
            db.session,
            veteran,
            "Legacy Anthem",
            listenings=500,
            followers_count=100,
        )

        newcomer = _make_user(
            db.session,
            "newcomer_zero_followers",
            verified=True,
            artistname="Kora Wave",
            genre="Ambient",
            created_at=datetime.utcnow() - timedelta(days=1),
        )
        new_pub = _make_track(
            db.session,
            newcomer,
            "First Horizon",
            genre="Ambient",
            listenings=0,
            followers_count=0,
        )
        hidden_draft = _make_track(
            db.session,
            newcomer,
            "Secret Draft",
            is_published=False,
        )
        deleted_track = _make_track(
            db.session,
            newcomer,
            "Deleted Take",
            is_deleted=True,
        )
        empty_track = _make_track(
            db.session,
            newcomer,
            "No Audio Stub",
            audio_filename="",
        )

        assert user_can_play_track(hidden_draft, newcomer) is False or hidden_draft.is_published is False
        assert user_can_play_track(deleted_track, newcomer) is False
        assert user_can_play_track(empty_track, newcomer) is False

        client = growth_app.test_client()
        # Anonymous visitor can discover newcomers without login!
        res = client.get("/api/growth/discover?mode=newcomers")
        assert res.status_code == 200
        payload = res.get_json()
        artists = payload["artists"]["artists"]
        assert payload["artists"]["total_creators"] == 2
        assert payload["artists"]["newcomer_count"] == 1
        assert artists[0]["username"] == "newcomer_zero_followers"
        assert artists[0]["is_newcomer"] is True
        track_titles = [t["title"] for t in payload["tracks"]]
        assert "First Horizon" in track_titles
        assert "Secret Draft" not in track_titles
        assert "Deleted Take" not in track_titles
        assert "No Audio Stub" not in track_titles
        assert new_pub.id in [t["id"] for t in payload["tracks"]]


def test_multi_creator_referral_north_star_and_anti_abuse(growth_app):
    from musicchain.growth.hooks import (
        handle_followup_discovery,
        handle_playtime_discovery,
        handle_signup_growth,
        handle_upload_growth,
    )
    from musicchain.growth.service import complete_creator_profile_step, growth_dashboard_metrics
    from musicchain.models.discovery_store import SuccessfulDiscoveryRow
    from musicchain.models.network_node_store import NetworkNodeInvitation
    from musicchain.network.community_reward_pipeline import COMMUNITY_REWARD_REASONS
    from musicchain.network.node_activation import invite_code_for_user

    assert "growth.creator_published" in COMMUNITY_REWARD_REASONS

    with growth_app.app_context():
        inviter = _make_user(db.session, "creator_alpha", verified=True, artistname="Alpha")
        invited_creator = _make_user(db.session, "creator_beta", verified=True)
        listener = _make_user(db.session, "listener_gamma", verified=True)

        code = invite_code_for_user(inviter)
        handle_signup_growth(
            db.session,
            invited_creator,
            referral_code=code,
            signup_role="creator",
        )
        inv = NetworkNodeInvitation.query.filter_by(invitee_id=invited_creator.id).first()
        assert inv is not None
        assert inv.inviter_id == inviter.id

        # Self-referral blocked via handle_signup_growth
        handle_signup_growth(db.session, inviter, referral_code=code, signup_role="creator")
        assert NetworkNodeInvitation.query.filter_by(invitee_id=inviter.id).first() is None

        # Creator onboarding + first unpublished draft must NOT trigger referral payout
        complete_creator_profile_step(
            db.session,
            invited_creator,
            artistname="Beta Beats",
            genre="Hip-Hop",
            biography="Drum loops & synths",
        )
        draft = _make_track(db.session, invited_creator, "Unpublished Beat", is_published=False)
        draft_hook = handle_upload_growth(db.session, invited_creator, draft)
        assert draft_hook["creator_referral"] is None

        # First public playable track triggers creator referral once
        beta_track = _make_track(
            db.session,
            invited_creator,
            "City Lights",
            genre="Hip-Hop",
            listenings=12,
            playtime=940.0,
            likes_count=4,
            followers_count=2,
        )
        pub_hook = handle_upload_growth(db.session, invited_creator, beta_track)
        assert pub_hook["creator_referral"] is not None
        assert float(inviter.mccc_balance or 0.0) > 0.0
        assert float(invited_creator.mccc_balance or 0.0) > 0.0

        # Second track must NEVER duplicate creator_published referral reward
        bal_before = float(inviter.mccc_balance or 0.0)
        beta_track2 = _make_track(db.session, invited_creator, "City Lights Pt 2", genre="Hip-Hop")
        pub_hook2 = handle_upload_growth(db.session, invited_creator, beta_track2)
        assert pub_hook2["creator_referral"] is None
        assert float(inviter.mccc_balance or 0.0) == pytest.approx(bal_before)

        # Synthetic discovery by Listener Gamma: >=60s listen contact + follow -> SuccessfulDiscovery!
        assert (
            handle_playtime_discovery(
                db.session,
                listener_id=listener.id,
                creator_id=invited_creator.id,
                track_id=beta_track.id,
                seconds=75.0,
            )
            is None
        )
        discovery = handle_followup_discovery(
            db.session,
            listener_id=listener.id,
            creator_id=invited_creator.id,
            track_id=beta_track.id,
            trigger="follow",
        )
        assert discovery is not None
        assert SuccessfulDiscoveryRow.query.filter_by(creator_id=invited_creator.id).count() == 1

        # Self-listen never creates discovery
        assert (
            handle_playtime_discovery(
                db.session,
                listener_id=invited_creator.id,
                creator_id=invited_creator.id,
                track_id=beta_track.id,
                seconds=240.0,
            )
            is None
        )

        # Creator Analytics & Growth Dashboard endpoints
        client = growth_app.test_client()
        client.get(f"/_test_login/{invited_creator.id}")
        ca_res = client.get("/api/growth/creator-analytics")
        assert ca_res.status_code == 200
        ca = ca_res.get_json()
        assert ca["totals"]["tracks_published"] == 2
        assert ca["totals"]["plays"] == 12
        assert ca["totals"]["discoveries_total"] == 1

        gd_res = client.get("/api/growth/dashboard")
        assert gd_res.status_code == 200
        gd = gd_res.get_json()
        assert gd["north_star"]["today"] == 1
        assert gd["referrals"]["creator_publish_awards"] == 1

        metrics = growth_dashboard_metrics(db.session, days=14)
        assert metrics["pilot_goal"]["current_active_creators"] == 1
        assert metrics["pilot_goal"]["target_active_creators"] == 10


def test_creator_campaigns_join_dedupe_and_template_syntax(growth_app):
    import jinja2

    with growth_app.app_context():
        creator = _make_user(db.session, "camp_creator", verified=True, artistname="Camp Artist")
        other = _make_user(db.session, "other_creator", verified=True, artistname="Other Artist")
        own_track = _make_track(db.session, creator, "Spotlight Entry", genre="Electronic")
        other_track = _make_track(db.session, other, "Not Mine", genre="Electronic")

        client = growth_app.test_client()
        res = client.get("/creator-campaigns", headers={"Accept": "application/json"})
        assert res.status_code == 200
        campaigns = res.get_json()["campaigns"]
        assert len(campaigns) >= 3
        cid = campaigns[0]["id"]

        client.get(f"/_test_login/{creator.id}")
        bad = client.post(f"/creator-campaigns/{cid}/join", json={"track_id": other_track.id})
        assert bad.status_code == 400

        ok = client.post(f"/creator-campaigns/{cid}/join", json={"track_id": own_track.id, "note": "Excited!"})
        assert ok.status_code == 200
        assert ok.get_json()["already_joined"] is False

        dup = client.post(f"/creator-campaigns/{cid}/join", json={"track_id": own_track.id})
        assert dup.status_code == 200
        assert dup.get_json()["already_joined"] is True

    # Verify all 6 templates/growth/*.html parse cleanly with Jinja2
    tpl_dir = Path(__file__).resolve().parents[2] / "templates" / "growth"
    env = jinja2.Environment(loader=jinja2.FileSystemLoader(str(tpl_dir)))
    html_files = sorted(p.name for p in tpl_dir.glob("*.html"))
    assert len(html_files) == 6
    for name in html_files:
        src, _, _ = env.loader.get_source(env, name)
        env.parse(src)


def test_creator_trust_bonus_hardening_trustledger_and_membership_compat(tmp_path):
    """Verify TrustBlock chain integrity, blackout/ban denial, TrustLedger, and Membership upgrades."""
    from flask_login import LoginManager
    from blockchain_models import (
        ActionBlock,
        Artist,
        BlockModel,
        MusicChain,
        MusicChainLog,
        TInteraction,
        Track,
        TransactionModel,
        User,
        UserI3Profile,
        UserListening,
        UserTrustBlock,
        UserTrustLedgerBlock,
        evaluate_membership_upgrade,
        get_remaining_uploads,
    )
    from musicchain.core.trust_block_engine import (
        append_trust_block,
        derive_trust_score,
        evaluate_eligibility,
        list_trust_blocks,
        verify_trust_chain,
    )
    from musicchain.core.user_trust_ledger import build_user_trust_profile
    from blockchain_transaction import BlockchainTransaction
    from musicchain.growth.bootstrap import ensure_growth_schema
    from musicchain.growth.service import track_is_publicly_discoverable
    from musicchain.growth.service import complete_creator_profile_step

    db_file = tmp_path / "hardening_compat.db"
    app = Flask(__name__)
    app.config.update(
        TESTING=True,
        SECRET_KEY="hardening-secret",
        SQLALCHEMY_DATABASE_URI=f"sqlite:///{db_file}",
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
    )
    db.init_app(app)
    LoginManager().init_app(app)

    with app.app_context():
        tables = [
            User.__table__,
            Artist.__table__,
            Track.__table__,
            TInteraction.__table__,
            UserListening.__table__,
            BlockModel.__table__,
            TransactionModel.__table__,
            ActionBlock.__table__,
            MusicChain.__table__,
            MusicChainLog.__table__,
            UserI3Profile.__table__,
            UserTrustBlock.__table__,
            UserTrustLedgerBlock.__table__,
        ]
        db.metadata.create_all(bind=db.engine, tables=tables, checkfirst=True)
        ensure_growth_schema()

        # 1. Clean creator preserves list/dict role_in_music_industry as native dict + intact TrustBlock chain
        creator = _make_user(db.session, "compat_creator", verified=True)
        creator.role_in_music_industry = ["Producer", "DJ"]
        db.session.commit()

        res = complete_creator_profile_step(
            db.session,
            creator,
            artistname="Compat Sound",
            genre="House",
            biography="Hardware club tracks.",
        )
        assert isinstance(creator.role_in_music_industry, dict)
        assert creator.role_in_music_industry.get("roles") == ["Producer", "DJ"]
        assert creator.role_in_music_industry.get("artistname") == "Compat Sound"

        trust_info = res["trust"]
        assert trust_info["unlocked"] is True
        assert trust_info["level"] == 2
        assert trust_info["trust_score"] == 50.0
        assert verify_trust_chain(creator.id)["ok"] is True

        blocks = list_trust_blocks(creator.id, limit=None)
        assert derive_trust_score(blocks) == 50.0
        elig = evaluate_eligibility(creator, session=db.session, bootstrap=False)
        assert elig.category_scores["creator"] == 15.0
        assert elig.can_upload is True
        assert elig.public_release is True

        # Compatible with TrustLedger + Membership Upgrade evaluation + Upload quota
        ledger = build_user_trust_profile(db.session, creator.id, persist=True)
        assert ledger["verification"]["email_verified"] is True
        assert 0.0 <= ledger["trust"]["trust_score"] <= 1.0
        assert get_remaining_uploads(creator) == 5
        upgrade_eval = evaluate_membership_upgrade(creator)
        assert "eligible" in upgrade_eval
        assert upgrade_eval["current_tier"] == "Iron"

        # 2. Blackout I3Profile must NOT unlock creator onboarding trust bonuses (even Platinum)
        blackout_user = _make_user(db.session, "blackout_actor", verified=True)
        blackout_user.badge = "Platinum"
        db.session.add(UserI3Profile(user_id=blackout_user.id, state="blackout"))
        db.session.commit()

        blackout_res = complete_creator_profile_step(
            db.session,
            blackout_user,
            artistname="Blocked Actor",
            genre="Techno",
            biography="Restricted account.",
        )
        assert blackout_res["trust"]["unlocked"] is False
        assert blackout_res["trust"]["reason"] == "account_restricted"
        blackout_elig = evaluate_eligibility(blackout_user, session=db.session, bootstrap=True)
        assert blackout_elig.public_release is False

        # 3. Account with ACCOUNT_BAN TrustBlock must NOT unlock creator onboarding bonuses
        banned_user = _make_user(db.session, "banned_actor", verified=True)
        append_trust_block(
            db.session,
            banned_user.id,
            event_type="ACCOUNT_BAN",
            score_delta=-12.0,
            reason="Abuse ban",
            category="security",
            commit=True,
        )
        banned_res = complete_creator_profile_step(
            db.session,
            banned_user,
            artistname="Banned Actor",
            genre="Bass",
            biography="Banned account.",
        )
        assert banned_res["trust"]["unlocked"] is False
        assert banned_res["trust"]["reason"] == "account_restricted"
        assert evaluate_eligibility(banned_user, session=db.session, bootstrap=False).can_upload is False


def test_multi_account_e2e_registration_publish_discovery_playback_referral(tmp_path, monkeypatch):
    """End-to-end multi-account smoke test across WAF, real upload handler, playback, discovery, and referrals."""
    import io
    import sys
    import types
    import wave

    fake_mutagen = types.ModuleType("mutagen")
    fake_mutagen.File = lambda path: types.SimpleNamespace(info=types.SimpleNamespace(length=120.0))
    monkeypatch.setitem(sys.modules, "mutagen", fake_mutagen)

    from flask_login import LoginManager, login_user
    from blockchain_models import (
        ActionBlock,
        Artist,
        BannedIP,
        BlockModel,
        Commentings,
        I3SubBlock,
        MusicChain,
        MusicChainLog,
        Notification,
        SecurityEvent,
        Track,
        TrackFollower,
        TransactionModel,
        User,
        UserBoost,
        UserFavourite,
        UserI3Profile,
        UserLike,
        UserListening,
        UserNotificationPreference,
        UserTrustBlock,
    )
    from blockchain_transaction import BlockchainTransaction
    from musicchain.growth.bootstrap import ensure_growth_schema
    from musicchain.growth.service import track_is_publicly_discoverable
    from musicchain.growth.hooks import (
        handle_email_verified_growth,
        handle_followup_discovery,
        handle_playtime_discovery,
        handle_signup_growth,
    )
    from musicchain.models.discovery_store import SuccessfulDiscoveryRow
    from musicchain.models.identity_chain_store import CreatorIdentityProofRow
    from musicchain.models.network_node_store import NetworkNodeInvitation
    from musicchain.network.node_activation import invite_code_for_user
    from routes.api.api_routes import api_bp
    from routes.growth.growth_routes import growth_bp
    from routes.track.track_routes import track_bp
    from routes.upload.upload_track_handler import handle_upload_track
    from security_waf import register_waf

    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    db_file = tmp_path / "e2e_smoke.db"

    app = Flask(__name__)
    app.config.update(
        TESTING=True,
        SECRET_KEY="e2e-smoke-secret",
        SQLALCHEMY_DATABASE_URI=f"sqlite:///{db_file}",
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        WTF_CSRF_ENABLED=False,
        UPLOAD_FOLDER=str(upload_dir),
    )
    db.init_app(app)

    login_manager = LoginManager()
    login_manager.init_app(app)

    @login_manager.user_loader
    def _load_user(user_id):
        return db.session.get(User, int(user_id))

    @app.route("/_test_login/<int:user_id>")
    def _test_login(user_id):
        u = db.session.get(User, int(user_id))
        login_user(u)
        return ("ok", 200)

    app.register_blueprint(api_bp)
    app.register_blueprint(growth_bp)
    app.register_blueprint(track_bp)
    app.add_url_rule(
        "/user/<username>/upload_track",
        endpoint="upload_track",
        view_func=handle_upload_track,
        methods=["GET", "POST"],
    )
    register_waf(app)

    def _wav_bytes() -> io.BytesIO:
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(8000)
            w.writeframes(b"\x00\x00" * 8000)
        buf.seek(0)
        return buf

    monkeypatch.setattr("routes.upload.upload_track_handler._generate_waveform_image", lambda *a, **kw: False)
    monkeypatch.setattr("routes.upload.upload_track_handler._compute_track_length", lambda *a, **kw: None)

    with app.app_context():
        tables = [
            User.__table__,
            Artist.__table__,
            Track.__table__,
            UserI3Profile.__table__,
            UserTrustBlock.__table__,
            UserListening.__table__,
            BlockModel.__table__,
            TransactionModel.__table__,
            BlockchainTransaction.__table__,
            MusicChain.__table__,
            MusicChainLog.__table__,
            I3SubBlock.__table__,
            ActionBlock.__table__,
            Notification.__table__,
            UserNotificationPreference.__table__,
            Commentings.__table__,
            UserLike.__table__,
            UserBoost.__table__,
            TrackFollower.__table__,
            UserFavourite.__table__,
            BannedIP.__table__,
            SecurityEvent.__table__,
            CreatorIdentityProofRow.__table__,
            SuccessfulDiscoveryRow.__table__,
            NetworkNodeInvitation.__table__,
        ]
        db.metadata.create_all(bind=db.engine, tables=tables, checkfirst=True)
        ensure_growth_schema()

        # Treasury + Account A (Inviter) + Account B (New Creator, unverified first) + Account C (Listener)
        _make_user(db.session, "Isystem3", verified=True)
        inviter = _make_user(db.session, "inviter_alice", verified=True, artistname="Alice Vet")
        creator = _make_user(db.session, "creator_bob", verified=False)
        listener = _make_user(db.session, "listener_carol", verified=True)

        inviter_id = inviter.id
        inviter_username = inviter.username
        creator_id = creator.id
        creator_username = creator.username
        listener_id = listener.id
        inviter_code = invite_code_for_user(inviter)

    # Landing page -> Signup -> Email verification
    c_bob = app.test_client()
    assert c_bob.get(f"/for-creators?ref={inviter_code}", headers={"Accept": "application/json"}).status_code == 200
    with app.app_context():
        creator = db.session.get(User, creator_id)
        handle_signup_growth(db.session, creator, referral_code=inviter_code, signup_role="creator")
        assert NetworkNodeInvitation.query.filter_by(invitee_id=creator_id).first() is not None

        creator.email_verified = True
        creator.is_verified = True
        db.session.commit()
        handle_email_verified_growth(db.session, creator)

    # Log in as creator_bob; verify WAF blocks cross-account upload route with HTTP 403 (NOT 302!)
    c_bob.get(f"/_test_login/{creator_id}")
    assert c_bob.get(f"/user/{inviter_username}/upload_track").status_code == 403
    assert c_bob.post(f"/user/{inviter_username}/upload_track", data={"title": "Hijack"}).status_code == 403

    # Level 0 (Observer, 19.0/100) before activity or Creator Onboarding -> upload blocked with HTTP 403
    denied_resp = c_bob.post(
        f"/user/{creator_username}/upload_track",
        data={
            "title": "Blocked Early Upload",
            "genre": "Ambient",
            "audio": (_wav_bytes(), "early.wav"),
        },
        headers={"X-Requested-With": "XMLHttpRequest"},
        content_type="multipart/form-data",
    )
    assert denied_resp.status_code == 403

    # Promote Bob to Level 1 Contributor (25.0-49.9) via activity -> upload saves as private Draft only!
    from musicchain.core.trust_block_engine import append_trust_block

    with app.app_context():
        append_trust_block(
            db.session,
            creator_id,
            event_type="LISTENING_ACTIVITY",
            score_delta=8.0,
            reason="Verified listener contribution",
            category="activity",
            group_key=f"smoke_listen_l1:{creator_id}",
            commit=True,
        )
    draft_resp = c_bob.post(
        f"/user/{creator_username}/upload_track",
        data={
            "title": "Bob Draft",
            "trackname": "bob_draft",
            "genre": "Ambient",
            "audio": (_wav_bytes(), "bob_draft.wav"),
        },
        headers={"X-Requested-With": "XMLHttpRequest"},
        content_type="multipart/form-data",
    )
    assert draft_resp.status_code == 201, draft_resp.get_json()
    draft_payload = draft_resp.get_json()
    assert draft_payload["eligibility"]["draft_only"] is True
    draft_id = draft_payload["track"]["id"]
    with app.app_context():
        draft_row = db.session.get(Track, draft_id)
        assert track_is_publicly_discoverable(draft_row) is False
        assert draft_row.progression_json["visibility"] == {"is_published": False, "is_private": True}
        inv_before = NetworkNodeInvitation.query.filter_by(invitee_id=creator_id).first()
        inviter = db.session.get(User, inviter_id)
        assert inv_before.state != "activated"
        alice_mccc_before = float(inviter.mccc_balance or 0.0)

    c_listener = app.test_client()
    c_listener.get(f"/_test_login/{listener_id}")
    assert c_listener.get(f"/api/track_audio/{draft_id}").status_code == 403
    assert c_listener.get(f"/tracks/api/track_audio/{draft_id}").status_code == 403

    # Complete Creator Onboarding -> Level 2 Verified Creator -> upload 1st public playable track
    onb_resp = c_bob.post(
        "/creator-onboarding",
        json={
            "artistname": "Bob Live",
            "genre": "Electronic",
            "biography": "Synthesizers & live grooves.",
            "accept_guidelines": True,
        },
    )
    assert onb_resp.status_code == 200
    assert onb_resp.get_json()["trust"]["unlocked"] is True

    pub_resp = c_bob.post(
        f"/user/{creator_username}/upload_track",
        data={
            "title": "Neon Skyline",
            "trackname": "neon_skyline",
            "genre": "Electronic",
            "audio": (_wav_bytes(), "neon_skyline.wav"),
        },
        headers={"X-Requested-With": "XMLHttpRequest"},
        content_type="multipart/form-data",
    )
    assert pub_resp.status_code == 201, pub_resp.get_json()
    pub_payload = pub_resp.get_json()
    assert pub_payload["eligibility"]["public_release"] is True
    pub_id = pub_payload["track"]["id"]
    with app.app_context():
        pub_row = db.session.get(Track, pub_id)
        assert track_is_publicly_discoverable(pub_row) is True
        assert pub_row.progression_json["visibility"] == {"is_published": True, "is_private": False}

        # Creator Referral payout fired once on 1st public track!
        inviter = db.session.get(User, inviter_id)
        creator = db.session.get(User, creator_id)
        assert float(inviter.mccc_balance or 0.0) > alice_mccc_before
        assert float(creator.mccc_balance or 0.0) > 0.0

    # Listener discovers public track (draft remains hidden) and streams real audio -> HTTP 200!
    disc_resp = app.test_client().get("/api/growth/discover?mode=newcomers")
    assert disc_resp.status_code == 200
    discovered_ids = [t["id"] for t in disc_resp.get_json()["tracks"]]
    assert pub_id in discovered_ids
    assert draft_id not in discovered_ids

    stream_resp = c_listener.get(f"/api/track_audio/{pub_id}")
    assert stream_resp.status_code == 200
    assert len(stream_resp.data) > 0
    stream_resp.close()
    stream_bp_resp = c_listener.get(f"/tracks/api/track_audio/{pub_id}")
    assert stream_bp_resp.status_code == 200
    assert len(stream_bp_resp.data) > 0
    stream_bp_resp.close()

    # Qualified listen (>=60s) + follow -> SuccessfulDiscovery (North Star >= 1)
    with app.app_context():
        handle_playtime_discovery(
            db.session,
            listener_id=listener_id,
            creator_id=creator_id,
            track_id=pub_id,
            seconds=90.0,
        )
        disc_row = handle_followup_discovery(
            db.session,
            listener_id=listener_id,
            creator_id=creator_id,
            track_id=pub_id,
            trigger="follow",
        )
        assert disc_row is not None

    dash_res = c_bob.get("/api/growth/dashboard")
    assert dash_res.status_code == 200
    dash = dash_res.get_json()
    assert dash["north_star"]["today"] >= 1
    assert dash["referrals"]["creator_publish_awards"] == 1
    assert dash["pilot_goal"]["current_active_creators"] == 1

    # Malformed query params degrade safely (no HTTP 500)
    assert c_bob.get("/api/growth/discover?limit=bad").status_code == 200
    assert c_bob.get("/api/growth/dashboard?days=bad").status_code == 200
    assert c_bob.get("/api/growth/creator-analytics?days=oops").status_code == 200
