"""Opt-in Low-Budget Gemini Provider with Strict Offline-First Fallback for KAI.

Budget & Safety Invariants:
- Disabled by default (``KAI_ENABLE_EXTERNAL_LLM != "1"``) -> $0 cost, 100% offline.
- Uses stdlib ``urllib.request`` (no extra dependency required).
- Hard daily request budget cap (``KAI_GEMINI_DAILY_CAP``, default 100/day).
- Short 4s timeout, bounded prompt (<=1200 chars), bounded output (256 tokens).
- Never logs API keys or secrets.
- Any error, timeout, cap hit, or missing key silently falls back to the
  authoritative deterministic KAI response (``deterministic_local``).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
import threading
from typing import Any, Dict, Optional
from urllib import error as urllib_error
from urllib import request as urllib_request

DEFAULT_GEMINI_MODEL = "gemini-2.5-flash-lite"
DEFAULT_DAILY_CAP = 100
DEFAULT_TIMEOUT_SECONDS = 4.0
DEFAULT_MAX_OUTPUT_TOKENS = 256
_MAX_PROMPT_CHARS = 1200
_MAX_RESPONSE_BYTES = 64 * 1024

_CAP_LOCK = threading.Lock()
_DAILY_USAGE: Dict[str, int] = {"day": "", "count": 0}


@dataclass
class ProviderResult:
    text: str
    provider: str  # "deterministic_local" | "gemini_api"
    fallback_reason: Optional[str] = None
    daily_used: int = 0
    daily_cap: int = DEFAULT_DAILY_CAP


def _utc_day_key() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _reset_daily_usage_for_tests() -> None:
    """Test helper to reset in-process daily budget counter."""
    with _CAP_LOCK:
        _DAILY_USAGE["day"] = ""
        _DAILY_USAGE["count"] = 0


def _try_consume_daily_budget(cap: int) -> tuple[bool, int]:
    """Atomically check and increment daily request count; returns (allowed, used)."""
    today = _utc_day_key()
    with _CAP_LOCK:
        if _DAILY_USAGE["day"] != today:
            _DAILY_USAGE["day"] = today
            _DAILY_USAGE["count"] = 0
        if cap <= 0 or _DAILY_USAGE["count"] >= cap:
            return False, _DAILY_USAGE["count"]
        _DAILY_USAGE["count"] += 1
        return True, _DAILY_USAGE["count"]


def get_gemini_provider_status() -> Dict[str, Any]:
    """Return safe, secret-free provider configuration & budget status."""
    enabled = os.environ.get("KAI_ENABLE_EXTERNAL_LLM", "").strip() == "1"
    has_key = bool(os.environ.get("GEMINI_API_KEY", "").strip())
    model = (os.environ.get("KAI_GEMINI_MODEL", "") or DEFAULT_GEMINI_MODEL).strip()
    try:
        cap = max(0, int(os.environ.get("KAI_GEMINI_DAILY_CAP", str(DEFAULT_DAILY_CAP))))
    except (TypeError, ValueError):
        cap = DEFAULT_DAILY_CAP
    today = _utc_day_key()
    with _CAP_LOCK:
        used = _DAILY_USAGE["count"] if _DAILY_USAGE["day"] == today else 0
    return {
        "external_enabled": enabled,
        "api_key_configured": has_key,
        "active_mode": "gemini_api" if (enabled and has_key and used < cap) else "deterministic_local",
        "model": model,
        "daily_used": used,
        "daily_cap": cap,
    }


def _extract_gemini_text(payload: Any) -> Optional[str]:
    if not isinstance(payload, dict):
        return None
    candidates = payload.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        return None
    content = (candidates[0] or {}).get("content")
    if not isinstance(content, dict):
        return None
    parts = content.get("parts")
    if not isinstance(parts, list):
        return None
    chunks = [str(p.get("text", "")).strip() for p in parts if isinstance(p, dict) and p.get("text")]
    joined = "\n".join(c for c in chunks if c).strip()
    return joined or None


def polish_with_optional_gemini(
    deterministic_reply: str,
    *,
    user_message: str,
    intent: str,
    context_summary: Dict[str, Any],
    opener=None,
) -> ProviderResult:
    """Optionally refine a grounded KAI reply with Gemini, always falling back offline."""
    try:
        cap = max(0, int(os.environ.get("KAI_GEMINI_DAILY_CAP", str(DEFAULT_DAILY_CAP))))
    except (TypeError, ValueError):
        cap = DEFAULT_DAILY_CAP

    if os.environ.get("KAI_ENABLE_EXTERNAL_LLM", "").strip() != "1":
        return ProviderResult(
            text=deterministic_reply,
            provider="deterministic_local",
            fallback_reason="external_llm_disabled",
            daily_used=get_gemini_provider_status()["daily_used"],
            daily_cap=cap,
        )

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return ProviderResult(
            text=deterministic_reply,
            provider="deterministic_local",
            fallback_reason="api_key_missing",
            daily_used=get_gemini_provider_status()["daily_used"],
            daily_cap=cap,
        )

    allowed, used = _try_consume_daily_budget(cap)
    if not allowed:
        return ProviderResult(
            text=deterministic_reply,
            provider="deterministic_local",
            fallback_reason="daily_cap_reached",
            daily_used=used,
            daily_cap=cap,
        )

    model = (os.environ.get("KAI_GEMINI_MODEL", "") or DEFAULT_GEMINI_MODEL).strip()
    if not all(c.isalnum() or c in "-._" for c in model):
        model = DEFAULT_GEMINI_MODEL

    try:
        timeout = max(1.0, min(10.0, float(os.environ.get("KAI_GEMINI_TIMEOUT_SEC", str(DEFAULT_TIMEOUT_SECONDS)))))
    except (TypeError, ValueError):
        timeout = DEFAULT_TIMEOUT_SECONDS

    safe_tier = str(context_summary.get("tier") or "Guest")
    prompt = (
        "You are KAI, the concise read-only assistant for MusicChain iThree. "
        "Keep every factual number, tier, track title, and route link from the GROUNDED_FACTS intact. "
        "Never invent balances, never promise financial changes, and reply in <= 4 concise lines.\n"
        f"INTENT: {intent}\n"
        f"USER_TIER: {safe_tier}\n"
        f"USER_MESSAGE: {(user_message or '')[:240]}\n"
        f"GROUNDED_FACTS:\n{(deterministic_reply or '')[:700]}"
    )[:_MAX_PROMPT_CHARS]

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = json.dumps(
        {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.3,
                "maxOutputTokens": DEFAULT_MAX_OUTPUT_TOKENS,
            },
        }
    ).encode("utf-8")

    req = urllib_request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        },
    )

    try:
        open_fn = opener or urllib_request.urlopen
        with open_fn(req, timeout=timeout) as resp:
            status = getattr(resp, "status", 200)
            if status != 200:
                return ProviderResult(
                    text=deterministic_reply,
                    provider="deterministic_local",
                    fallback_reason=f"http_{status}",
                    daily_used=used,
                    daily_cap=cap,
                )
            raw = resp.read(_MAX_RESPONSE_BYTES + 1)
            if len(raw) > _MAX_RESPONSE_BYTES:
                return ProviderResult(
                    text=deterministic_reply,
                    provider="deterministic_local",
                    fallback_reason="response_too_large",
                    daily_used=used,
                    daily_cap=cap,
                )
            parsed = json.loads(raw.decode("utf-8"))
            polished = _extract_gemini_text(parsed)
            if not polished:
                return ProviderResult(
                    text=deterministic_reply,
                    provider="deterministic_local",
                    fallback_reason="empty_model_output",
                    daily_used=used,
                    daily_cap=cap,
                )
            return ProviderResult(
                text=polished,
                provider="gemini_api",
                fallback_reason=None,
                daily_used=used,
                daily_cap=cap,
            )
    except (urllib_error.URLError, TimeoutError, OSError, ValueError):
        return ProviderResult(
            text=deterministic_reply,
            provider="deterministic_local",
            fallback_reason="provider_unavailable",
            daily_used=used,
            daily_cap=cap,
        )
