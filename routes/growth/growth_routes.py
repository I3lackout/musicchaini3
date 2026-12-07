"""Growth Hacking & Creator Acquisition routes (Phase 2-4)."""

from __future__ import annotations

import hashlib
import uuid
from typing import Optional

from flask import (
    Blueprint,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session as flask_session,
    url_for,
)
from flask_login import current_user, login_required

from extensions import db
from musicchain.growth.service import (
    PILOT_CREATOR_TARGET,
    build_creator_pr_assets,
    complete_creator_profile_step,
    creator_analytics_summary,
    creator_onboarding_status,
    discover_artists,
    discover_tracks_feed,
    growth_dashboard_metrics,
    join_creator_campaign,
    list_creator_campaigns,
    record_funnel_event,
    track_is_publicly_discoverable,
)
from musicchain.network.node_activation import invite_code_for_user

growth_bp = Blueprint("growth", __name__)


def _visitor_key() -> str:
    vkey = flask_session.get("growth_visitor_key")
    if vkey:
        return str(vkey)
    raw = f"{request.remote_addr or ''}|{request.headers.get('User-Agent', '')}|{uuid.uuid4().hex}"
    vkey = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]
    flask_session["growth_visitor_key"] = vkey
    return vkey


def _extract_ref_code() -> str:
    ref = (request.args.get("ref") or flask_session.get("growth_ref_code") or "").strip().upper()
    if ref:
        flask_session["growth_ref_code"] = ref
    return ref


def _wants_json() -> bool:
    if request.is_json:
        return True
    fmt = (request.args.get("format") or "").strip().lower()
    if fmt == "json":
        return True
    best = request.accept_mimetypes.best_match(["application/json", "text/html"])
    return best == "application/json" and request.accept_mimetypes["application/json"] > request.accept_mimetypes["text/html"]


def _current_user_id() -> Optional[int]:
    if getattr(current_user, "is_authenticated", False):
        return getattr(current_user, "id", None)
    return None


def _safe_int_arg(name: str, default: int, lo: int, hi: int) -> int:
    raw = request.args.get(name)
    if raw is None or str(raw).strip() == "":
        return default
    try:
        val = int(str(raw).strip())
    except (TypeError, ValueError):
        return default
    return min(max(val, lo), hi)


@growth_bp.route("/for-creators", methods=["GET"], strict_slashes=False)
@growth_bp.route("/join-creators", methods=["GET"], strict_slashes=False)
def creator_landing():
    """Dedicated Creator PR & acquisition landing page (Phase 4)."""
    ref_code = _extract_ref_code()
    source = (request.args.get("utm_source") or request.args.get("src") or "for_creators").strip()[:64]
    record_funnel_event(
        db.session,
        "landing_visit",
        visitor_key=_visitor_key(),
        user_id=_current_user_id(),
        referral_code=ref_code or None,
        source=source,
        dedupe_visitor=True,
    )
    pr_assets = build_creator_pr_assets(base_url=request.url_root.rstrip("/"), ref_code=ref_code)
    discovery_preview = discover_artists(db.session, mode="newcomers", limit=6)
    campaigns = list_creator_campaigns(db.session, user_id=_current_user_id())
    if _wants_json():
        return jsonify(
            {
                "pr_assets": pr_assets,
                "pilot_target": PILOT_CREATOR_TARGET,
                "active_creators": discovery_preview["total_creators"],
                "newcomer_creators": discovery_preview["newcomer_count"],
                "campaigns": campaigns,
            }
        )
    return render_template(
        "growth/creator_landing.html",
        title="For Creators — Your Music. Your Chain. Your Community.",
        pr_assets=pr_assets,
        ref_code=ref_code,
        discovery_preview=discovery_preview,
        campaigns=campaigns,
        pilot_target=PILOT_CREATOR_TARGET,
    )


@growth_bp.route("/creator-onboarding", methods=["GET", "POST"], strict_slashes=False)
@login_required
def creator_onboarding():
    """Creator Registration -> Profile -> Eligibility -> First Track activation flow."""
    if request.method == "POST":
        payload = request.get_json(silent=True) if request.is_json else request.form
        artistname = (payload.get("artistname") or "").strip()
        genre = (payload.get("genre") or "").strip()
        biography = (payload.get("biography") or "").strip()
        role_tags = (payload.get("role_tags") or "independent_artist").strip()
        accept_raw = payload.get("accept_guidelines")
        accept_guidelines = True if accept_raw is None else str(accept_raw).lower() in {"1", "true", "on", "yes"}
        try:
            res = complete_creator_profile_step(
                db.session,
                current_user,
                artistname=artistname,
                genre=genre,
                biography=biography,
                role_tags=role_tags,
                accept_guidelines=accept_guidelines,
            )
        except ValueError as exc:
            if _wants_json():
                return jsonify({"error": str(exc)}), 400
            flash(str(exc), "danger")
            return redirect(url_for("growth.creator_onboarding"))

        if _wants_json():
            return jsonify(res), 200
        if res["trust"].get("unlocked"):
            flash("Creator profile saved and Level 2 publishing unlocked! Upload your first track now.", "success")
        else:
            flash("Creator profile saved! Verify your email to unlock public publishing.", "info")
        return redirect(url_for("growth.creator_onboarding"))

    status = creator_onboarding_status(db.session, current_user)
    if _wants_json():
        return jsonify(status)
    return render_template(
        "growth/creator_onboarding.html",
        title="Creator Onboarding — Launch Your First Track",
        onboarding=status,
        user=current_user,
    )


@growth_bp.route("/discover", methods=["GET"], strict_slashes=False)
def discover():
    """Public multi-creator & newcomer discovery independent of follower count."""
    mode = (request.args.get("mode") or "newcomers").strip().lower()
    genre = (request.args.get("genre") or "").strip() or None
    search = (request.args.get("q") or "").strip() or None
    artist_data = discover_artists(db.session, genre=genre, search=search, mode=mode, limit=24)
    tracks = discover_tracks_feed(db.session, mode=mode, genre=genre, search=search, limit=24)
    if _wants_json():
        return jsonify({"artists": artist_data, "tracks": tracks})
    return render_template(
        "growth/discover.html",
        title="Discover Newcomers & Independent Artists",
        mode=mode,
        genre=genre or "",
        search=search or "",
        artist_data=artist_data,
        tracks=tracks,
    )


@growth_bp.route("/api/growth/discover", methods=["GET"])
def api_discover():
    mode = (request.args.get("mode") or "newcomers").strip().lower()
    genre = (request.args.get("genre") or "").strip() or None
    search = (request.args.get("q") or "").strip() or None
    limit = _safe_int_arg("limit", 24, 1, 100)
    return jsonify(
        {
            "artists": discover_artists(db.session, genre=genre, search=search, mode=mode, limit=limit),
            "tracks": discover_tracks_feed(db.session, mode=mode, genre=genre, search=search, limit=limit),
        }
    )


@growth_bp.route("/creator-analytics", methods=["GET"], strict_slashes=False)
@login_required
def creator_analytics():
    """Creator Analytics — plays, unique listeners, engagement & thermal track lifecycle."""
    days = _safe_int_arg("days", 30, 1, 365)
    summary = creator_analytics_summary(db.session, current_user, days=days)
    invite_code = invite_code_for_user(current_user)
    if _wants_json():
        return jsonify({"analytics": summary, "invite_code": invite_code})
    return render_template(
        "growth/creator_analytics.html",
        title="Creator Analytics",
        analytics=summary,
        invite_code=invite_code,
        creator_invite_url=f"{request.url_root.rstrip('/')}/for-creators?ref={invite_code}",
    )


@growth_bp.route("/api/growth/creator-analytics", methods=["GET"])
@login_required
def api_creator_analytics():
    days = _safe_int_arg("days", 30, 1, 365)
    return jsonify(creator_analytics_summary(db.session, current_user, days=days))


@growth_bp.route("/growth-dashboard", methods=["GET"], strict_slashes=False)
@login_required
def growth_dashboard():
    """Growth Dashboard — Successful Discoveries/day North Star, Funnel, Retention & Referrals."""
    days = _safe_int_arg("days", 14, 1, 90)
    metrics = growth_dashboard_metrics(db.session, days=days)
    if _wants_json():
        return jsonify(metrics)
    return render_template(
        "growth/growth_dashboard.html",
        title="Growth Dashboard — North Star & Creator Funnel",
        metrics=metrics,
    )


@growth_bp.route("/api/growth/dashboard", methods=["GET"])
@login_required
def api_growth_dashboard():
    days = _safe_int_arg("days", 14, 1, 90)
    return jsonify(growth_dashboard_metrics(db.session, days=days))


@growth_bp.route("/creator-campaigns", methods=["GET"], strict_slashes=False)
def creator_campaigns():
    """P2 Creator Campaigns — Spotlights, Newcomer Challenges & Community Actions."""
    from blockchain_models import Track

    uid = _current_user_id()
    campaigns = list_creator_campaigns(db.session, user_id=uid)
    user_tracks = []
    if uid is not None:
        raw_tracks = (
            db.session.query(Track)
            .filter(Track.user_id == uid, Track.is_deleted.is_(False))
            .order_by(Track.uploaded_at.desc())
            .all()
        )
        user_tracks = [t for t in raw_tracks if track_is_publicly_discoverable(t)]

    if _wants_json():
        return jsonify({"campaigns": campaigns})
    return render_template(
        "growth/creator_campaigns.html",
        title="Creator Campaigns & Spotlights",
        campaigns=campaigns,
        user_tracks=user_tracks,
    )


@growth_bp.route("/creator-campaigns/<int:campaign_id>/join", methods=["POST"])
@login_required
def join_campaign(campaign_id: int):
    payload = request.get_json(silent=True) if request.is_json else request.form
    raw_track_id = payload.get("track_id")
    track_id = int(raw_track_id) if str(raw_track_id or "").strip().isdigit() else None
    note = (payload.get("note") or "").strip()
    try:
        res = join_creator_campaign(
            db.session,
            campaign_id=campaign_id,
            user=current_user,
            track_id=track_id,
            note=note,
        )
    except ValueError as exc:
        if _wants_json():
            return jsonify({"error": str(exc)}), 400
        flash(str(exc), "danger")
        return redirect(url_for("growth.creator_campaigns"))

    if _wants_json():
        return jsonify(res), 200
    flash(
        "Already entered in this campaign." if res["already_joined"] else "Joined creator campaign!",
        "info" if res["already_joined"] else "success",
    )
    return redirect(url_for("growth.creator_campaigns"))


# =============================================================================
# Creator Eligibility V1.2 — 3-Social Verification & Publishing Readiness API
# =============================================================================


@growth_bp.route("/api/creator/publishing-eligibility", methods=["GET"])
@login_required
def api_creator_publishing_eligibility():
    from musicchain.growth.eligibility_v12 import evaluate_creator_publishing_eligibility

    decision = evaluate_creator_publishing_eligibility(db.session, current_user)
    return jsonify(decision.to_dict()), 200


@growth_bp.route("/api/creator/social-verifications", methods=["GET"])
@login_required
def api_creator_social_verifications():
    from musicchain.growth.eligibility_v12 import evaluate_creator_publishing_eligibility
    from musicchain.growth.social_verification import list_user_social_verifications

    summary = list_user_social_verifications(db.session, int(current_user.id))
    summary["publishing"] = evaluate_creator_publishing_eligibility(db.session, current_user).to_dict()
    return jsonify(summary), 200


@growth_bp.route("/api/creator/social-verifications/initiate", methods=["POST"])
@login_required
def api_initiate_social_verification():
    from musicchain.growth.social_verification import SocialVerificationError, initiate_social_verification

    payload = request.get_json(silent=True) if request.is_json else request.form
    provider = (payload.get("provider") or "").strip()
    profile_url = (payload.get("profile_url") or payload.get("url") or "").strip()
    method = (payload.get("method") or "ownership_challenge").strip()
    try:
        result = initiate_social_verification(
            db.session,
            current_user,
            provider=provider,
            profile_url=profile_url,
            method=method,
        )
    except SocialVerificationError as exc:
        if _wants_json():
            return jsonify({"ok": False, "error_code": exc.code, "error": exc.message}), exc.status_code
        flash(exc.message, "danger")
        return redirect(url_for("growth.creator_onboarding"))

    if _wants_json():
        return jsonify({"ok": True, **result}), 200
    flash(
        f"Challenge created for {result['provider']}: add '#MusicChainVerify {result['challenge_code']}' "
        f"to your bio/post, then confirm below (Challenge ID: {result['challenge_id']}).",
        "info",
    )
    return redirect(url_for("growth.creator_onboarding"))


@growth_bp.route("/api/creator/social-verifications/confirm", methods=["POST"])
@login_required
def api_confirm_social_verification():
    from musicchain.growth.eligibility_v12 import evaluate_creator_publishing_eligibility
    from musicchain.growth.social_verification import SocialVerificationError, confirm_social_verification

    payload = request.get_json(silent=True) if request.is_json else request.form
    challenge_id = (payload.get("challenge_id") or "").strip()
    post_url = (payload.get("post_url") or "").strip()
    try:
        result = confirm_social_verification(
            db.session,
            current_user,
            challenge_id=challenge_id,
            post_url=post_url,
        )
    except SocialVerificationError as exc:
        if _wants_json():
            return jsonify({"ok": False, "error_code": exc.code, "error": exc.message}), exc.status_code
        flash(exc.message, "danger")
        return redirect(url_for("growth.creator_onboarding"))

    result["publishing"] = evaluate_creator_publishing_eligibility(db.session, current_user).to_dict()
    if _wants_json():
        return jsonify({"ok": True, **result}), 200
    flash("Social account verified!", "success")
    return redirect(url_for("growth.creator_onboarding"))


@growth_bp.route("/api/creator/social-verifications/oauth/callback/<provider>", methods=["POST"])
@login_required
def api_oauth_callback_social_verification(provider: str):
    """Process OAuth callback ONLY when server credentials & verified identity proof exist."""
    from musicchain.growth.social_verification import (
        SocialVerificationError,
        canonicalize_provider,
        confirm_social_verification,
        provider_oauth_configured,
    )

    try:
        canon = canonicalize_provider(provider)
    except SocialVerificationError as exc:
        return jsonify({"ok": False, "error_code": exc.code, "error": exc.message}), exc.status_code

    if not provider_oauth_configured(canon):
        return (
            jsonify(
                {
                    "ok": False,
                    "error_code": "oauth_provider_not_configured",
                    "error": f"OAuth credentials are not configured for {canon}.",
                }
            ),
            400,
        )
    payload = request.get_json(silent=True) or {}
    state = (payload.get("state") or request.args.get("state") or "").strip()
    # Real provider exchange must validate token/identity server-side before populating oauth_identity.
    return (
        jsonify(
            {
                "ok": False,
                "error_code": "oauth_token_exchange_unimplemented",
                "error": f"Server-side OAuth code exchange for {canon} requires registered callback credentials.",
                "state": state or None,
            }
        ),
        501,
    )


@growth_bp.route("/api/creator/social-verifications/<provider>/revoke", methods=["POST"])
@login_required
def api_revoke_social_verification(provider: str):
    from musicchain.growth.eligibility_v12 import evaluate_creator_publishing_eligibility
    from musicchain.growth.social_verification import SocialVerificationError, revoke_social_verification

    payload = request.get_json(silent=True) if request.is_json else request.form
    reason = (payload.get("reason") or "user_disconnected").strip()
    try:
        result = revoke_social_verification(
            db.session,
            current_user,
            provider=provider,
            reason=reason,
        )
    except SocialVerificationError as exc:
        if _wants_json():
            return jsonify({"ok": False, "error_code": exc.code, "error": exc.message}), exc.status_code
        flash(exc.message, "danger")
        return redirect(url_for("growth.creator_onboarding"))

    result["publishing"] = evaluate_creator_publishing_eligibility(db.session, current_user).to_dict()
    if _wants_json():
        return jsonify({"ok": True, **result}), 200
    flash(f"Disconnected verified social account ({provider}).", "info")
    return redirect(url_for("growth.creator_onboarding"))
