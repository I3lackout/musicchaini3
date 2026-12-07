"""
Creator Identity Chain — evidence scores, not pay-to-badge.

Levels:
  1 Self-claimed identity (any creator can claim tracks)
  2 Proof-of-control (website meta tag or social challenge post)
  3 Community attestation (weighted by creator influence)
  4 Track ownership evidence (upload history, hashes, chain events)
  5 Creator signature fingerprint (stable pubkey across uploads)
"""

from __future__ import annotations

import hashlib
import logging
import os
import re
import secrets
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set
from urllib.parse import urlparse

from sqlalchemy import func, inspect as sa_inspect, or_

logger = logging.getLogger(__name__)


def _db_table_has_column(session, table_name: str, column_name: str) -> bool:
    try:
        bind = session.get_bind()
        if bind is None:
            return False
        cols = {c["name"] for c in sa_inspect(bind).get_columns(table_name)}
        return column_name in cols
    except Exception:
        return False

META_PROOF_RE = re.compile(
    r'<meta[^>]+name=["\']musicchain-proof["\'][^>]+content=["\']([^"\']+)["\']',
    re.I,
)
META_PROOF_RE_ALT = re.compile(
    r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+name=["\']musicchain-proof["\']',
    re.I,
)
CHALLENGE_TAG_RE = re.compile(r"#MusicChainVerify", re.I)
CHALLENGE_TOKEN_RE = re.compile(r"MCI3-[A-Z0-9\-]+", re.I)

_BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
_MOBILE_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1"
)
LEVEL_META = {
    1: {"badge": "⚪", "label": "Self-claimed", "key": "self_claimed"},
    2: {"badge": "🟡", "label": "Verified Owner", "key": "proof_of_control"},
    3: {"badge": "🟢", "label": "Community Verified", "key": "community"},
    4: {"badge": "🔵", "label": "Track Evidence", "key": "track_evidence"},
    5: {"badge": "🟣", "label": "Signature Identity", "key": "signature"},
}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def generate_challenge_token(user_id: int) -> str:
    suffix = secrets.token_hex(3).upper()
    return f"MCI3-{int(user_id):06d}-{suffix}"


def _account_age_days(user) -> float:
    signed = getattr(user, "signed_up_at", None) or getattr(user, "created_at", None)
    if not signed:
        return 0.0
    if getattr(signed, "tzinfo", None):
        signed = signed.replace(tzinfo=None)
    return max(0.0, (_utcnow() - signed).total_seconds() / 86400.0)


def _attester_weight(session, attester_id: int, Track, User) -> float:
    try:
        uploads = int(
            session.query(func.count(Track.id))
            .filter(
                Track.user_id == attester_id,
                or_(Track.is_deleted == False, Track.is_deleted.is_(None)),  # noqa: E712
            )
            .scalar()
            or 0
        )
    except Exception:
        uploads = int(getattr(session.query(User).get(attester_id), "total_uploads", 0) or 0)

    age_days = 0.0
    try:
        user = session.query(User).get(attester_id)
        age_days = _account_age_days(user) if user else 0.0
    except Exception:
        pass

    trust = 1.0
    try:
        from blockchain_models import UserI3Profile

        prof = session.query(UserI3Profile).filter_by(user_id=attester_id).first()
        if prof and prof.trust_score:
            trust = float(prof.trust_score)
    except Exception:
        pass

    influence = min(3.0, uploads * 0.15 + age_days / 120.0)
    return round(max(0.1, influence * min(2.0, trust)), 3)


def score_track_claim(
    session,
    *,
    user_id: int,
    track_id: int,
    Track,
    TransactionModel=None,
) -> float:
    """Level 4 evidence for one track claim (0–100, not boolean)."""
    track = (
        session.query(Track)
        .filter(
            Track.id == track_id,
            or_(Track.is_deleted == False, Track.is_deleted.is_(None)),  # noqa: E712
        )
        .first()
    )
    if not track:
        return 0.0

    score = 5.0  # claim exists
    owner_id = int(getattr(track, "user_id", 0) or 0)
    if owner_id == int(user_id):
        score += 35.0
    elif int(getattr(track, "artist_id", 0) or 0) == int(user_id):
        score += 25.0
    else:
        score += 2.0  # disputed / weak

    if getattr(track, "file_hash", None):
        score += 15.0

    if getattr(track, "uploaded_at", None):
        score += 10.0
        try:
            earliest = (
                session.query(func.min(Track.uploaded_at))
                .filter(
                    Track.file_hash == track.file_hash,
                    Track.file_hash.isnot(None),
                    or_(Track.is_deleted == False, Track.is_deleted.is_(None)),  # noqa: E712
                )
                .scalar()
            )
            if earliest and track.uploaded_at == earliest:
                score += 10.0
        except Exception:
            pass

    if TransactionModel is not None:
        try:
            tx_count = (
                session.query(func.count(TransactionModel.id))
                .filter(
                    TransactionModel.track_id == track_id,
                    TransactionModel.tx_type == "track_upload",
                )
                .scalar()
                or 0
            )
            if int(tx_count) > 0:
                score += 15.0
        except Exception:
            pass

    if int(getattr(track, "listenings", 0) or 0) > 0:
        score += 5.0

    return round(min(100.0, score), 1)


def compute_signature_confidence(session, user_id: int, Track, identity_row) -> float:
    """Level 5 — pubkey + consistent upload lineage."""
    pubkey = getattr(identity_row, "creator_pubkey", None) if identity_row else None
    if not pubkey:
        return 0.0

    try:
        tracks = (
            session.query(Track)
            .filter(
                Track.user_id == user_id,
                or_(Track.is_deleted == False, Track.is_deleted.is_(None)),  # noqa: E712
            )
            .all()
        )
    except Exception:
        return 50.0 if pubkey else 0.0

    if not tracks:
        return 40.0

    hashed = sum(1 for t in tracks if getattr(t, "file_hash", None))
    upload_count = len(tracks)
    base = 55.0 + min(35.0, upload_count * 4.0) + min(10.0, hashed * 2.0)
    # Stable pubkey fingerprint bonus
    digest = hashlib.sha256(pubkey.encode()).hexdigest()[:8]
    if digest:
        base += 2.0
    return round(min(99.9, base), 1)


def _community_score(session, user_id: int, CreatorAttestationRow) -> float:
    try:
        rows = (
            session.query(CreatorAttestationRow)
            .filter(CreatorAttestationRow.subject_id == user_id)
            .all()
        )
    except Exception:
        return 0.0
    return round(sum(float(r.weight or 0) for r in rows), 2)


def resolve_identity_level(
    *,
    evidence_score: float,
    website_verified: bool,
    social_verified: bool,
    community_score: float,
    signature_confidence: float,
    has_claim: bool,
) -> int:
    level = 1 if has_claim else 0
    if website_verified or social_verified:
        level = max(level, 2)
    if community_score >= 2.5:
        level = max(level, 3)
    if evidence_score >= 60.0:
        level = max(level, 4)
    if signature_confidence >= 90.0:
        level = max(level, 5)
    return level


def ensure_creator_identity(session, user_id: int, models: Dict[str, Any]):
    """Get or create identity row with challenge token."""
    CreatorIdentityRow = models["CreatorIdentityRow"]
    row = session.query(CreatorIdentityRow).filter_by(user_id=int(user_id)).first()
    if row:
        return row
    row = CreatorIdentityRow(
        user_id=int(user_id),
        challenge_token=generate_challenge_token(user_id),
        level=1,
        level_label=LEVEL_META[1]["key"],
    )
    session.add(row)
    session.flush()
    return row


def recompute_identity(session, user_id: int, models: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Recompute evidence, level, and badges for one creator."""
    if models is None:
        from blockchain_models import Track, TransactionModel, User
        from musicchain.models.identity_chain_store import (
            CreatorAttestationRow,
            CreatorIdentityClaimRow,
            CreatorIdentityProofRow,
            CreatorIdentityRow,
        )

        models = {
            "User": User,
            "Track": Track,
            "TransactionModel": TransactionModel,
            "CreatorIdentityRow": CreatorIdentityRow,
            "CreatorIdentityClaimRow": CreatorIdentityClaimRow,
            "CreatorIdentityProofRow": CreatorIdentityProofRow,
            "CreatorAttestationRow": CreatorAttestationRow,
        }

    uid = int(user_id)
    identity = ensure_creator_identity(session, uid, models)
    Track = models["Track"]
    Claim = models["CreatorIdentityClaimRow"]
    Proof = models["CreatorIdentityProofRow"]
    Attestation = models["CreatorAttestationRow"]
    TransactionModel = models.get("TransactionModel")

    claims = session.query(Claim).filter_by(user_id=uid).all()
    claim_scores = [
        score_track_claim(
            session,
            user_id=uid,
            track_id=int(c.track_id),
            Track=Track,
            TransactionModel=TransactionModel,
        )
        for c in claims
    ]
    track_evidence = round(sum(claim_scores) / len(claim_scores), 1) if claim_scores else 0.0

    for claim, sc in zip(claims, claim_scores):
        claim.evidence_score = sc
        if sc >= 60:
            claim.status = "supported"
        elif sc < 25:
            claim.status = "disputed"

    website_verified = bool(
        session.query(Proof)
        .filter_by(user_id=uid, proof_type="website", status="verified")
        .first()
    )
    social_verified = bool(
        session.query(Proof)
        .filter_by(user_id=uid, proof_type="social", status="verified")
        .first()
    )
    community_score = _community_score(session, uid, Attestation)
    signature_confidence = compute_signature_confidence(session, uid, Track, identity)

    user_row = session.query(models["User"]).get(uid)
    upload_count = int(
        session.query(func.count(Track.id))
        .filter(
            Track.user_id == uid,
            or_(Track.is_deleted == False, Track.is_deleted.is_(None)),  # noqa: E712
        )
        .scalar()
        or 0
    )
    listenings_total = int(
        session.query(func.coalesce(func.sum(Track.listenings), 0))
        .filter(
            Track.user_id == uid,
            or_(Track.is_deleted == False, Track.is_deleted.is_(None)),  # noqa: E712
        )
        .scalar()
        or 0
    )
    account_age_days = _account_age_days(user_row) if user_row else 0.0
    interaction_events = listenings_total  # proxy until triad interaction rollup wired

    # Blend overall evidence (not pay-gated — purely observational)
    age_bonus = min(10.0, account_age_days / 36.5)
    upload_bonus = min(15.0, upload_count * 2.0)
    proof_bonus = (15.0 if website_verified else 0.0) + (10.0 if social_verified else 0.0)
    community_bonus = min(20.0, community_score * 4.0)
    signature_bonus = min(15.0, signature_confidence * 0.15)

    evidence_score = round(
        min(
            100.0,
            track_evidence * 0.45
            + age_bonus
            + upload_bonus
            + proof_bonus
            + community_bonus
            + signature_bonus,
        ),
        1,
    )

    level = resolve_identity_level(
        evidence_score=evidence_score,
        website_verified=website_verified,
        social_verified=social_verified,
        community_score=community_score,
        signature_confidence=signature_confidence,
        has_claim=bool(claims) or bool(identity.self_claim_text),
    )

    identity.evidence_score = evidence_score
    identity.signature_confidence = signature_confidence
    identity.website_verified = website_verified
    identity.social_verified = social_verified
    identity.community_verified = community_score >= 2.5
    identity.level = max(1, level) if level else 1
    identity.level_label = LEVEL_META.get(identity.level, LEVEL_META[1])["key"]
    identity.disputed = any(c.status == "disputed" for c in claims)
    identity.updated_at = _utcnow()

    from musicchain.identity.identity_pressure import build_authenticity_field

    authenticity_field = build_authenticity_field(
        website_verified=website_verified,
        social_verified=social_verified,
        community_score=community_score,
        track_evidence=track_evidence,
        upload_count=upload_count,
        listenings_total=listenings_total,
        account_age_days=account_age_days,
        signature_confidence=signature_confidence,
        interaction_events=interaction_events,
        disputed=identity.disputed,
    )
    if _db_table_has_column(session, "creator_identity", "identity_pressure"):
        identity.identity_pressure = authenticity_field["identity_pressure"]

    meta = LEVEL_META.get(identity.level, LEVEL_META[1])
    return {
        "user_id": uid,
        "challenge_token": identity.challenge_token,
        "level": identity.level,
        "badge": meta["badge"],
        "level_label": meta["label"],
        "evidence_score": evidence_score,
        "identity_pressure": authenticity_field["identity_pressure"],
        "authenticity": authenticity_field,
        "track_evidence": track_evidence,
        "signature_confidence": signature_confidence,
        "community_score": community_score,
        "website_verified": website_verified,
        "social_verified": social_verified,
        "community_verified": identity.community_verified,
        "disputed": identity.disputed,
        "claims": [
            {"track_id": int(c.track_id), "evidence_score": float(c.evidence_score), "status": c.status}
            for c in claims
        ],
    }


def _safe_fetch_html(url: str, *, timeout: float = 8.0, user_agent: Optional[str] = None) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("Only http/https URLs are allowed")
    host = (parsed.hostname or "").lower()
    if not host or host in ("localhost", "127.0.0.1") or host.startswith("192.168.") or host.startswith("10."):
        raise ValueError("Private hosts are not allowed")

    import urllib.request

    req = urllib.request.Request(
        url,
        headers={"User-Agent": user_agent or _BROWSER_UA},
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read(512_000)
    return raw.decode("utf-8", errors="ignore")


def _meta_tags_text(html: str) -> str:
    parts: List[str] = []
    for prop in ("og:description", "og:title", "description", "twitter:description"):
        match = re.search(
            rf'<meta[^>]+(?:property|name)="{re.escape(prop)}"[^>]+content="([^"]*)"',
            html,
            re.I,
        )
        if not match:
            match = re.search(
                rf'<meta[^>]+content="([^"]*)"[^>]+(?:property|name)="{re.escape(prop)}"',
                html,
                re.I,
            )
        if match:
            parts.append(match.group(1))
    return " ".join(parts)


def _json_scripts_text(html: str) -> str:
    chunks = re.findall(
        r'<script[^>]*type="application/json"[^>]*>(.*?)</script>',
        html,
        re.S | re.I,
    )
    return "\n".join(chunks)


def _instagram_oembed_text(post_url: str) -> str:
    import json as _json
    import urllib.parse
    import urllib.request

    try:
        api = (
            "https://api.instagram.com/oembed?url="
            + urllib.parse.quote(post_url, safe="")
        )
        req = urllib.request.Request(api, headers={"User-Agent": _BROWSER_UA})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = _json.loads(resp.read(64_000).decode("utf-8", errors="ignore"))
        return f"{data.get('title') or ''} {data.get('author_name') or ''}"
    except Exception:
        return ""


_FACEBOOK_APP_TOKEN_CACHE: Optional[str] = None


def _facebook_app_access_token() -> Optional[str]:
    """Optional Graph API token for Facebook post/page scrape (env credentials)."""
    global _FACEBOOK_APP_TOKEN_CACHE
    if _FACEBOOK_APP_TOKEN_CACHE:
        return _FACEBOOK_APP_TOKEN_CACHE
    app_id = (os.getenv("FACEBOOK_APP_ID") or "").strip()
    secret = (os.getenv("FACEBOOK_APP_SECRET") or "").strip()
    if not app_id or not secret:
        return None
    import json as _json
    import urllib.parse
    import urllib.request

    try:
        api = (
            "https://graph.facebook.com/oauth/access_token?"
            + urllib.parse.urlencode(
                {
                    "client_id": app_id,
                    "client_secret": secret,
                    "grant_type": "client_credentials",
                }
            )
        )
        req = urllib.request.Request(api, headers={"User-Agent": _BROWSER_UA})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = _json.loads(resp.read(32_000).decode("utf-8", errors="ignore"))
        token = (data.get("access_token") or "").strip()
        if token:
            _FACEBOOK_APP_TOKEN_CACHE = token
        return token or None
    except Exception as exc:
        logger.debug("facebook app token unavailable: %s", exc)
        return None


def _is_facebook_url(url: str) -> bool:
    u = (url or "").lower()
    return "facebook.com" in u or "fb.watch" in u or "fb.com" in u


def _is_facebook_post_url(url: str) -> bool:
    u = (url or "").lower()
    return any(
        marker in u
        for marker in (
            "/posts/",
            "/videos/",
            "/photo",
            "photo.php",
            "story.php",
            "permalink.php",
            "/reel/",
            "/watch",
            "/share/p/",
            "/share/v/",
            "fb.watch",
        )
    )


def facebook_graph_api_configured() -> bool:
    """True when server can call Facebook Graph for post caption reads."""
    return bool((os.getenv("FACEBOOK_APP_ID") or "").strip() and (os.getenv("FACEBOOK_APP_SECRET") or "").strip())


def _is_facebook_login_wall(html: str) -> bool:
    low = (html or "").lower()
    if "log in to facebook" in low or "log into facebook" in low:
        return True
    if "bei facebook anmelden" in low:
        return True
    title = re.search(r"<title[^>]*>([^<]+)</title>", low, re.I)
    if title and "log in" in title.group(1) and "facebook" in title.group(1):
        return True
    return False


def _normalize_facebook_html_text(html: str) -> str:
    text = html or ""
    text = text.replace("\\u0023", "#").replace("\\u0026", "&")

    def _uni(m: re.Match) -> str:
        try:
            return chr(int(m.group(1), 16))
        except Exception:
            return m.group(0)

    return re.sub(r"\\u([0-9a-fA-F]{4})", _uni, text)


def _facebook_decode_embedded_text(html: str) -> str:
    """Pull caption-like strings from Facebook's escaped inline JSON."""
    text = _normalize_facebook_html_text(html or "")
    text = text.replace('\\"', '"').replace("\\/", "/").replace("\\n", "\n")
    parts: List[str] = [text]
    for pat in (
        r'"message"\s*:\s*"([^"]{4,4000})"',
        r'"text"\s*:\s*"([^"]{4,4000})"',
        r'"story_message"\s*:\s*"([^"]{4,4000})"',
        r'"post_message"\s*:\s*"([^"]{4,4000})"',
        r'"body"\s*:\s*\{\s*"text"\s*:\s*"([^"]{4,4000})"',
    ):
        parts.extend(re.findall(pat, text, re.I))
    return "\n".join(p for p in parts if p)


def _facebook_graph_field_text(data: Dict[str, Any]) -> str:
    parts: List[str] = []
    for key in ("message", "description", "title"):
        val = data.get(key)
        if isinstance(val, str) and val.strip():
            parts.append(val.strip())
    og = data.get("og_object")
    if isinstance(og, dict):
        for key in ("description", "title"):
            val = og.get(key)
            if isinstance(val, str) and val.strip():
                parts.append(val.strip())
    return " ".join(parts)


def _facebook_graph_scrape_text(target_url: str) -> str:
    import json as _json
    import urllib.parse
    import urllib.request

    token = _facebook_app_access_token()
    if not token:
        return ""
    parts: List[str] = []
    queries = [
        {"id": target_url, "fields": "message,description,og_object"},
        {"id": target_url, "scrape": "true"},
    ]
    for params in queries:
        try:
            api = (
                "https://graph.facebook.com/v25.0/?"
                + urllib.parse.urlencode({**params, "access_token": token})
            )
            req = urllib.request.Request(api, headers={"User-Agent": _BROWSER_UA})
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = _json.loads(resp.read(128_000).decode("utf-8", errors="ignore"))
            chunk = _facebook_graph_field_text(data)
            if chunk:
                parts.append(chunk)
        except Exception as exc:
            logger.debug("facebook graph fetch failed: %s", exc)
    return " ".join(parts)


def _facebook_oembed_text(target_url: str) -> str:
    import json as _json
    import re as _re
    import urllib.parse
    import urllib.request

    token = _facebook_app_access_token()
    if not token:
        return ""
    try:
        api = (
            "https://graph.facebook.com/v25.0/oembed_post?"
            + urllib.parse.urlencode({"url": target_url, "access_token": token})
        )
        req = urllib.request.Request(api, headers={"User-Agent": _BROWSER_UA})
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = _json.loads(resp.read(128_000).decode("utf-8", errors="ignore"))
        html = data.get("html") or ""
        plain = _re.sub(r"<[^>]+>", " ", html)
        return f"{plain} {data.get('author_name') or ''}"
    except Exception as exc:
        logger.debug("facebook oembed failed: %s", exc)
        return ""


def collect_social_proof_text(
    profile_url: str,
    *,
    platform: str = "",
    post_url: str = "",
) -> str:
    """Aggregate public HTML/meta/JSON text for social proof matching."""
    blobs: List[str] = []
    plat = (platform or "").lower()
    post = (post_url or "").strip()
    profile = (profile_url or "").strip()

    urls: List[str] = []
    if plat == "facebook" and post and _is_facebook_post_url(post):
        urls.append(post)
    else:
        for candidate in (profile, post):
            if candidate and candidate not in urls:
                urls.append(candidate)
            if candidate and plat == "mixcloud":
                canon = _canonical_mixcloud_profile_url(candidate)
                if canon and canon not in urls:
                    urls.append(canon)

    mixcloud_sources: Set[str] = set()
    for url in urls:
        if "mixcloud.com" in url.lower():
            mixcloud_sources.add(url)
            canon = _canonical_mixcloud_profile_url(url)
            if canon:
                mixcloud_sources.add(canon)
    for src in mixcloud_sources:
        blobs.append(_mixcloud_api_bio(src))

    for url in urls:
        if _is_facebook_url(url):
            user_agents = (_MOBILE_UA,)
        else:
            user_agents = (_BROWSER_UA, _MOBILE_UA)
        fetched = False
        for ua in user_agents:
            try:
                html = _safe_fetch_html(url, user_agent=ua, timeout=12.0)
            except Exception:
                continue
            if _is_facebook_url(url) and _is_facebook_login_wall(html):
                continue
            fetched = True
            norm = _normalize_facebook_html_text(html)
            blobs.extend([html, norm, _meta_tags_text(html), _json_scripts_text(html)])
            if _is_facebook_url(url):
                blobs.append(_facebook_decode_embedded_text(html))
            if "instagram.com" in url.lower() and ("/p/" in url or "/reel/" in url):
                blobs.append(_instagram_oembed_text(url))
            if _is_facebook_url(url):
                blobs.append(_facebook_graph_scrape_text(url))
                if _is_facebook_post_url(url):
                    blobs.append(_facebook_oembed_text(url))
            break
        if _is_facebook_url(url) and _is_facebook_post_url(url) and not fetched:
            blobs.append(_facebook_graph_scrape_text(url))
            blobs.append(_facebook_oembed_text(url))

    return "\n".join(part for part in blobs if part)


def _social_proof_matches(haystack: str, token: str) -> Dict[str, bool]:
    upper = (haystack or "").upper()
    token_upper = (token or "").upper()
    has_tag = bool(CHALLENGE_TAG_RE.search(upper))
    has_token = bool(token_upper and token_upper in upper) or bool(
        CHALLENGE_TOKEN_RE.search(upper)
    )
    return {
        "verified": bool(has_tag and has_token),
        "has_tag": has_tag,
        "has_token": has_token,
    }


def _social_proof_hint(
    platform: str,
    *,
    has_tag: bool,
    has_token: bool,
    post_url: str = "",
    haystack_len: int = 0,
) -> Optional[str]:
    plat = (platform or "").lower()
    if plat in ("mixcloud",) and not has_tag and not has_token:
        return (
            "Put #MusicChainVerify and your full token in your Mixcloud profile bio "
            "(not only in a show description). Use your profile URL like "
            "mixcloud.com/yourname — save in Biography, then Verify again."
        )
    if plat in ("facebook",):
        if not (post_url or "").strip():
            return (
                "Facebook profile bios cannot be read automatically (login wall). "
                "Publish a public post with #MusicChainVerify and your full token, "
                "paste that post URL in the Post URL field, then Verify again."
            )
        if haystack_len <= 0 and not facebook_graph_api_configured():
            return (
                "Facebook hides post captions from our server. Paste a public post URL "
                "with #MusicChainVerify and your token in the caption. If it still fails, "
                "ask the site admin to set FACEBOOK_APP_ID and FACEBOOK_APP_SECRET for "
                "Graph API verification."
            )
        return (
            "Facebook blocks profile/bio reads for automated checks (login wall). "
            "Publish a public post with #MusicChainVerify and your full token, "
            "paste that post URL in the Post URL field below, then Verify again. "
            "Or use Option A — verify with your MusicChain profile website."
        )
    if plat in ("instagram",):
        return (
            "Instagram hides bios from most automated checks. Put "
            "#MusicChainVerify and your full token in a public post/reel caption, "
            "paste that post URL in the box below, then press Verify again. "
            "Website meta-tag verification always works if you have a site."
        )
    if plat in ("tiktok",):
        return (
            "If bio verify fails, publish a public TikTok with "
            "#MusicChainVerify and your token in the caption, then verify using that post URL."
        )
    if not has_tag and not has_token:
        return "Add #MusicChainVerify and your full challenge token, save, wait ~1 minute, then retry."
    if not has_tag:
        return "Hashtag #MusicChainVerify not found on the public page yet."
    if not has_token:
        return "Challenge token not found on the public page yet — copy it exactly from above."
    return None


def verify_website_proof(session, user_id: int, proof_url: str, models: Dict[str, Any]) -> Dict[str, Any]:
    identity = ensure_creator_identity(session, user_id, models)
    token = identity.challenge_token
    html = _safe_fetch_html(proof_url)
    match = META_PROOF_RE.search(html) or META_PROOF_RE_ALT.search(html)
    found = (match.group(1).strip() if match else "").upper()
    ok = found == token.upper()

    Proof = models["CreatorIdentityProofRow"]
    row = (
        session.query(Proof)
        .filter_by(user_id=user_id, proof_type="website", proof_url=proof_url)
        .first()
    )
    if not row:
        row = Proof(user_id=user_id, proof_type="website", proof_url=proof_url)
        session.add(row)

    row.status = "verified" if ok else "failed"
    row.verified_at = _utcnow() if ok else None
    row.meta = {"expected": token, "found": found or None}
    session.flush()
    return {"verified": ok, "expected": token, "found": found or None}


def verify_social_proof(
    session,
    user_id: int,
    proof_url: str,
    platform: str,
    models: Dict[str, Any],
    *,
    post_url: str = "",
) -> Dict[str, Any]:
    """Best-effort social proof — checks public page text for challenge markers."""
    identity = ensure_creator_identity(session, user_id, models)
    token = identity.challenge_token.upper()
    plat = (platform or "").lower()
    post = (post_url or "").strip()
    if plat == "mixcloud":
        canon = _canonical_mixcloud_profile_url(proof_url)
        if canon:
            proof_url = canon
    if plat == "facebook" and post and _is_facebook_post_url(post) and not _is_facebook_post_url(proof_url):
        proof_url = proof_url or post

    haystack = collect_social_proof_text(
        proof_url,
        platform=platform,
        post_url=post,
    )
    match = _social_proof_matches(haystack, token)
    ok = match["verified"]
    has_tag = match["has_tag"]
    has_token = match["has_token"]
    hint = None if ok else _social_proof_hint(
        platform,
        has_tag=has_tag,
        has_token=has_token,
        post_url=post,
        haystack_len=len(haystack or ""),
    )

    Proof = models["CreatorIdentityProofRow"]
    row = (
        session.query(Proof)
        .filter_by(user_id=user_id, proof_type="social", proof_url=proof_url)
        .first()
    )
    if not row:
        row = Proof(
            user_id=user_id,
            proof_type="social",
            proof_url=proof_url,
            platform=platform or "other",
        )
        session.add(row)

    row.status = "verified" if ok else "failed"
    row.verified_at = _utcnow() if ok else None
    row.meta = {
        "has_tag": has_tag,
        "has_token": has_token,
        "post_url": post or None,
        "haystack_len": len(haystack or ""),
        "facebook_graph": facebook_graph_api_configured(),
        "hint": hint,
    }
    session.flush()
    return {
        "verified": ok,
        "has_tag": has_tag,
        "has_token": has_token,
        "hint": hint,
    }


def build_network_identity_payload(session, creator_ids: Optional[Set[int]] = None) -> Dict[str, Any]:
    """Aggregate Identity Chain stats for Network Terminal."""
    try:
        from blockchain_models import Track, User
        from musicchain.models.identity_chain_store import (
            CreatorAttestationRow,
            CreatorIdentityClaimRow,
            CreatorIdentityProofRow,
            CreatorIdentityRow,
        )
    except Exception as exc:
        logger.debug("identity chain models unavailable: %s", exc)
        return empty_network_identity_payload()

    if creator_ids is None:
        creator_ids = {
            int(row[0])
            for row in session.query(Track.user_id)
            .filter(or_(Track.is_deleted == False, Track.is_deleted.is_(None)))  # noqa: E712
            .distinct()
            .all()
            if row[0] is not None
        }

    creators = len(creator_ids)
    identities = (
        session.query(CreatorIdentityRow)
        .filter(CreatorIdentityRow.user_id.in_(creator_ids) if creator_ids else True)
        .all()
    )
    identity_by_user = {int(i.user_id): i for i in identities}

    from musicchain.identity.identity_pressure import network_identity_pressure_pct

    verified = 0
    disputed = 0
    evidence_scores: List[float] = []
    identity_pressures: List[float] = []
    emerging = 0
    for uid in creator_ids:
        ident = identity_by_user.get(uid)
        if ident:
            if int(ident.level or 1) >= 2:
                verified += 1
            if ident.disputed:
                disputed += 1
            evidence_scores.append(float(ident.evidence_score or 0))
            p = float(getattr(ident, "identity_pressure", 0) or 0)
            if p <= 0:
                p = float(ident.evidence_score or 0) * 0.88
            identity_pressures.append(p)
            if p < 20.0:
                emerging += 1
        else:
            evidence_scores.append(0.0)
            identity_pressures.append(0.0)
            emerging += 1

    proof_counts = {
        "website": int(
            session.query(func.count(CreatorIdentityProofRow.id))
            .filter_by(proof_type="website", status="verified")
            .scalar()
            or 0
        ),
        "social": int(
            session.query(func.count(CreatorIdentityProofRow.id))
            .filter_by(proof_type="social", status="verified")
            .scalar()
            or 0
        ),
        "community": int(session.query(func.count(CreatorAttestationRow.id)).scalar() or 0),
        "signature": int(
            session.query(func.count(CreatorIdentityRow.user_id))
            .filter(CreatorIdentityRow.signature_confidence >= 90.0)
            .scalar()
            or 0
        ),
        "claims": int(session.query(func.count(CreatorIdentityClaimRow.id)).scalar() or 0),
    }

    authenticity = round(sum(evidence_scores) / len(evidence_scores), 1) if evidence_scores else 0.0
    identity_pressure_pct = network_identity_pressure_pct(identity_pressures)
    trust_density = round(min(100.0, identity_pressure_pct * 0.92 + verified / creators * 8 if creators else 0), 1)

    top_rows = sorted(
        (
            (
                int(i.user_id),
                float(i.evidence_score or 0),
                int(i.level or 1),
                float(i.signature_confidence or 0),
            )
            for i in identities
        ),
        key=lambda x: (x[1], x[3], x[2]),
        reverse=True,
    )[:8]

    usernames: Dict[int, str] = {}
    if top_rows:
        for u in session.query(User.id, User.username).filter(User.id.in_([r[0] for r in top_rows])).all():
            usernames[int(u.id)] = u.username or f"user-{u.id}"

    top_verified = []
    for rank, (uid, ev, lvl, sig) in enumerate(top_rows, start=1):
        if ev <= 0 and lvl <= 1:
            continue
        meta = LEVEL_META.get(lvl, LEVEL_META[1])
        top_verified.append(
            {
                "rank": rank,
                "user_id": uid,
                "username": usernames.get(uid, f"user-{uid}"),
                "evidence_score": ev,
                "signature_confidence": sig,
                "level": lvl,
                "badge": meta["badge"],
                "bar": max(0, min(14, int(round(ev / 7.0)))),
            }
        )

    return {
        "title": "Creator Consensus Layer",
        "creators": creators,
        "verified": verified,
        "unverified": max(0, creators - verified),
        "emerging": emerging,
        "disputed": disputed,
        "authenticity_pct": authenticity,
        "identity_pressure_pct": identity_pressure_pct,
        "trust_density_pct": trust_density,
        "proof_counts": proof_counts,
        "levels": LEVEL_META,
        "top_verified_creators": top_verified,
        "philosophy": (
            "Identity Pressure — a living field. Resource, Influence, and Identity pressures "
            "accumulate as evidence; trust delay replaces hard exclusion."
        ),
    }


def empty_network_identity_payload() -> Dict[str, Any]:
    return {
        "title": "Creator Consensus Layer",
        "creators": 0,
        "verified": 0,
        "unverified": 0,
        "emerging": 0,
        "disputed": 0,
        "authenticity_pct": 0.0,
        "identity_pressure_pct": 0.0,
        "trust_density_pct": 0.0,
        "proof_counts": {"website": 0, "social": 0, "community": 0, "signature": 0, "claims": 0},
        "levels": LEVEL_META,
        "top_verified_creators": [],
        "philosophy": "Identity Chain unavailable.",
    }


def identity_public_dict(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Safe subset for profile badges."""
    auth = payload.get("authenticity") or {}
    return {
        "level": payload.get("level", 1),
        "badge": payload.get("badge", "⚪"),
        "level_label": payload.get("level_label", "Self-claimed"),
        "evidence_score": payload.get("evidence_score", 0.0),
        "identity_pressure": payload.get("identity_pressure", auth.get("identity_pressure", 0.0)),
        "consensus_state": auth.get("consensus_state", "EMERGING"),
        "withdrawal_delay_label": auth.get("withdrawal_delay_label", "21d"),
        "trackblock_export_enabled": auth.get("trackblock_export_enabled", False),
        "signature_confidence": payload.get("signature_confidence", 0.0),
        "disputed": payload.get("disputed", False),
        "website_verified": payload.get("website_verified", False),
        "social_verified": payload.get("social_verified", False),
        "verified_channels": payload.get("verified_channels", []),
    }


def public_site_root(base_url: Optional[str] = None) -> str:
    """Canonical site origin for hosted profile proof URLs."""
    root = (base_url or os.getenv("PUBLIC_SITE_URL") or "https://musicchaini3.com").strip()
    return root.rstrip("/")


def musicchain_profile_url(username: str, *, base_url: Optional[str] = None) -> str:
    """Public profile URL — serves <meta name=\"musicchain-proof\"> automatically."""
    handle = (username or "").strip().lstrip("@")
    if not handle:
        raise ValueError("username required")
    return f"{public_site_root(base_url)}/user/{handle}"


# ---------------------------------------------------------------------------
# Verification init — map profile links → proof slots
# ---------------------------------------------------------------------------

VERIFICATION_CHANNELS: List[Dict[str, Any]] = [
    {
        "key": "website",
        "field": "website",
        "proof_type": "website",
        "platform": "website",
        "label": "Website",
        "icon": "🌐",
        "method": "meta_tag",
        "verifiable": True,
        "priority": 1,
    },
    {
        "key": "instagram",
        "field": "instagram",
        "proof_type": "social",
        "platform": "instagram",
        "label": "Instagram",
        "icon": "📸",
        "method": "social_bio",
        "verifiable": True,
        "priority": 2,
    },
    {
        "key": "tiktok",
        "field": "tiktok",
        "proof_type": "social",
        "platform": "tiktok",
        "label": "TikTok",
        "icon": "🎵",
        "method": "social_bio",
        "verifiable": True,
        "priority": 3,
    },
    {
        "key": "youtube",
        "field": "youtube",
        "proof_type": "social",
        "platform": "youtube",
        "label": "YouTube",
        "icon": "▶️",
        "method": "social_bio",
        "verifiable": True,
        "priority": 4,
    },
    {
        "key": "twitter",
        "field": "twitter",
        "proof_type": "social",
        "platform": "x",
        "label": "X / Twitter",
        "icon": "𝕏",
        "method": "social_bio",
        "verifiable": True,
        "priority": 5,
    },
    {
        "key": "facebook",
        "field": "facebook",
        "proof_type": "social",
        "platform": "facebook",
        "label": "Facebook",
        "icon": "📘",
        "method": "social_bio",
        "verifiable": True,
        "requires_post_url": True,
        "priority": 6,
    },
    {
        "key": "soundcloud",
        "field": "soundcloud",
        "proof_type": "social",
        "platform": "soundcloud",
        "label": "SoundCloud",
        "icon": "☁️",
        "method": "social_bio",
        "verifiable": True,
        "priority": 7,
    },
    {
        "key": "bandcamp",
        "field": "bandcamp",
        "proof_type": "social",
        "platform": "bandcamp",
        "label": "Bandcamp",
        "icon": "🎸",
        "method": "social_bio",
        "verifiable": True,
        "priority": 8,
    },
    {
        "key": "mixcloud",
        "field": "mixcloud",
        "proof_type": "social",
        "platform": "mixcloud",
        "label": "Mixcloud",
        "icon": "🎧",
        "method": "social_bio",
        "verifiable": True,
        "priority": 9,
    },
    {
        "key": "vimeo",
        "field": "vimeo",
        "proof_type": "social",
        "platform": "vimeo",
        "label": "Vimeo",
        "icon": "🎬",
        "method": "social_bio",
        "verifiable": True,
        "priority": 10,
    },
    {
        "key": "spotify",
        "field": "spotify",
        "proof_type": "social",
        "platform": "spotify",
        "label": "Spotify",
        "icon": "💚",
        "method": "link_only",
        "verifiable": False,
        "priority": 11,
    },
    {
        "key": "apple_music",
        "field": "apple_music",
        "proof_type": "social",
        "platform": "apple_music",
        "label": "Apple Music",
        "icon": "🍎",
        "method": "link_only",
        "verifiable": False,
        "priority": 12,
    },
    {
        "key": "other_link",
        "field": "other_link",
        "proof_type": "social",
        "platform": "other",
        "label": "Other link",
        "icon": "🔗",
        "method": "social_bio",
        "verifiable": True,
        "priority": 13,
    },
]

_PLATFORM_BASES = {
    "instagram": "https://www.instagram.com/{handle}/",
    "tiktok": "https://www.tiktok.com/@{handle}",
    "youtube": "https://www.youtube.com/@{handle}",
    "x": "https://x.com/{handle}",
    "facebook": "https://www.facebook.com/{handle}",
    "soundcloud": "https://soundcloud.com/{handle}",
    "bandcamp": "https://{handle}.bandcamp.com/",
    "mixcloud": "https://www.mixcloud.com/{handle}/",
    "vimeo": "https://vimeo.com/{handle}",
}


def _canonical_mixcloud_profile_url(value: str) -> Optional[str]:
    """Normalize mixcloud.com/handle and show URLs to profile root."""
    if "mixcloud.com" not in (value or "").lower():
        return None
    candidate = (value or "").strip()
    if not candidate.startswith("http"):
        candidate = f"https://{candidate.lstrip('/')}"
    parsed = urlparse(candidate)
    if "mixcloud.com" not in (parsed.hostname or "").lower():
        return None
    parts = [p for p in (parsed.path or "").strip("/").split("/") if p]
    if not parts:
        return None
    handle = parts[0]
    if "mixcloud.com" in handle.lower():
        return None
    return f"https://www.mixcloud.com/{handle}/"


def _canonical_soundcloud_profile_url(value: str) -> Optional[str]:
    """Normalize soundcloud.com/handle URLs (not track/set permalinks)."""
    if "soundcloud.com" not in (value or "").lower():
        return None
    candidate = (value or "").strip()
    if not candidate.startswith("http"):
        candidate = f"https://{candidate.lstrip('/')}"
    parsed = urlparse(candidate)
    if "soundcloud.com" not in (parsed.hostname or "").lower():
        return None
    parts = [p for p in (parsed.path or "").strip("/").split("/") if p]
    if not parts or parts[0].lower() in ("sets", "tracks", "discover", "stream"):
        return None
    handle = parts[0]
    if "soundcloud.com" in handle.lower():
        return None
    return f"https://soundcloud.com/{handle}"


def _canonical_social_profile_url(platform: str, value: str) -> Optional[str]:
    plat = (platform or "").lower()
    if plat == "mixcloud":
        return _canonical_mixcloud_profile_url(value)
    if plat == "soundcloud":
        return _canonical_soundcloud_profile_url(value)
    return None


def _mixcloud_username_from_url(url: str) -> Optional[str]:
    profile = _canonical_mixcloud_profile_url(url)
    if not profile:
        return None
    parts = [p for p in urlparse(profile).path.strip("/").split("/") if p]
    return parts[0] if parts else None


def _mixcloud_api_bio(target: str) -> str:
    """Fetch public Mixcloud profile bio via api.mixcloud.com (no auth)."""
    import json as _json
    import urllib.parse
    import urllib.request

    user = _mixcloud_username_from_url(target)
    if not user:
        bare = (target or "").strip().lstrip("@").strip("/")
        if bare and "/" not in bare and "mixcloud.com" not in bare.lower():
            user = bare.split("/")[0]
    if not user:
        return ""
    try:
        api = f"https://api.mixcloud.com/{urllib.parse.quote(user)}/"
        req = urllib.request.Request(api, headers={"User-Agent": _BROWSER_UA})
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = _json.loads(resp.read(64_000).decode("utf-8", errors="ignore"))
        for key in ("biog", "bio", "description"):
            val = data.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip()
    except Exception as exc:
        logger.debug("mixcloud api bio failed: %s", exc)
    return ""


def normalize_channel_url(platform: str, raw: Optional[str]) -> Optional[str]:
    """Turn profile field value into a fetchable proof URL."""
    value = (raw or "").strip()
    if not value:
        return None

    canonical = _canonical_social_profile_url(platform, value)
    if canonical:
        return canonical

    if value.startswith("http://") or value.startswith("https://"):
        return value
    if platform == "website" or platform == "other":
        return f"https://{value.lstrip('/')}"
    if platform == "spotify":
        if "spotify.com" in value:
            return f"https://{value.lstrip('/')}" if not value.startswith("http") else value
        return f"https://open.spotify.com/artist/{value}"
    if platform == "apple_music":
        if "music.apple.com" in value or value.startswith("http"):
            return value if value.startswith("http") else f"https://{value}"
        return f"https://music.apple.com/artist/{value}"

    template = _PLATFORM_BASES.get(platform)
    if not template:
        return f"https://{value.lstrip('/')}"
    handle = value.lstrip("@").strip("/")
    if platform == "bandcamp" and "." in handle and "bandcamp.com" in handle:
        return f"https://{handle}" if not handle.startswith("http") else handle
    return template.format(handle=handle)


def _proof_status_for_slot(
    *,
    proof_type: str,
    platform: str,
    proof_url: Optional[str],
    proofs: List[Any],
) -> Dict[str, Any]:
    """Match stored proof rows to a channel slot."""
    if not proof_url:
        return {"status": "missing", "verified": False, "proof_id": None, "verified_at": None}

    normalized = proof_url.rstrip("/")
    matched = None
    for proof in proofs:
        purl = (getattr(proof, "proof_url", None) or "").rstrip("/")
        ptype = getattr(proof, "proof_type", None)
        pplat = (getattr(proof, "platform", None) or "").lower()
        if ptype != proof_type:
            continue
        if purl == normalized or purl == proof_url:
            matched = proof
            break
        if proof_type == "social" and pplat == platform.lower():
            matched = proof
            break

    if not matched:
        return {"status": "ready", "verified": False, "proof_id": None, "verified_at": None}

    status = (getattr(matched, "status", None) or "pending").lower()
    verified = status == "verified"
    verified_at = getattr(matched, "verified_at", None)
    return {
        "status": status,
        "verified": verified,
        "proof_id": int(getattr(matched, "id", 0) or 0) or None,
        "verified_at": verified_at.isoformat() if verified_at else None,
    }


def build_verification_instructions(
    *,
    method: str,
    challenge_token: str,
    platform: str,
    hosted_proof_url: Optional[str] = None,
) -> Dict[str, Any]:
    """Human + machine instructions for Level-2 proof."""
    token = challenge_token or ""
    if method == "meta_tag":
        snippet = f'<meta name="musicchain-proof" content="{token}">'
        payload: Dict[str, Any] = {
            "method": "meta_tag",
            "summary": "Add a meta tag to your site <head> then click Verify.",
            "snippet": snippet,
            "steps": [
                "Open your website HTML <head> section.",
                f"Paste: {snippet}",
                "Publish / save, then press Verify website.",
            ],
        }
        if hosted_proof_url:
            payload["option_a"] = {
                "label": "Option A — MusicChain profile (fastest)",
                "url": hosted_proof_url,
                "summary": (
                    "Your MusicChain profile already includes the proof meta tag. "
                    "Save this URL as Website in Biography, or use Verify with MusicChain profile."
                ),
                "steps": [
                    f"Copy: {hosted_proof_url}",
                    "Biography → Website → paste URL → tick Update → Save.",
                    "Return here → Verify with MusicChain profile (Option A).",
                ],
            }
        return payload
    if method == "social_bio":
        extra = ""
        if platform.lower() == "instagram":
            extra = (
                " If bio Verify fails, publish a public post/reel with the same text "
                "and paste that post URL when verifying."
            )
        elif platform.lower() == "facebook":
            extra = (
                " Facebook profile bios cannot be read automatically — use a public post URL."
            )
        elif platform.lower() == "mixcloud":
            extra = (
                " Use your profile URL (mixcloud.com/yourname), not a single show link. "
                "Put the hashtag and token in your profile bio."
            )
        return {
            "method": "social_bio",
            "summary": (
                f"Add #MusicChainVerify and your token to your {platform} bio "
                f"or a public post caption.{extra}"
            ),
            "snippet": f"#MusicChainVerify {token}",
            "steps": [
                f"Edit your public {platform} profile bio (or publish a post/reel).",
                f"Include hashtag #MusicChainVerify and token {token}.",
                "Save, wait about a minute, then press Verify.",
                (
                    "Instagram: if bio verify fails, paste your public post/reel URL "
                    "in the Post URL field and Verify again."
                    if platform.lower() == "instagram"
                    else (
                        "Facebook: publish a public post with the text above, copy the post URL, "
                        "paste it in Post URL, then Verify (profile bio verify usually fails)."
                        if platform.lower() == "facebook"
                        else "Use the post URL field if the profile bio cannot be read."
                    )
                ),
            ],
        }
    return {
        "method": "link_only",
        "summary": "Link stored on profile — automated proof not available for this platform yet.",
        "snippet": None,
        "steps": ["Profile link is shown for discovery only."],
    }


def build_verification_slots(
    user,
    *,
    challenge_token: str,
    proofs: Optional[List[Any]] = None,
    include_missing: bool = False,
    hosted_proof_url: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Formula: profile field → normalized URL → proof slot → init status.

    Statuses: missing | ready | pending | verified | failed | link_only
    """
    proofs = proofs or []
    slots: List[Dict[str, Any]] = []

    for ch in sorted(VERIFICATION_CHANNELS, key=lambda c: c["priority"]):
        raw = getattr(user, ch["field"], None)
        proof_url = normalize_channel_url(ch["platform"], raw)
        if not proof_url and not include_missing:
            continue

        proof_state = _proof_status_for_slot(
            proof_type=ch["proof_type"],
            platform=ch["platform"],
            proof_url=proof_url,
            proofs=proofs,
        )
        verifiable = bool(ch.get("verifiable"))
        method = ch["method"]
        if not verifiable:
            init_status = "link_only" if proof_url else "missing"
        elif not proof_url:
            init_status = "missing"
        elif proof_state["verified"]:
            init_status = "verified"
        else:
            init_status = proof_state["status"] if proof_state["status"] != "missing" else "ready"

        slot = {
            "key": ch["key"],
            "field": ch["field"],
            "label": ch["label"],
            "icon": ch["icon"],
            "platform": ch["platform"],
            "proof_type": ch["proof_type"],
            "profile_value": raw or None,
            "proof_url": proof_url,
            "verifiable": verifiable,
            "method": method,
            "init_status": init_status,
            "verified": proof_state["verified"],
            "proof_id": proof_state["proof_id"],
            "verified_at": proof_state["verified_at"],
            "requires_post_url": bool(ch.get("requires_post_url")),
        }
        if verifiable and challenge_token:
            slot["instructions"] = build_verification_instructions(
                method=method,
                challenge_token=challenge_token,
                platform=ch["platform"],
                hosted_proof_url=hosted_proof_url if ch["key"] == "website" else None,
            )
        slots.append(slot)

    return slots


def build_identity_init_payload(
    session,
    user_id: int,
    models: Optional[Dict[str, Any]] = None,
    *,
    viewer_id: Optional[int] = None,
    include_missing: bool = True,
) -> Dict[str, Any]:
    """Full identity + verification init for profile UI."""
    identity = recompute_identity(session, user_id, models)
    if models is None:
        from blockchain_models import User
        from musicchain.models.identity_chain_store import CreatorIdentityProofRow

        Proof = CreatorIdentityProofRow
    else:
        Proof = models["CreatorIdentityProofRow"]
        User = models["User"]

    user = session.query(User).get(int(user_id))
    if not user:
        return {"identity": identity_public_dict(identity), "verification": {"slots": []}}

    proofs = session.query(Proof).filter_by(user_id=int(user_id)).all()
    is_owner = viewer_id is not None and int(viewer_id) == int(user_id)
    token = identity.get("challenge_token") if is_owner else ""

    hosted_url = None
    if is_owner and getattr(user, "username", None):
        try:
            hosted_url = musicchain_profile_url(user.username)
        except ValueError:
            hosted_url = None

    slots = build_verification_slots(
        user,
        challenge_token=token,
        proofs=proofs,
        include_missing=include_missing if is_owner else False,
        hosted_proof_url=hosted_url,
    )
    verified_channels = [
        {"key": s["key"], "label": s["label"], "icon": s["icon"], "platform": s["platform"]}
        for s in slots
        if s.get("verified")
    ]
    identity["verified_channels"] = verified_channels

    ready_count = sum(1 for s in slots if s["init_status"] in ("ready", "failed"))
    verified_count = sum(1 for s in slots if s["init_status"] == "verified")
    missing_count = sum(1 for s in slots if s["init_status"] == "missing")

    return {
        "user_id": int(user_id),
        "username": getattr(user, "username", None),
        "is_owner": is_owner,
        "identity": identity_public_dict(identity) if not is_owner else identity,
        "verification": {
            "challenge_token": token if is_owner else None,
            "formula": "profile_field → normalize_url → proof_slot → verify",
            "summary": {
                "configured": len([s for s in slots if s.get("proof_url")]),
                "verified": verified_count,
                "ready": ready_count,
                "missing": missing_count,
            },
            "slots": slots,
            "hashtags": ["#MusicChainVerify"],
            "hosted_proof": (
                {
                    "option": "A",
                    "url": hosted_url,
                    "summary": (
                        "Verify with your MusicChain profile — the proof meta tag is "
                        "already on your public profile page."
                    ),
                }
                if is_owner and hosted_url
                else None
            ),
        },
    }
