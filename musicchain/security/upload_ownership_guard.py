"""WAF and ownership guard for track uploads and third-party media imports.

Ensures authenticated creators can only upload or import media that belongs to
their own MusicChain username or a verified Creator Identity Chain channel, and
blocks attempts to submit or impersonate another artist's username.
"""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass
from typing import Any, Iterable, Optional, Set, Tuple
from urllib.parse import unquote, urlsplit

_SELF_HOSTS = {
    "musicchain.de",
    "www.musicchain.de",
    "musicchain.ithree",
}

# Multi-tenant creator platforms where a verified host alone never authorizes
# the entire domain (ownership must match a handle/channel/profile URL).
_MULTI_TENANT_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
    "soundcloud.com",
    "www.soundcloud.com",
    "m.soundcloud.com",
    "on.soundcloud.com",
    "snd.sc",
    "bandcamp.com",
    "www.bandcamp.com",
    "mixcloud.com",
    "www.mixcloud.com",
    "tiktok.com",
    "www.tiktok.com",
    "m.tiktok.com",
    "vm.tiktok.com",
    "vt.tiktok.com",
    "vimeo.com",
    "www.vimeo.com",
    "player.vimeo.com",
    "x.com",
    "www.x.com",
    "twitter.com",
    "www.twitter.com",
    "mobile.twitter.com",
    "instagram.com",
    "www.instagram.com",
    "facebook.com",
    "www.facebook.com",
    "m.facebook.com",
    "fb.watch",
    "twitch.tv",
    "www.twitch.tv",
    "audius.co",
    "www.audius.co",
    "open.spotify.com",
    "music.apple.com",
}

_SOUNDCLOUD_RESERVED = {
    "discover",
    "stream",
    "charts",
    "search",
    "you",
    "sets",
    "tracks",
    "playlists",
    "stations",
    "messages",
    "notifications",
    "settings",
    "upload",
    "pro",
    "go",
    "popular",
    "people",
    "pages",
    "terms-of-use",
    "imprint",
    "oembed",
}

_MIXCLOUD_RESERVED = {
    "discover",
    "live",
    "categories",
    "search",
    "upload",
    "settings",
    "dashboard",
    "developers",
    "api",
}

_X_RESERVED = {
    "i",
    "intent",
    "search",
    "explore",
    "home",
    "notifications",
    "messages",
    "settings",
    "hashtag",
    "compose",
    "login",
    "signup",
}

_VIMEO_RESERVED = {
    "channels",
    "groups",
    "categories",
    "watch",
    "manage",
    "upload",
    "video",
}

_AUDIUS_RESERVED = {
    "explore",
    "trending",
    "feed",
    "upload",
    "signup",
    "signin",
    "search",
    "playlists",
}

_INSTAGRAM_RESERVED = {
    "p",
    "reel",
    "reels",
    "tv",
    "stories",
    "explore",
    "accounts",
    "direct",
}

_TWITCH_RESERVED = {
    "videos",
    "directory",
    "downloads",
    "settings",
    "subscriptions",
    "inventory",
    "drops",
    "clips",
}

_FACEBOOK_RESERVED = {
    "watch",
    "share",
    "reel",
    "reels",
    "video",
    "videos",
    "groups",
    "events",
    "pages",
    "marketplace",
    "gaming",
    "photo",
    "profile.php",
    "story.php",
    "permalink.php",
}

_BANDCAMP_RESERVED = {"bandcamp", "www", "daily", "get", "artists"}

_UPLOAD_ROUTE_RE = re.compile(r"^/user/([^/]+)/upload_track/?$", re.IGNORECASE)


class OwnershipViolationError(PermissionError):
    """Raised when an upload or external import fails creator ownership checks."""

    def __init__(self, message: str, *, reason: str = "ownership_denied", verdict: Optional[UploadOwnershipVerdict] = None):
        super().__init__(message)
        self.reason = reason
        self.verdict = verdict


@dataclass(frozen=True)
class UploadOwnershipVerdict:
    allowed: bool
    reason: str = ""
    message: str = ""
    status_code: int = 403
    severity: str = "medium"
    matched_identity: Optional[str] = None
    claimed_creator: Optional[str] = None

    @classmethod
    def ok(cls, *, matched_identity: Optional[str] = None) -> UploadOwnershipVerdict:
        return cls(allowed=True, matched_identity=matched_identity)

    @classmethod
    def block(
        cls,
        reason: str,
        message: str,
        *,
        status_code: int = 403,
        severity: str = "medium",
        claimed_creator: Optional[str] = None,
    ) -> UploadOwnershipVerdict:
        return cls(
            allowed=False,
            reason=reason,
            message=message,
            status_code=status_code,
            severity=severity,
            claimed_creator=claimed_creator,
        )


@dataclass(frozen=True)
class AuthorizedCreatorIdentities:
    username: str
    handles: Set[str]
    verified_urls: Set[str]
    verified_hosts: Set[str]


@dataclass(frozen=True)
class UrlCreatorClaim:
    platform: Optional[str]
    handle: Optional[str]
    profile_url: Optional[str]
    host: str
    opaque: bool
    ssrf_blocked: bool = False
    self_host_blocked: bool = False


def _norm_handle(value: Optional[str]) -> str:
    return (value or "").strip().lstrip("@").strip("/").lower()


def _norm_url(value: Optional[str]) -> str:
    raw = (value or "").strip()
    if not raw:
        return ""
    if not raw.startswith(("http://", "https://")):
        raw = f"https://{raw.lstrip('/')}"
    parsed = urlsplit(raw)
    host = (parsed.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    path = (parsed.path or "").rstrip("/").lower()
    return f"{host}{path}"


def _is_private_or_local_host(host: str) -> bool:
    if not host:
        return True
    lower = host.lower().strip("[]")
    if lower in {"localhost", "0.0.0.0"} or lower.endswith((".local", ".internal", ".localhost")):
        return True
    try:
        ip = ipaddress.ip_address(lower)
        return (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
            or ip.is_unspecified
        )
    except ValueError:
        return False


def _is_self_musicchain_host(host: str, request_host: Optional[str] = None) -> bool:
    lower = (host or "").lower()
    if lower in _SELF_HOSTS:
        return True
    if request_host:
        req_clean = request_host.split(":")[0].strip().lower()
        if req_clean and lower == req_clean:
            return True
    return False


def extract_url_creator_claim(url: str, *, request_host: Optional[str] = None) -> UrlCreatorClaim:
    """Extract platform, claimed creator handle, and safety flags from an external URL."""
    raw = (url or "").strip()
    parsed = urlsplit(raw)
    scheme = (parsed.scheme or "").lower()
    host = (parsed.hostname or "").lower()

    if scheme not in {"http", "https"} or not host:
        return UrlCreatorClaim(
            platform=None,
            handle=None,
            profile_url=None,
            host=host,
            opaque=False,
            ssrf_blocked=True,
        )

    if _is_private_or_local_host(host):
        return UrlCreatorClaim(
            platform=None,
            handle=None,
            profile_url=None,
            host=host,
            opaque=False,
            ssrf_blocked=True,
        )

    if _is_self_musicchain_host(host, request_host=request_host):
        return UrlCreatorClaim(
            platform="musicchain",
            handle=None,
            profile_url=None,
            host=host,
            opaque=False,
            self_host_blocked=True,
        )

    parts = [p for p in (parsed.path or "").strip("/").split("/") if p]
    bare_host = host[4:] if host.startswith("www.") else host

    if bare_host in {"on.soundcloud.com", "snd.sc"}:
        return UrlCreatorClaim("soundcloud", None, None, bare_host, opaque=True)

    if bare_host in {"soundcloud.com", "m.soundcloud.com"}:
        if parts and parts[0].lower() not in _SOUNDCLOUD_RESERVED:
            handle = _norm_handle(parts[0])
            return UrlCreatorClaim("soundcloud", handle, f"https://soundcloud.com/{handle}", bare_host, opaque=False)
        return UrlCreatorClaim("soundcloud", None, None, bare_host, opaque=True)

    if bare_host.endswith(".bandcamp.com"):
        sub = bare_host[: -len(".bandcamp.com")].split(".")[0]
        if sub and sub not in _BANDCAMP_RESERVED:
            return UrlCreatorClaim("bandcamp", sub, f"https://{sub}.bandcamp.com", bare_host, opaque=False)
        return UrlCreatorClaim("bandcamp", None, None, bare_host, opaque=True)

    if bare_host == "mixcloud.com":
        if parts and parts[0].lower() not in _MIXCLOUD_RESERVED:
            handle = _norm_handle(parts[0])
            return UrlCreatorClaim("mixcloud", handle, f"https://www.mixcloud.com/{handle}", bare_host, opaque=False)
        return UrlCreatorClaim("mixcloud", None, None, bare_host, opaque=True)

    if bare_host in {"vm.tiktok.com", "vt.tiktok.com"}:
        return UrlCreatorClaim("tiktok", None, None, bare_host, opaque=True)

    if bare_host in {"tiktok.com", "m.tiktok.com"}:
        if parts and parts[0].startswith("@"):
            handle = _norm_handle(parts[0])
            return UrlCreatorClaim("tiktok", handle, f"https://www.tiktok.com/@{handle}", bare_host, opaque=False)
        return UrlCreatorClaim("tiktok", None, None, bare_host, opaque=True)

    if bare_host == "youtu.be":
        return UrlCreatorClaim("youtube", None, None, bare_host, opaque=True)

    if bare_host in {"youtube.com", "m.youtube.com", "music.youtube.com"}:
        if parts:
            first = parts[0]
            if first.startswith("@") and len(first) > 1:
                handle = _norm_handle(first)
                return UrlCreatorClaim("youtube", handle, f"https://www.youtube.com/@{handle}", bare_host, opaque=False)
            if first.lower() in {"c", "user", "channel"} and len(parts) >= 2:
                handle = _norm_handle(parts[1])
                return UrlCreatorClaim(
                    "youtube",
                    handle,
                    f"https://www.youtube.com/{first.lower()}/{parts[1]}",
                    bare_host,
                    opaque=False,
                )
        return UrlCreatorClaim("youtube", None, None, bare_host, opaque=True)

    if bare_host in {"x.com", "twitter.com", "mobile.twitter.com"}:
        if parts and parts[0].lower() not in _X_RESERVED:
            handle = _norm_handle(parts[0])
            return UrlCreatorClaim("x", handle, f"https://x.com/{handle}", bare_host, opaque=False)
        return UrlCreatorClaim("x", None, None, bare_host, opaque=True)

    if bare_host in {"vimeo.com", "player.vimeo.com"}:
        if parts and not parts[0].isdigit() and parts[0].lower() not in _VIMEO_RESERVED:
            handle = _norm_handle(parts[0])
            return UrlCreatorClaim("vimeo", handle, f"https://vimeo.com/{handle}", bare_host, opaque=False)
        return UrlCreatorClaim("vimeo", None, None, bare_host, opaque=True)

    if bare_host == "audius.co":
        if parts and parts[0].lower() not in _AUDIUS_RESERVED:
            handle = _norm_handle(parts[0])
            return UrlCreatorClaim("audius", handle, f"https://audius.co/{handle}", bare_host, opaque=False)
        return UrlCreatorClaim("audius", None, None, bare_host, opaque=True)

    if bare_host == "instagram.com":
        if parts and parts[0].lower() not in _INSTAGRAM_RESERVED:
            handle = _norm_handle(parts[0])
            return UrlCreatorClaim("instagram", handle, f"https://www.instagram.com/{handle}", bare_host, opaque=False)
        return UrlCreatorClaim("instagram", None, None, bare_host, opaque=True)

    if bare_host == "twitch.tv":
        if parts and parts[0].lower() not in _TWITCH_RESERVED:
            handle = _norm_handle(parts[0])
            return UrlCreatorClaim("twitch", handle, f"https://www.twitch.tv/{handle}", bare_host, opaque=False)
        return UrlCreatorClaim("twitch", None, None, bare_host, opaque=True)

    if bare_host in {"facebook.com", "m.facebook.com"}:
        if parts and parts[0].lower() not in _FACEBOOK_RESERVED:
            handle = _norm_handle(parts[0])
            return UrlCreatorClaim("facebook", handle, f"https://www.facebook.com/{handle}", bare_host, opaque=False)
        return UrlCreatorClaim("facebook", None, None, bare_host, opaque=True)

    return UrlCreatorClaim(None, None, None, bare_host, opaque=True)


def _extract_handles_and_urls_from_proof(proof_url: str, proof_type: Optional[str], meta: Any) -> Tuple[Set[str], Set[str], Set[str]]:
    handles: Set[str] = set()
    urls: Set[str] = set()
    hosts: Set[str] = set()

    if proof_url:
        norm_u = _norm_url(proof_url)
        if norm_u:
            urls.add(norm_u)
        claim = extract_url_creator_claim(proof_url)
        if claim.handle:
            handles.add(claim.handle)
        if claim.profile_url:
            urls.add(_norm_url(claim.profile_url))
        if (
            (proof_type or "").lower() == "website"
            and claim.host
            and claim.host not in _MULTI_TENANT_HOSTS
            and not _is_self_musicchain_host(claim.host)
        ):
            hosts.add(claim.host)

    if isinstance(meta, dict):
        for key in ("handle", "channel_id", "uploader_id", "username"):
            val = _norm_handle(meta.get(key))
            if val:
                handles.add(val)
        for key in ("canonical_url", "profile_url", "channel_url", "uploader_url"):
            u = meta.get(key)
            if isinstance(u, str) and u.strip():
                urls.add(_norm_url(u))
                c = extract_url_creator_claim(u)
                if c.handle:
                    handles.add(c.handle)
                if c.profile_url:
                    urls.add(_norm_url(c.profile_url))

    return handles, urls, hosts


def collect_user_authorized_identities(user, session=None) -> AuthorizedCreatorIdentities:
    """Collect the user's MusicChain username and verified Creator Identity channels."""
    username = (getattr(user, "username", None) or "").strip()
    handles: Set[str] = set()
    verified_urls: Set[str] = set()
    verified_hosts: Set[str] = set()

    if username:
        handles.add(_norm_handle(username))

    user_id = getattr(user, "id", None)
    if user_id is not None and session is not None:
        try:
            from musicchain.models.identity_chain_store import CreatorIdentityProofRow

            proofs = (
                session.query(CreatorIdentityProofRow)
                .filter_by(user_id=int(user_id), status="verified")
                .all()
            )
            for proof in proofs:
                h_set, u_set, host_set = _extract_handles_and_urls_from_proof(
                    getattr(proof, "proof_url", "") or "",
                    getattr(proof, "proof_type", None),
                    getattr(proof, "meta", None),
                )
                handles.update(h_set)
                verified_urls.update(u_set)
                verified_hosts.update(host_set)
        except Exception:
            # Fail closed: if identity proof table is absent/unavailable, only username matches.
            pass

    return AuthorizedCreatorIdentities(
        username=username,
        handles=handles,
        verified_urls=verified_urls,
        verified_hosts=verified_hosts,
    )


def _claim_matches_identities(claim: UrlCreatorClaim, identities: AuthorizedCreatorIdentities) -> Optional[str]:
    if claim.host and claim.host in identities.verified_hosts:
        return f"verified_website:{claim.host}"
    if claim.profile_url and _norm_url(claim.profile_url) in identities.verified_urls:
        return f"verified_profile:{claim.profile_url}"
    if claim.handle and claim.handle in identities.handles:
        return f"handle:{claim.handle}"
    return None


def verify_artistname_matches_user(submitted_artist: Optional[str], user) -> UploadOwnershipVerdict:
    """Reject any explicit artist/creator name that does not match the logged-in username."""
    username = (getattr(user, "username", None) or "").strip()
    if not username:
        return UploadOwnershipVerdict.block(
            "unauthenticated_user",
            "⚠️ Authentication required for uploads.",
            status_code=401,
            severity="medium",
        )
    candidate = (submitted_artist or "").strip()
    if not candidate:
        return UploadOwnershipVerdict.ok(matched_identity=username)
    if candidate.lower() != username.lower():
        return UploadOwnershipVerdict.block(
            "spoofed_artistname",
            f"⚠️ WAF Security: Creator name '{candidate}' does not match your username '{username}'.",
            status_code=403,
            severity="high",
            claimed_creator=candidate,
        )
    return UploadOwnershipVerdict.ok(matched_identity=username)


def check_external_url_preflight(
    url: str,
    user,
    *,
    session=None,
    request_host: Optional[str] = None,
) -> UploadOwnershipVerdict:
    """Pre-download WAF check for external media URLs."""
    username = (getattr(user, "username", None) or "").strip()
    if not username:
        return UploadOwnershipVerdict.block(
            "unauthenticated_user",
            "⚠️ Authentication required for media import.",
            status_code=401,
        )

    claim = extract_url_creator_claim(url, request_host=request_host)
    if claim.ssrf_blocked:
        return UploadOwnershipVerdict.block(
            "ssrf_or_invalid_url",
            "⚠️ WAF Security: Invalid or restricted external media URL.",
            status_code=403,
            severity="high",
        )
    if claim.self_host_blocked:
        return UploadOwnershipVerdict.block(
            "self_domain_import_blocked",
            "⚠️ WAF Security: Importing directly from MusicChain URLs is not permitted.",
            status_code=403,
            severity="high",
        )

    identities = collect_user_authorized_identities(user, session=session)
    matched = _claim_matches_identities(claim, identities)
    if matched:
        return UploadOwnershipVerdict.ok(matched_identity=matched)

    if claim.handle:
        return UploadOwnershipVerdict.block(
            "external_url_creator_mismatch",
            (
                f"⚠️ WAF Security: External creator '{claim.handle}' on {claim.platform or claim.host} "
                f"does not match your username '{username}' or a verified Creator Identity channel."
            ),
            status_code=403,
            severity="medium",
            claimed_creator=claim.handle,
        )

    # Opaque URL (e.g. youtube.com/watch?v=..., youtu.be/..., on.soundcloud.com/...)
    # Defer final verification to Phase 2 after metadata extraction.
    return UploadOwnershipVerdict.ok(matched_identity="deferred_to_metadata")


def verify_extracted_media_ownership(
    url: str,
    info: Optional[dict],
    user,
    *,
    session=None,
    request_host: Optional[str] = None,
) -> UploadOwnershipVerdict:
    """Phase 2 WAF check: verify yt-dlp metadata belongs to the logged-in creator."""
    username = (getattr(user, "username", None) or "").strip()
    if not username:
        return UploadOwnershipVerdict.block(
            "unauthenticated_user",
            "⚠️ Authentication required for media import.",
            status_code=401,
        )

    if not info or not isinstance(info, dict):
        return UploadOwnershipVerdict.block(
            "missing_external_metadata",
            "⚠️ WAF Security: Could not verify external creator ownership (missing metadata).",
            status_code=403,
            severity="medium",
        )

    if "entries" in info:
        return UploadOwnershipVerdict.block(
            "playlist_not_allowed",
            "⚠️ Use a link to a single track instead of a playlist or profile.",
            status_code=400,
            severity="low",
        )

    identities = collect_user_authorized_identities(user, session=session)

    # 1. Check original URL + resolved webpage_url + uploader_url + channel_url
    url_candidates = [url]
    for key in ("webpage_url", "original_url", "uploader_url", "channel_url"):
        val = info.get(key)
        if isinstance(val, str) and val.strip():
            url_candidates.append(val.strip())

    url_claimed_handles = []
    for candidate_url in url_candidates:
        claim = extract_url_creator_claim(candidate_url, request_host=request_host)
        if claim.ssrf_blocked or claim.self_host_blocked:
            return UploadOwnershipVerdict.block(
                "restricted_resolved_url",
                "⚠️ WAF Security: External media resolved to a restricted URL.",
                status_code=403,
                severity="high",
            )
        matched = _claim_matches_identities(claim, identities)
        if matched:
            return UploadOwnershipVerdict.ok(matched_identity=matched)
        if claim.handle:
            url_claimed_handles.append(claim.handle)

    # 2. Check account/channel metadata fields returned by yt-dlp
    for key in ("uploader_id", "channel_id", "uploader", "channel"):
        raw_val = info.get(key)
        if not isinstance(raw_val, str) or not raw_val.strip():
            continue
        norm = _norm_handle(raw_val)
        if norm and norm in identities.handles:
            return UploadOwnershipVerdict.ok(matched_identity=f"{key}:{raw_val.strip()}")

    claimed = (
        info.get("uploader")
        or info.get("channel")
        or info.get("uploader_id")
        or (url_claimed_handles[0] if url_claimed_handles else None)
        or "unknown"
    )
    return UploadOwnershipVerdict.block(
        "external_metadata_creator_mismatch",
        (
            f"⚠️ WAF Security: Imported track belongs to '{claimed}', which does not match "
            f"your MusicChain username '{username}' or any verified Creator Identity channel."
        ),
        status_code=403,
        severity="medium",
        claimed_creator=str(claimed)[:100],
    )


def _extract_request_payload_fields(req) -> Tuple[Optional[str], Optional[str]]:
    """Safely read (artist_field, external_url) from form or JSON request."""
    artist_val: Optional[str] = None
    url_val: Optional[str] = None

    try:
        if getattr(req, "is_json", False):
            data = req.get_json(silent=True)
            if isinstance(data, dict):
                for key in ("artistname", "artist", "artist_name"):
                    if data.get(key):
                        artist_val = str(data.get(key)).strip()
                        break
                if not artist_val and isinstance(data.get("track_info"), dict):
                    ti = data["track_info"]
                    for key in ("artistname", "artist", "artist_name"):
                        if ti.get(key):
                            artist_val = str(ti.get(key)).strip()
                            break
                for key in ("media_url", "url"):
                    if data.get(key):
                        url_val = str(data.get(key)).strip()
                        break
        elif getattr(req, "form", None):
            for key in ("artistname", "artist", "artist_name"):
                val = (req.form.get(key) or "").strip()
                if val:
                    artist_val = val
                    break
            for key in ("media_url", "url"):
                val = (req.form.get(key) or "").strip()
                if val:
                    url_val = val
                    break
    except Exception:
        pass

    return artist_val, url_val


def is_protected_upload_or_import_path(path: str) -> bool:
    lower = (path or "").lower()
    if _UPLOAD_ROUTE_RE.match(lower):
        return True
    if lower in {"/upload/process", "/edit_track", "/media/host"}:
        return True
    if lower.startswith("/edit_track/"):
        return True
    if lower.startswith("/upload/") and lower.endswith("/edit"):
        return True
    if lower.startswith(("/scp/streaming/", "/platform/")):
        return True
    return False


def assess_upload_request_ownership(req, user, *, session=None) -> UploadOwnershipVerdict:
    """WAF perimeter check for upload, edit, and third-party import HTTP requests."""
    path = getattr(req, "path", "") or ""
    if not is_protected_upload_or_import_path(path):
        return UploadOwnershipVerdict.ok()

    username = (getattr(user, "username", None) or "").strip()
    if not username:
        return UploadOwnershipVerdict.ok()

    # 1. Cross-account /user/<target>/upload_track protection (GET and POST)
    match = _UPLOAD_ROUTE_RE.match(path)
    if match:
        target_username = unquote(match.group(1))
        if target_username.strip().lower() != username.lower():
            return UploadOwnershipVerdict.block(
                "cross_account_upload_route",
                f"⚠️ WAF Security: You can only upload to your own account ('{username}'), not '{target_username}'.",
                status_code=403,
                severity="high",
                claimed_creator=target_username,
            )

    method = (getattr(req, "method", "GET") or "GET").upper()
    if method not in {"POST", "PUT", "PATCH"}:
        return UploadOwnershipVerdict.ok()

    artist_val, url_val = _extract_request_payload_fields(req)

    # 2. Prevent submitting someone else's username/artistname
    if artist_val:
        artist_verdict = verify_artistname_matches_user(artist_val, user)
        if not artist_verdict.allowed:
            return artist_verdict

    # 3. External URL preflight ownership check
    if url_val:
        req_host = None
        try:
            req_host = getattr(req, "host", None)
        except Exception:
            req_host = None
        return check_external_url_preflight(url_val, user, session=session, request_host=req_host)

    return UploadOwnershipVerdict.ok()


def record_ownership_waf_event(verdict: UploadOwnershipVerdict, *, url: Optional[str] = None) -> None:
    """Record a WAF SecurityEvent when an upload/import ownership check fails."""
    if verdict.allowed:
        return
    try:
        from security_waf import record_security_event

        detail = f"WAF UploadOwnership [{verdict.reason}]"
        if verdict.claimed_creator:
            detail += f" claimed={verdict.claimed_creator!r}"
        if url:
            detail += f" url={url[:180]!r}"
        record_security_event(detail, severity=verdict.severity, status_code=verdict.status_code)
    except Exception:
        pass
