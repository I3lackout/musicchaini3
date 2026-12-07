"""Zero-PII bridge between musicchaini3 (Core + Council V0.2) and Cloud I3 Guardian.

Aligned 1:1 with the `i3-guardian-v0.1` wire contract (`prototypes/i3_guardian_node`):
- Zero PII: only synthetic scenario identifiers, governance/moderation scopes, and
  `normal` / `anomaly` signal classification ever leave the application boundary.
- Default-disabled & fail-closed: ordinary page requests and governance queries
  never perform implicit network I/O or raise when Cloud Guardian is unconfigured.
- Advisory/simulation only: Cloud Guardian responses can never grant
  `authorized=True`, trigger automatic enforcement, or mutate balances/treasury.
- Imports cleanly in minimal CI virtualenvs where `cryptography` is optional.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass
import hashlib
import hmac
import json
import math
import os
from pathlib import Path
import re
import stat
import threading
import time
from typing import Any, Callable, Dict, Mapping, Optional
import urllib.error
import urllib.parse
import urllib.request
import uuid

from musicchain.security.i3_guardian import VALID_GUARDIAN_SCOPES

try:  # Optional in minimal CI `.venv`; full Ed25519 + WIF ES256 active when installed.
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.asymmetric.ed25519 import (
        Ed25519PrivateKey,
        Ed25519PublicKey,
    )
    from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature

    _CRYPTO_AVAILABLE = True
except ImportError:  # pragma: no cover - covered in minimal `.venv`
    InvalidSignature = Exception  # type: ignore[misc,assignment]
    hashes = None  # type: ignore[assignment]
    serialization = None  # type: ignore[assignment]
    ec = None  # type: ignore[assignment]
    decode_dss_signature = None  # type: ignore[assignment]
    Ed25519PrivateKey = Any  # type: ignore[misc,assignment]
    Ed25519PublicKey = Any  # type: ignore[misc,assignment]
    _CRYPTO_AVAILABLE = False

GUARDIAN_CLOUD_PROTOCOL_VERSION = "i3-guardian-v0.1"
GUARDIAN_REQUEST_DOMAIN = "i3-guardian-request-v1"
GUARDIAN_RESPONSE_DOMAIN = "i3-guardian-response-v1"
GUARDIAN_DECISION_PATH = "/v1/decisions/simulate"
GUARDIAN_READINESS_PATH = "/v1/diagnostics/readiness"
GUARDIAN_CLOUD_DEFAULT_PROJECT = "musicchain-i3-guardian"
GUARDIAN_CLOUD_DEFAULT_REGION = "europe-west3"
GUARDIAN_CLOUD_DEFAULT_SERVICE = "i3-guardian-node"
GUARDIAN_CLOUD_DEFAULT_SA = "i3-guardian-runtime@musicchain-i3-guardian.iam.gserviceaccount.com"
GUARDIAN_MAX_SKEW_SECONDS = 60
GUARDIAN_MAX_BODY_BYTES = 4096

_RUN_APP_ORIGIN_RE = re.compile(
    r"https://(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+run\.app\Z"
)
_ID_TOKEN_RE = re.compile(r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\Z")
_KEY_ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
_UUID4_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
)
_SCENARIO_SAFE_RE = re.compile(r"[^a-z0-9-]+")
_ALLOWED_SCOPES_FOR_CLOUD = set(VALID_GUARDIAN_SCOPES)


class GuardianCloudBridgeError(ValueError):
    """Fail-closed validation or wire-contract error for Cloud I3 Guardian."""


@dataclass(frozen=True)
class GuardianCloudResult:
    verified: bool
    authorized: bool
    enforcement: bool
    reason: str
    outcome: Optional[str] = None
    request_id: Optional[str] = None
    response: Optional[Dict[str, Any]] = None

    def __post_init__(self) -> None:
        if self.authorized or self.enforcement:
            raise RuntimeError("Guardian V0.1 bridge cannot grant authorization or enforcement.")


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(newurl, code, f"Redirect blocked ({code})", headers, fp)


def _direct_no_proxy_open(request: urllib.request.Request, timeout: float):
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        _NoRedirectHandler(),
    )
    return opener.open(request, timeout=timeout)


def build_zero_pii_guardian_payload(
    *,
    scope: str,
    signal: str,
    scenario_tag: str,
) -> Dict[str, str]:
    """Construct a strict zero-PII signal envelope aligned with i3-guardian-v0.1."""
    clean_scope = (scope or "").strip().lower()
    if clean_scope not in _ALLOWED_SCOPES_FOR_CLOUD:
        clean_scope = "social"
    clean_signal = "anomaly" if signal == "anomaly" else "normal"
    slug = _SCENARIO_SAFE_RE.sub("-", (scenario_tag or "moderation").lower()).strip("-") or "moderation"
    return {
        "scenario_id": f"synthetic-{slug}"[:58],
        "scope": clean_scope,
        "signal": clean_signal,
    }


def is_valid_cloud_run_origin(origin: str) -> bool:
    return bool(origin and _RUN_APP_ORIGIN_RE.fullmatch(origin.strip()))


def get_guardian_cloud_status(environ: Optional[Mapping[str, str]] = None) -> Dict[str, Any]:
    """Return read-only configuration and safety boundaries for Cloud Guardian (no I/O)."""
    env = os.environ if environ is None else environ
    enabled_flag = (env.get("I3_GUARDIAN_CLOUD_ENABLED") or "").strip().lower() in {
        "1",
        "true",
        "yes",
    }
    raw_url = (env.get("I3_GUARDIAN_CLOUD_URL") or "").strip().rstrip("/")
    valid_url = is_valid_cloud_run_origin(raw_url)
    project_id = (env.get("I3_GUARDIAN_CLOUD_PROJECT") or GUARDIAN_CLOUD_DEFAULT_PROJECT).strip()
    runtime_sa = (
        env.get("I3_GUARDIAN_RUNTIME_SA")
        or (
            f"i3-guardian-runtime@{project_id}.iam.gserviceaccount.com"
            if project_id
            else GUARDIAN_CLOUD_DEFAULT_SA
        )
    ).strip()
    configured = bool(enabled_flag and valid_url)
    wif_configured = bool(
        configured
        and (env.get("I3_GUARDIAN_WIF_AUDIENCE") or "").strip()
        and (env.get("I3_GUARDIAN_CALLER_SA") or "").strip()
        and (env.get("I3_GUARDIAN_KEY_DIR") or "").strip()
    )
    return {
        "configured": configured,
        "wif_configured": wif_configured,
        "connected_to_cloud_guardian": False,
        "protocol_version": GUARDIAN_CLOUD_PROTOCOL_VERSION,
        "target_project": project_id or GUARDIAN_CLOUD_DEFAULT_PROJECT,
        "region": GUARDIAN_CLOUD_DEFAULT_REGION,
        "service_name": GUARDIAN_CLOUD_DEFAULT_SERVICE,
        "runtime_service_account": runtime_sa,
        "service_url": raw_url if valid_url else None,
        "crypto_available": _CRYPTO_AVAILABLE,
        "pii_exported": False,
        "financial_write_access": False,
        "auto_enforcement_by_cloud": False,
        "scopes_supported": list(VALID_GUARDIAN_SCOPES),
    }


def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical_json_bytes(document: Mapping[str, Any]) -> bytes:
    return json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def _canonical_request_bytes(
    *,
    key_id: str,
    request_id: str,
    path: str,
    timestamp: int,
    nonce: str,
    body_sha256: str,
) -> bytes:
    if path not in {GUARDIAN_DECISION_PATH, GUARDIAN_READINESS_PATH}:
        raise GuardianCloudBridgeError("unexpected_target")
    if not _KEY_ID_RE.fullmatch(key_id):
        raise GuardianCloudBridgeError("invalid_key_id")
    if not _UUID4_RE.fullmatch(request_id):
        raise GuardianCloudBridgeError("invalid_request_id")
    if not _HEX64_RE.fullmatch(nonce) or not _HEX64_RE.fullmatch(body_sha256):
        raise GuardianCloudBridgeError("invalid_hex_token")
    lines = (
        GUARDIAN_REQUEST_DOMAIN,
        f"protocol_version:{GUARDIAN_CLOUD_PROTOCOL_VERSION}",
        f"key_id:{key_id}",
        f"request_id:{request_id}",
        "method:POST",
        f"path:{path}",
        f"timestamp:{timestamp}",
        f"nonce:{nonce}",
        f"body_sha256:{body_sha256}",
    )
    return ("\n".join(lines) + "\n").encode("ascii")


def _canonical_response_bytes(
    *,
    protocol_version: str,
    key_id: str,
    request_id: str,
    request_body_sha256: str,
    method: str,
    path: str,
    request_timestamp: int,
    request_nonce: str,
    timestamp: int,
    nonce: str,
    body_sha256: str,
) -> bytes:
    if protocol_version != GUARDIAN_CLOUD_PROTOCOL_VERSION or method != "POST":
        raise GuardianCloudBridgeError("malformed_response")
    if path not in {GUARDIAN_DECISION_PATH, GUARDIAN_READINESS_PATH}:
        raise GuardianCloudBridgeError("malformed_response")
    if not _KEY_ID_RE.fullmatch(key_id) or not _UUID4_RE.fullmatch(request_id):
        raise GuardianCloudBridgeError("malformed_response")
    if not all(
        _HEX64_RE.fullmatch(v)
        for v in (request_body_sha256, request_nonce, nonce, body_sha256)
    ):
        raise GuardianCloudBridgeError("malformed_response")
    if hmac.compare_digest(request_nonce, nonce):
        raise GuardianCloudBridgeError("nonce_reused_inside_response")
    lines = (
        GUARDIAN_RESPONSE_DOMAIN,
        f"protocol_version:{protocol_version}",
        f"key_id:{key_id}",
        f"request_id:{request_id}",
        f"request_body_sha256:{request_body_sha256}",
        f"method:{method}",
        f"path:{path}",
        f"request_timestamp:{request_timestamp}",
        f"request_nonce:{request_nonce}",
        f"timestamp:{timestamp}",
        f"nonce:{nonce}",
        f"body_sha256:{body_sha256}",
    )
    return ("\n".join(lines) + "\n").encode("ascii")


def _reject_duplicate_keys(pairs):
    doc = {}
    for k, v in pairs:
        if k in doc:
            raise ValueError("duplicate key")
        doc[k] = v
    return doc


class GuardianCloudBridgeClient:
    """Fail-closed HTTPS client for signed i3-guardian-v0.1 simulation/readiness probes."""

    def __init__(
        self,
        origin: str,
        *,
        core_private_key: Any = None,
        core_key_id: str = "core-local-v1",
        guardian_public_key: Any = None,
        guardian_key_id: str = "guardian-local-v1",
        token_provider: Optional[Callable[[str], str]] = None,
        timeout: float = 8.0,
        opener: Callable[..., Any] = _direct_no_proxy_open,
        clock: Callable[[], float] = time.time,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        if not is_valid_cloud_run_origin(origin):
            raise GuardianCloudBridgeError("an exact HTTPS run.app origin is required")
        if isinstance(timeout, bool) or not math.isfinite(timeout) or not (0 < timeout <= 8.0):
            raise GuardianCloudBridgeError("timeout must be in (0, 8] seconds")
        self.origin = origin.strip().rstrip("/")
        self.core_private_key = core_private_key
        self.core_key_id = core_key_id
        self.guardian_public_key = guardian_public_key
        self.guardian_key_id = guardian_key_id
        self.token_provider = token_provider
        self.timeout = float(timeout)
        self.opener = opener
        self.clock = clock
        self.monotonic = monotonic
        self._seen_response_nonces: Dict[str, int] = {}
        self._lock = threading.Lock()

    @staticmethod
    def _closed(reason: str) -> GuardianCloudResult:
        return GuardianCloudResult(
            verified=False,
            authorized=False,
            enforcement=False,
            reason=reason,
        )

    def _validate_envelope(self, payload: Mapping[str, Any], path: str) -> None:
        if path == GUARDIAN_READINESS_PATH:
            if dict(payload) != {"probe": "nonce-store"}:
                raise GuardianCloudBridgeError("invalid_readiness_payload")
            return
        if path != GUARDIAN_DECISION_PATH:
            raise GuardianCloudBridgeError("unexpected_target")
        if set(payload.keys()) != {"scenario_id", "scope", "signal"}:
            raise GuardianCloudBridgeError("pii_or_unexpected_keys_forbidden")
        sid = payload.get("scenario_id")
        if not isinstance(sid, str) or not sid.startswith("synthetic-") or len(sid) > 64:
            raise GuardianCloudBridgeError("invalid_scenario_id")
        if payload.get("scope") not in _ALLOWED_SCOPES_FOR_CLOUD:
            raise GuardianCloudBridgeError("invalid_scope")
        if payload.get("signal") not in {"normal", "anomaly"}:
            raise GuardianCloudBridgeError("invalid_signal")

    def send_zero_pii_signal(
        self,
        payload: Mapping[str, Any],
        *,
        path: str = GUARDIAN_DECISION_PATH,
    ) -> GuardianCloudResult:
        try:
            self._validate_envelope(payload, path)
        except GuardianCloudBridgeError:
            return self._closed("invalid_payload")

        if not _CRYPTO_AVAILABLE or self.core_private_key is None or self.guardian_public_key is None:
            return self._closed("guardian_crypto_or_keys_unavailable")
        if self.token_provider is None:
            return self._closed("identity_token_unavailable")

        start = self.monotonic()
        req_ts = int(self.clock())
        req_id = str(uuid.uuid4())
        req_nonce = uuid.uuid4().hex + uuid.uuid4().hex
        body = _canonical_json_bytes(payload)
        body_sha256 = _sha256_hex(body)
        try:
            canonical_req = _canonical_request_bytes(
                key_id=self.core_key_id,
                request_id=req_id,
                path=path,
                timestamp=req_ts,
                nonce=req_nonce,
                body_sha256=body_sha256,
            )
            sig_b64 = base64.b64encode(self.core_private_key.sign(canonical_req)).decode("ascii")
            token = self.token_provider(self.origin)
            if not isinstance(token, str) or len(token) > 16384 or not _ID_TOKEN_RE.fullmatch(token):
                return self._closed("identity_token_unavailable")
            remaining = self.timeout - (self.monotonic() - start)
            if remaining <= 0:
                return self._closed("guardian_unavailable")

            headers = {
                "x-i3-protocol-version": GUARDIAN_CLOUD_PROTOCOL_VERSION,
                "x-i3-key-id": self.core_key_id,
                "x-i3-request-id": req_id,
                "x-i3-timestamp": str(req_ts),
                "x-i3-nonce": req_nonce,
                "x-i3-body-sha256": body_sha256,
                "x-i3-signature": sig_b64,
                "content-type": "application/json",
                "Authorization": f"Bearer {token}",
            }
            req = urllib.request.Request(
                self.origin + path,
                data=body,
                headers=headers,
                method="POST",
            )
            with self.opener(req, timeout=remaining) as resp:
                status = int(resp.status)
                resp_body = resp.read(GUARDIAN_MAX_BODY_BYTES + 1)
                resp_headers = {k.lower(): v for k, v in resp.headers.items()}
            if self.monotonic() - start >= self.timeout:
                return self._closed("guardian_unavailable")
            if status != 200:
                return self._closed("guardian_rejected")
            if len(resp_body) > GUARDIAN_MAX_BODY_BYTES:
                return self._closed("malformed_response")

            resp_sig_raw = base64.b64decode(
                str(resp_headers.get("x-i3-signature") or "").encode("ascii"),
                validate=True,
            )
            if len(resp_sig_raw) != 64:
                return self._closed("invalid_response_signature")
            resp_sha = _sha256_hex(resp_body)
            if resp_headers.get("x-i3-body-sha256") != resp_sha:
                return self._closed("invalid_response_signature")

            doc = json.loads(resp_body.decode("utf-8"), object_pairs_hook=_reject_duplicate_keys)
            if not isinstance(doc, dict):
                return self._closed("malformed_response")

            canonical_resp = _canonical_response_bytes(
                protocol_version=str(doc["protocol_version"]),
                key_id=str(doc["key_id"]),
                request_id=str(doc["request_id"]),
                request_body_sha256=str(doc["request_body_sha256"]),
                method=str(doc["method"]),
                path=str(doc["path"]),
                request_timestamp=int(doc["request_timestamp"]),
                request_nonce=str(doc["request_nonce"]),
                timestamp=int(doc["timestamp"]),
                nonce=str(doc["nonce"]),
                body_sha256=resp_sha,
            )
            self.guardian_public_key.verify(resp_sig_raw, canonical_resp)
            if doc.get("key_id") != self.guardian_key_id:
                return self._closed("invalid_response_signature")
            if (
                doc.get("request_id") != req_id
                or doc.get("request_body_sha256") != body_sha256
                or doc.get("path") != path
                or doc.get("request_nonce") != req_nonce
                or int(doc["request_timestamp"]) != req_ts
            ):
                return self._closed("response_bound_to_other_request")

            now = int(self.clock())
            resp_ts = int(doc["timestamp"])
            if abs(now - resp_ts) > GUARDIAN_MAX_SKEW_SECONDS:
                return self._closed("response_timestamp_out_of_range")

            decision = doc.get("decision")
            if not isinstance(decision, dict):
                return self._closed("malformed_response")
            if (
                decision.get("authorized") is not False
                or decision.get("enforcement") is not False
                or decision.get("effect") != "simulate"
            ):
                return self._closed("enforcement_not_permitted")
            outcome = decision.get("outcome")
            allowed_outcomes = {"ready"} if path == GUARDIAN_READINESS_PATH else {"simulate_allow", "simulate_deny"}
            if not isinstance(outcome, str) or outcome not in allowed_outcomes:
                return self._closed("malformed_response")

            resp_nonce = str(doc["nonce"])
            with self._lock:
                self._seen_response_nonces = {
                    n: exp for n, exp in self._seen_response_nonces.items() if exp >= now
                }
                if resp_nonce in self._seen_response_nonces:
                    return self._closed("replayed_response")
                self._seen_response_nonces[resp_nonce] = resp_ts + GUARDIAN_MAX_SKEW_SECONDS

            return GuardianCloudResult(
                verified=True,
                authorized=False,
                enforcement=False,
                reason="simulated_decision",
                outcome=outcome,
                request_id=req_id,
                response=doc,
            )
        except InvalidSignature:
            return self._closed("invalid_response_signature")
        except (GuardianCloudBridgeError, KeyError, TypeError, ValueError, UnicodeError):
            return self._closed("malformed_response")
        except Exception:
            return self._closed("guardian_unavailable")

    def readiness(self) -> GuardianCloudResult:
        return self.send_zero_pii_signal({"probe": "nonce-store"}, path=GUARDIAN_READINESS_PATH)


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _read_anchored_key_bytes(path: Path, *, private: bool, max_bytes: int = 16384) -> bytes:
    """Read key material securely (regular file, no symlinks, strict mode)."""
    if path.is_symlink() or path.parent.is_symlink():
        raise GuardianCloudBridgeError("symlink_key_forbidden")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(str(path), flags)
    except OSError as exc:
        raise GuardianCloudBridgeError(f"key_inaccessible:{type(exc).__name__}") from None
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise GuardianCloudBridgeError("key_not_regular_file")
        if private and (st.st_mode & (stat.S_IRWXG | stat.S_IRWXO)):
            raise GuardianCloudBridgeError("private_key_mode_too_open")
        if not private and (st.st_mode & (stat.S_IWGRP | stat.S_IWOTH)):
            raise GuardianCloudBridgeError("public_key_writable")
        data = os.read(fd, max_bytes + 1)
        if len(data) > max_bytes:
            raise GuardianCloudBridgeError("key_file_too_large")
        return data
    finally:
        os.close(fd)


class WifOidcTokenProvider:
    """Keyless Google OIDC ID token minter using Workload Identity Federation (ES256 JWK)."""

    def __init__(
        self,
        *,
        wif_audience: str,
        caller_service_account: str,
        oidc_private_key: Any,
        issuer_uri: str = "https://musicchaini3.com/i3-workload-identity",
        subject: str = "musicchaini3-vps-core",
        key_id: str = "vps-oidc-v1",
        opener: Callable[..., Any] = _direct_no_proxy_open,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.wif_audience = wif_audience.strip()
        self.caller_service_account = caller_service_account.strip()
        self.oidc_private_key = oidc_private_key
        self.issuer_uri = issuer_uri.strip()
        self.subject = subject.strip()
        self.key_id = key_id.strip()
        self.opener = opener
        self.clock = clock

    def _mint_assertion_jwt(self) -> str:
        now = int(self.clock())
        sts_aud = (
            self.wif_audience
            if self.wif_audience.startswith("https://")
            else f"https:{self.wif_audience}"
        )
        hdr = _b64url(
            json.dumps(
                {"alg": "ES256", "typ": "JWT", "kid": self.key_id},
                separators=(",", ":"),
            ).encode("ascii")
        )
        pld = _b64url(
            json.dumps(
                {
                    "iss": self.issuer_uri,
                    "sub": self.subject,
                    "aud": sts_aud,
                    "iat": now,
                    "exp": now + 120,
                },
                separators=(",", ":"),
            ).encode("ascii")
        )
        signing_input = f"{hdr}.{pld}".encode("ascii")
        der_sig = self.oidc_private_key.sign(signing_input, ec.ECDSA(hashes.SHA256()))
        r, s = decode_dss_signature(der_sig)
        raw_sig = r.to_bytes(32, "big") + s.to_bytes(32, "big")
        return f"{hdr}.{pld}.{_b64url(raw_sig)}"

    def __call__(self, target_audience: str) -> str:
        assertion = self._mint_assertion_jwt()
        sts_target = (
            self.wif_audience[len("https:") :]
            if self.wif_audience.startswith("https://")
            else self.wif_audience
        )
        sts_req = urllib.request.Request(
            "https://sts.googleapis.com/v1/token",
            data=urllib.parse.urlencode(
                {
                    "grant_type": "urn:ietf:params:oauth:grant-type:token-exchange",
                    "audience": sts_target,
                    "scope": "https://www.googleapis.com/auth/cloud-platform",
                    "requested_token_type": "urn:ietf:params:oauth:token-type:access_token",
                    "subject_token_type": "urn:ietf:params:oauth:token-type:jwt",
                    "subject_token": assertion,
                }
            ).encode("ascii"),
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )
        with self.opener(sts_req, timeout=5.0) as resp:
            sts_doc = json.loads(resp.read(16384).decode("utf-8"))
        sts_access = str(sts_doc["access_token"])

        id_req = urllib.request.Request(
            f"https://iamcredentials.googleapis.com/v1/projects/-/serviceAccounts/"
            f"{urllib.parse.quote(self.caller_service_account, safe='@.-')}:generateIdToken",
            data=json.dumps({"audience": target_audience, "includeEmail": True}).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {sts_access}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with self.opener(id_req, timeout=5.0) as resp:
            id_doc = json.loads(resp.read(16384).decode("utf-8"))
        return str(id_doc["token"])


def build_cloud_guardian_client_from_env(
    environ: Optional[Mapping[str, str]] = None,
    *,
    opener: Callable[..., Any] = _direct_no_proxy_open,
) -> Optional[GuardianCloudBridgeClient]:
    """Construct a WIF-authenticated Cloud Guardian client when explicitly enabled via env."""
    env = os.environ if environ is None else environ
    status = get_guardian_cloud_status(env)
    if not (status.get("configured") and status.get("wif_configured") and _CRYPTO_AVAILABLE):
        return None

    key_dir = Path((env.get("I3_GUARDIAN_KEY_DIR") or "").strip())
    core_key_id = (env.get("I3_CORE_KEY_ID") or "core-local-v1").strip()
    guardian_key_id = (env.get("I3_GUARDIAN_KEY_ID") or "guardian-local-v1").strip()
    wif_key_id = (env.get("I3_GUARDIAN_WIF_KEY_ID") or "vps-oidc-v1").strip()

    core_hex = _read_anchored_key_bytes(key_dir / f"{core_key_id}.private.key", private=True).decode("ascii").strip()
    guard_hex = _read_anchored_key_bytes(key_dir / f"{guardian_key_id}.public.key", private=False).decode("ascii").strip()
    wif_pem = _read_anchored_key_bytes(key_dir / f"{wif_key_id}.private.pem", private=True)

    core_priv = Ed25519PrivateKey.from_private_bytes(bytes.fromhex(core_hex))
    guard_pub = Ed25519PublicKey.from_public_bytes(bytes.fromhex(guard_hex))
    wif_priv = serialization.load_pem_private_key(wif_pem, password=None)

    provider = WifOidcTokenProvider(
        wif_audience=(env.get("I3_GUARDIAN_WIF_AUDIENCE") or "").strip(),
        caller_service_account=(env.get("I3_GUARDIAN_CALLER_SA") or "").strip(),
        oidc_private_key=wif_priv,
        issuer_uri=(env.get("I3_GUARDIAN_WIF_ISSUER") or "https://musicchaini3.com/i3-workload-identity").strip(),
        subject=(env.get("I3_GUARDIAN_WIF_SUBJECT") or "musicchaini3-vps-core").strip(),
        key_id=wif_key_id,
        opener=opener,
    )
    return GuardianCloudBridgeClient(
        str(status["service_url"]),
        core_private_key=core_priv,
        core_key_id=core_key_id,
        guardian_public_key=guard_pub,
        guardian_key_id=guardian_key_id,
        token_provider=provider,
        opener=opener,
    )


def probe_cloud_guardian_from_env(
    *,
    readiness: bool = False,
    scope: str = "governance",
    signal: str = "normal",
    scenario_tag: str = "council-admin-probe",
    environ: Optional[Mapping[str, str]] = None,
    opener: Callable[..., Any] = _direct_no_proxy_open,
) -> GuardianCloudResult:
    """Execute one explicit, opt-in zero-PII Cloud Guardian check; fail closed if unconfigured."""
    try:
        client = build_cloud_guardian_client_from_env(environ, opener=opener)
    except Exception:
        return GuardianCloudBridgeClient._closed("guardian_config_unavailable")
    if client is None:
        return GuardianCloudBridgeClient._closed("guardian_not_configured")
    if readiness:
        return client.readiness()
    payload = build_zero_pii_guardian_payload(scope=scope, signal=signal, scenario_tag=scenario_tag)
    return client.send_zero_pii_signal(payload)
