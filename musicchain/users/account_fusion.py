"""Account identity completion & phone-to-primary account fusion helpers."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hmac
import re
import secrets
from typing import Optional

from sqlalchemy import UniqueConstraint

from blockchain_models import Track, User
from extensions import db
from musicchain.security.reward_guard import acquire_reward_idempotency_key
from musicchain.security.session_security import bump_user_session_version

_USERNAME_RE = re.compile(r"^[a-zA-Z0-9_]{3,25}$")


@dataclass
class AccountActionResult:
    ok: bool
    status_code: int = 200
    error: str = ""
    message: str = ""
    user: Optional[User] = None
    merged_user_id: Optional[int] = None


def normalize_phone_e164(raw: str) -> str:
    s = (raw or "").strip()
    if not s:
        return ""
    digits = re.sub(r"[^\d+]", "", s)
    if digits.startswith("+"):
        return digits
    if digits.startswith("00"):
        return "+" + digits[2:]
    if digits.startswith("0") and len(digits) >= 10:
        return "+49" + digits[1:]
    return "+" + digits if digits else ""


def change_account_username(session, user: User, new_username: str) -> AccountActionResult:
    """Safely rename a user (e.g. auto-generated User_XXXX) without reusing deleted names."""
    cleaned = (new_username or "").strip()
    if not _USERNAME_RE.match(cleaned):
        return AccountActionResult(
            ok=False,
            status_code=400,
            error="Username must be 3–25 characters using letters, numbers, and underscores only.",
        )

    existing = session.query(User).filter(User.username == cleaned).first()
    if existing and int(existing.id) != int(user.id):
        if getattr(existing, "is_deleted", False):
            return AccountActionResult(
                ok=False,
                status_code=409,
                error="This username belonged to a deleted account and cannot be reused.",
            )
        return AccountActionResult(
            ok=False,
            status_code=409,
            error="Username is already taken.",
        )

    user.username = cleaned
    return AccountActionResult(
        ok=True,
        status_code=200,
        message="Username updated successfully.",
        user=user,
    )


def issue_phone_fusion_challenge(flask_session, *, user_id: int, phone_raw: str) -> tuple[Optional[str], Optional[str], Optional[str]]:
    """Create a 6-digit OTP challenge bound to ``user_id`` and normalized phone."""
    phone = normalize_phone_e164(phone_raw)
    digits = re.sub(r"[^\d]", "", phone)
    if len(digits) < 7:
        return None, None, "Invalid phone number format. Include country code, e.g. +49..."

    code = "".join(secrets.choice("0123456789") for _ in range(6))
    flask_session["phone_fusion_challenge"] = {
        "user_id": int(user_id),
        "phone": phone,
        "code": code,
        "expires_at": (datetime.utcnow() + timedelta(minutes=15)).isoformat(),
    }
    return phone, code, None


def confirm_phone_fusion(
    db_session,
    flask_session,
    *,
    primary_user: User,
    phone_raw: str,
    code: str,
) -> AccountActionResult:
    """Fuse a phone number (and optional phone-only shell account) into ``primary_user`` after OTP proof."""
    challenge = flask_session.get("phone_fusion_challenge")
    if not isinstance(challenge, dict):
        return AccountActionResult(ok=False, status_code=400, error="No active phone verification challenge.")

    if int(challenge.get("user_id") or 0) != int(primary_user.id):
        return AccountActionResult(ok=False, status_code=403, error="Verification challenge does not match current user.")

    phone = normalize_phone_e164(phone_raw)
    if not phone or phone != challenge.get("phone"):
        return AccountActionResult(ok=False, status_code=400, error="Phone number does not match the verification challenge.")

    try:
        expires_at = datetime.fromisoformat(str(challenge.get("expires_at") or ""))
    except ValueError:
        return AccountActionResult(ok=False, status_code=400, error="Verification challenge expired.")

    if expires_at < datetime.utcnow():
        flask_session.pop("phone_fusion_challenge", None)
        return AccountActionResult(ok=False, status_code=400, error="Verification code expired. Please request a new one.")

    expected_code = str(challenge.get("code") or "").strip()
    if not expected_code or not hmac.compare_digest(expected_code, (code or "").strip()):
        attempts = int(challenge.get("attempts") or 0) + 1
        if attempts >= 5:
            flask_session.pop("phone_fusion_challenge", None)
            return AccountActionResult(ok=False, status_code=429, error="Too many failed verification attempts. Please request a new code.")
        challenge["attempts"] = attempts
        flask_session["phone_fusion_challenge"] = challenge
        return AccountActionResult(ok=False, status_code=400, error="Invalid verification code.")

    existing_holder = (
        db_session.query(User)
        .filter(User.phone_number == phone, User.id != primary_user.id)
        .first()
    )

    merged_id = None
    if existing_holder is not None:
        fusion_res = execute_verified_account_fusion(
            db_session,
            primary_user_id=int(primary_user.id),
            secondary_user_id=int(existing_holder.id),
            confirm_target_user_id=int(primary_user.id),
            primary_reauthenticated=True,
            secondary_reauthenticated=True,
            reason="phone_otp_fusion",
        )
        if not fusion_res.ok:
            return fusion_res
        merged_id = fusion_res.merged_user_id

    primary_user.phone_number = phone
    primary_user.phone_verified = True
    flask_session.pop("phone_fusion_challenge", None)

    return AccountActionResult(
        ok=True,
        status_code=200,
        message="Phone number verified and linked to your account.",
        user=primary_user,
        merged_user_id=merged_id,
    )


class AccountFusionAudit(db.Model):
    """Immutable audit record of verified Phone <-> Email account fusions."""

    __tablename__ = "account_fusion_audits"
    __table_args__ = (
        UniqueConstraint("primary_user_id", "secondary_user_id", name="uq_account_fusion_pair"),
    )

    id = db.Column(db.Integer, primary_key=True)
    primary_user_id = db.Column(db.Integer, nullable=False, index=True)
    secondary_user_id = db.Column(db.Integer, nullable=False, index=True)
    transferred_json = db.Column(db.JSON, nullable=False, default=dict)
    deduplicated_json = db.Column(db.JSON, nullable=False, default=dict)
    reason = db.Column(db.String(64), nullable=False, default="phone_email_fusion")
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
    )


def _d(val) -> Decimal:
    try:
        return Decimal(str(val or 0))
    except Exception:
        return Decimal("0")


def _is_placeholder_phone_email(email: Optional[str]) -> bool:
    e = (email or "").strip().lower()
    return e.startswith("phone_") and e.endswith("@phone.musicchaini3.com")


def execute_verified_account_fusion(
    db_session,
    *,
    primary_user_id: int,
    secondary_user_id: int,
    confirm_target_user_id: int,
    primary_reauthenticated: bool,
    secondary_reauthenticated: bool,
    reason: str = "phone_email_fusion",
) -> AccountActionResult:
    """Atomically and idempotently fuse two re-authenticated accounts.

    Preserves legitimately earned balances, tracks, XP, and verified identities
    while strictly deduplicating one-time welcome freebies, daily claims,
    generator cooldowns, and self-referrals.
    """
    if int(confirm_target_user_id) != int(primary_user_id):
        return AccountActionResult(ok=False, status_code=400, error="Explicit confirmation of target account is required.")
    if int(primary_user_id) == int(secondary_user_id):
        return AccountActionResult(ok=False, status_code=400, error="Cannot fuse an account with itself.")
    if not (primary_reauthenticated and secondary_reauthenticated):
        return AccountActionResult(ok=False, status_code=403, error="Both accounts must be re-authenticated before fusion.")

    lo, hi = sorted([int(primary_user_id), int(secondary_user_id)])
    locked = {
        int(u.id): u
        for u in db_session.query(User).filter(User.id.in_([lo, hi])).order_by(User.id.asc()).with_for_update().all()
    }
    primary = locked.get(int(primary_user_id))
    secondary = locked.get(int(secondary_user_id))
    if not primary or not secondary:
        return AccountActionResult(ok=False, status_code=404, error="One or both accounts could not be found.")

    if getattr(primary, "is_deleted", False) or getattr(primary, "economic_node_state", None) == "merged":
        return AccountActionResult(ok=False, status_code=409, error="Target account is not active.")
    if getattr(secondary, "is_deleted", False) or getattr(secondary, "economic_node_state", None) == "merged":
        existing_audit = (
            db_session.query(AccountFusionAudit)
            .filter_by(primary_user_id=int(primary.id), secondary_user_id=int(secondary.id))
            .first()
        )
        if existing_audit:
            return AccountActionResult(
                ok=True,
                status_code=200,
                message="Accounts already fused.",
                user=primary,
                merged_user_id=int(secondary.id),
            )
        return AccountActionResult(ok=False, status_code=409, error="Secondary account has already been merged or deleted.")

    claimed, _ = acquire_reward_idempotency_key(
        db_session,
        scope="account_fusion",
        idempotency_key=f"{int(primary.id)}:{int(secondary.id)}",
        user_id=int(primary.id),
        event_type="account_fusion",
        payload={"secondary_user_id": int(secondary.id)},
    )
    if not claimed:
        return AccountActionResult(
            ok=True,
            status_code=200,
            message="Accounts already fused.",
            user=primary,
            merged_user_id=int(secondary.id),
        )

    # 1. Identity preservation (clear secondary unique columns + flush before assigning to primary)
    sec_phone = getattr(secondary, "phone_number", None)
    sec_phone_verified = bool(getattr(secondary, "phone_verified", False))
    sec_email = getattr(secondary, "email", None)
    sec_is_verified = bool(getattr(secondary, "is_verified", False))

    if not getattr(primary, "phone_number", None) and sec_phone:
        secondary.phone_number = None
        secondary.phone_verified = False
        db_session.flush()
        primary.phone_number = sec_phone
        primary.phone_verified = sec_phone_verified
    if _is_placeholder_phone_email(getattr(primary, "email", None)) and sec_email and not _is_placeholder_phone_email(sec_email):
        secondary.email = f"merged_{int(secondary.id)}@deleted.musicchaini3.com"
        db_session.flush()
        primary.email = sec_email
        primary.is_verified = bool(getattr(primary, "is_verified", False) or sec_is_verified)

    # 2. Transfer legitimately earned spendable balances (never negative, zeroed on secondary)
    transferred: dict[str, str] = {}
    for field in (
        "mccc_balance",
        "fuel_balance",
        "gas_balance",
        "itc_balance",
        "money_balance",
    ):
        sec_val = max(Decimal("0"), _d(getattr(secondary, field, 0)))
        if sec_val > 0:
            cur_val = _d(getattr(primary, field, 0))
            setattr(primary, field, float(cur_val + sec_val) if isinstance(getattr(primary, field, 0), float) else (cur_val + sec_val))
            setattr(secondary, field, 0)
        transferred[field] = str(sec_val)

    for int_field in ("pinteraction_balance", "tinteraction_balance"):
        sec_int = max(0, int(getattr(secondary, int_field, 0) or 0))
        if sec_int > 0 and hasattr(primary, int_field):
            setattr(primary, int_field, int(getattr(primary, int_field, 0) or 0) + sec_int)
            setattr(secondary, int_field, 0)
        transferred[int_field] = str(sec_int)

    # 3. Deduplicate one-time welcome freebies (never double-grant)
    deduplicated = {
        "welcome_freebies_dropped": {
            "mccc": str(_d(getattr(secondary, "free_mccc", 0))),
            "itc": str(_d(getattr(secondary, "free_itc", 0))),
            "fuel": str(_d(getattr(secondary, "free_fuel", 0))),
            "gas": str(_d(getattr(secondary, "free_gas", 0))),
            "pia": int(getattr(secondary, "free_pinteractions", 0) or 0),
            "tia": int(getattr(secondary, "free_tinteractions", 0) or 0),
        }
    }
    for freebie_field in (
        "free_mccc",
        "free_itc",
        "free_fuel",
        "free_gas",
        "free_pinteractions",
        "free_tinteractions",
    ):
        if hasattr(secondary, freebie_field):
            setattr(secondary, freebie_field, 0)

    # 4. Preserve strictest daily-claim and 3-day-generation cooldowns
    for ts_field in ("last_daily_claim", "last_generation_time"):
        p_ts = getattr(primary, ts_field, None)
        s_ts = getattr(secondary, ts_field, None)
        if s_ts is not None and (p_ts is None or s_ts > p_ts):
            setattr(primary, ts_field, s_ts)
            deduplicated[f"{ts_field}_carried"] = s_ts.isoformat()

    # 5. Transfer Tracks ownership, Membership, Playtime/Delivered totals, Social, Ads & Trust
    tracks_moved = (
        db_session.query(Track)
        .filter(Track.user_id == int(secondary.id))
        .update({"user_id": int(primary.id)}, synchronize_session=False)
    )
    transferred["tracks_moved"] = str(tracks_moved)

    # 5b. Preserve highest Membership tier & badge
    tier_order = [
        ("membership_iron", "Iron"),
        ("membership_bronze", "Bronze"),
        ("membership_silver", "Silver"),
        ("membership_gold", "Gold"),
        ("membership_platinum", "Platinum"),
        ("membership_diamond", "Diamond"),
        ("membership_ruby", "Ruby"),
        ("membership_pearl", "Pearl"),
    ]
    for tier_attr, _badge_name in tier_order:
        if hasattr(primary, tier_attr) and bool(getattr(secondary, tier_attr, False)):
            setattr(primary, tier_attr, True)
    badge_ranks = {name: idx for idx, (_attr, name) in enumerate(tier_order)}
    p_badge = getattr(primary, "badge", "Iron") or "Iron"
    s_badge = getattr(secondary, "badge", "Iron") or "Iron"
    if badge_ranks.get(s_badge, 0) > badge_ranks.get(p_badge, 0):
        primary.badge = s_badge
        transferred["badge_upgraded_to"] = s_badge

    # 5c. Preserve cumulative playtime, listenings & delivered totals
    for stat_field in (
        "total_playtime_given",
        "total_playtime_received",
        "user_total_given_playtime",
        "mccc_delivered",
        "fuel_delivered",
        "gas_delivered",
        "money_delivered",
    ):
        if hasattr(primary, stat_field) and hasattr(secondary, stat_field):
            sec_val = _d(getattr(secondary, stat_field, 0))
            if sec_val > 0:
                setattr(primary, stat_field, float(_d(getattr(primary, stat_field, 0)) + sec_val))
                setattr(secondary, stat_field, 0.0)
                transferred[stat_field] = str(sec_val)

    for count_field in ("user_total_given_listenings", "total_sent_interactions"):
        if hasattr(primary, count_field) and hasattr(secondary, count_field):
            sec_cnt = int(getattr(secondary, count_field, 0) or 0)
            if sec_cnt > 0:
                setattr(primary, count_field, int(getattr(primary, count_field, 0) or 0) + sec_cnt)
                setattr(secondary, count_field, 0)
                transferred[count_field] = str(sec_cnt)

    # 5d. Carry over 2FA if primary has none enabled
    if not getattr(primary, "twofa_enabled", False) and getattr(secondary, "twofa_enabled", False) and getattr(secondary, "twofa_secret", None):
        primary.twofa_enabled = True
        primary.twofa_secret = secondary.twofa_secret
        transferred["twofa_carried_over"] = "totp"

    # 5e. Transfer TrackFollower, Playlists, Advertising, TrustLedger
    from sqlalchemy import inspect as sa_inspect
    _inspector = sa_inspect(db_session.connection())

    try:
        from blockchain_models import TrackFollower

        if _inspector.has_table(TrackFollower.__tablename__):
            existing_follows = {
                (row.track_id, row.followed_id)
                for row in db_session.query(TrackFollower).filter_by(follower_id=int(primary.id)).all()
            }
            sec_follows = db_session.query(TrackFollower).filter_by(follower_id=int(secondary.id)).all()
            moved_follows = 0
            for row in sec_follows:
                key = (row.track_id, row.followed_id)
                if key in existing_follows or int(row.followed_id or 0) == int(primary.id):
                    db_session.delete(row)
                else:
                    row.follower_id = int(primary.id)
                    existing_follows.add(key)
                    moved_follows += 1
            db_session.query(TrackFollower).filter(TrackFollower.followed_id == int(secondary.id)).update(
                {"followed_id": int(primary.id)}, synchronize_session=False
            )
            transferred["track_followers_moved"] = str(moved_follows)
    except ImportError:
        pass

    try:
        from blockchain_models import Playlist

        if _inspector.has_table(Playlist.__tablename__):
            playlists_moved = (
                db_session.query(Playlist)
                .filter(Playlist.user_id == int(secondary.id))
                .update({"user_id": int(primary.id)}, synchronize_session=False)
            )
            transferred["playlists_moved"] = str(playlists_moved)
    except ImportError:
        pass

    try:
        from blockchain_models import Advertiser, AdvertisingCampaign

        if _inspector.has_table(Advertiser.__tablename__):
            ads_moved = (
                db_session.query(Advertiser)
                .filter(Advertiser.user_id == int(secondary.id))
                .update({"user_id": int(primary.id)}, synchronize_session=False)
            )
            transferred["advertisers_moved"] = str(ads_moved)
        if _inspector.has_table(AdvertisingCampaign.__tablename__) and hasattr(AdvertisingCampaign, "user_id"):
            db_session.query(AdvertisingCampaign).filter(
                AdvertisingCampaign.user_id == int(secondary.id)
            ).update({"user_id": int(primary.id)}, synchronize_session=False)
    except ImportError:
        pass

    try:
        from musicchain.models.trust_ledger import UserTrustLedger

        if _inspector.has_table(UserTrustLedger.__tablename__) and hasattr(UserTrustLedger, "user_id"):
            sec_trust = db_session.query(UserTrustLedger).filter_by(user_id=int(secondary.id)).first()
            pri_trust = db_session.query(UserTrustLedger).filter_by(user_id=int(primary.id)).first()
            if sec_trust is not None and pri_trust is None:
                sec_trust.user_id = int(primary.id)
                transferred["trust_ledger_moved"] = "1"
    except ImportError:
        pass

    # 6. Referral cleanup (prevent self-referral or duplicate invitee rows)
    try:
        from musicchain.models.network_node_store import NetworkNodeInvitation

        if _inspector.has_table(NetworkNodeInvitation.__tablename__):
            # Drop secondary's incoming invite if primary already has one (or would self-refer)
            sec_incoming = db_session.query(NetworkNodeInvitation).filter_by(invitee_id=int(secondary.id)).first()
            if sec_incoming is not None:
                pri_incoming = db_session.query(NetworkNodeInvitation).filter_by(invitee_id=int(primary.id)).first()
                if pri_incoming is not None or int(sec_incoming.inviter_id) == int(primary.id):
                    db_session.delete(sec_incoming)
                    deduplicated["duplicate_invitation_removed"] = True
                else:
                    sec_incoming.invitee_id = int(primary.id)

            # Re-point secondary's outgoing invites to primary, removing any cycle onto primary itself
            for out_row in db_session.query(NetworkNodeInvitation).filter_by(inviter_id=int(secondary.id)).all():
                if int(out_row.invitee_id) == int(primary.id):
                    db_session.delete(out_row)
                    deduplicated["self_referral_cycle_removed"] = True
                else:
                    out_row.inviter_id = int(primary.id)
    except ImportError:
        pass

    # 6b. Preserve purchases / entitlements and carry over I3 Guardian sanctions
    try:
        from economics.models import EconomicsEntitlement, EconomicsOrder

        if _inspector.has_table(EconomicsOrder.__tablename__):
            orders_moved = (
                db_session.query(EconomicsOrder)
                .filter(EconomicsOrder.user_id == int(secondary.id))
                .update({"user_id": int(primary.id)}, synchronize_session=False)
            )
            transferred["orders_moved"] = str(orders_moved)
        if _inspector.has_table(EconomicsEntitlement.__tablename__):
            ent_moved = (
                db_session.query(EconomicsEntitlement)
                .filter(EconomicsEntitlement.user_id == int(secondary.id))
                .update({"user_id": int(primary.id)}, synchronize_session=False)
            )
            transferred["entitlements_moved"] = str(ent_moved)
    except ImportError:
        pass

    from musicchain.security.i3_guardian import carry_over_sanctions_on_fusion

    carried = carry_over_sanctions_on_fusion(
        db_session,
        primary_user_id=int(primary.id),
        secondary_user_id=int(secondary.id),
    )
    if carried:
        deduplicated["guardian_sanctions_carried"] = carried

    # 7. Retire secondary account cleanly & revoke its sessions
    secondary.phone_number = None
    secondary.phone_verified = False
    secondary.is_deleted = True
    secondary.is_active = False
    secondary.economic_node_state = "merged"
    secondary.username = f"m_{int(primary.id)}_{int(secondary.id)}"[:20]
    secondary.email = f"merged_{int(secondary.id)}@deleted.musicchaini3.com"
    bump_user_session_version(secondary, db_session)

    audit = AccountFusionAudit(
        primary_user_id=int(primary.id),
        secondary_user_id=int(secondary.id),
        transferred_json=transferred,
        deduplicated_json=deduplicated,
        reason=reason[:64],
    )
    db_session.add(audit)
    db_session.flush()

    return AccountActionResult(
        ok=True,
        status_code=200,
        message="Accounts fused securely.",
        user=primary,
        merged_user_id=int(secondary.id),
    )
