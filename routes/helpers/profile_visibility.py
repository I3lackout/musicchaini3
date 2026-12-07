"""Profile membership & non-private economics visibility preferences per audience role."""

from __future__ import annotations

import logging
from typing import Any, Dict, Mapping, Optional, Tuple

from sqlalchemy import inspect, text

logger = logging.getLogger(__name__)

AUDIENCE_ROLES: Tuple[str, ...] = ("activist", "contributor", "creator")

AUDIENCE_META: Dict[str, Dict[str, str]] = {
    "activist": {
        "icon": "🎧",
        "label": "Activists",
        "description": "Community listeners & supporters who fuel tracks and interactions.",
    },
    "contributor": {
        "icon": "🤝",
        "label": "Contributors",
        "description": "Creators who also actively listen, promote and reward other artists.",
    },
    "creator": {
        "icon": "🎨",
        "label": "Creators",
        "description": "Track uploaders & artists building their catalog on MusicChain.",
    },
}

VISIBILITY_KEYS: Tuple[str, ...] = ("next_tier", "stage_xp", "public_economics")

VISIBILITY_LEVEL_META: Dict[str, Dict[str, Any]] = {
    "next_tier": {
        "level": 1,
        "label": "Next Tier & Upgrade Progress",
        "description": "Shows target next tier, progress bar percentage, and upgrade readiness checks.",
    },
    "stage_xp": {
        "level": 2,
        "label": "Stage XP & Library Thermal XP",
        "description": "Shows stage XP totals, Test Pilot XP bonus, and Library Blocks XP by field state.",
    },
    "public_economics": {
        "level": 3,
        "label": "Non-Private Economics Snapshot",
        "description": "Shows 13-day triad split, stage listening hours, XP mix, tier multipliers, and evolution count (never wallet or cash balances).",
    },
}

GENERAL_PRESETS: Dict[str, Dict[str, bool]] = {
    "public_all": {
        "next_tier": True,
        "stage_xp": True,
        "public_economics": True,
    },
    "progress_xp": {
        "next_tier": True,
        "stage_xp": True,
        "public_economics": False,
    },
    "next_tier_only": {
        "next_tier": True,
        "stage_xp": False,
        "public_economics": False,
    },
    "tier_only": {
        "next_tier": False,
        "stage_xp": False,
        "public_economics": False,
    },
}

PRESET_META: Dict[str, Dict[str, str]] = {
    "public_all": {
        "icon": "🌐",
        "label": "Public (All 3 Levels)",
        "description": "Show Next Tier, Stage XP & Non-Private Economics to Activists, Contributors & Creators.",
    },
    "progress_xp": {
        "icon": "📊",
        "label": "Balanced (2 Levels)",
        "description": "Show Next Tier & Stage XP without the economics snapshot.",
    },
    "next_tier_only": {
        "icon": "🎯",
        "label": "Next Tier Only (1 Level)",
        "description": "Show only the next membership tier goal and progress bar.",
    },
    "tier_only": {
        "icon": "🔒",
        "label": "Tier Badge Only (Private)",
        "description": "Show only your current membership tier emblem and name.",
    },
    "custom": {
        "icon": "🎛️",
        "label": "Custom per Audience",
        "description": "Mark or demark individually what Activists, Contributors, and Creators see.",
    },
}

DEFAULT_GENERAL_MODE = "public_all"


def default_audience_prefs(preset: str = DEFAULT_GENERAL_MODE) -> Dict[str, Dict[str, bool]]:
    base = GENERAL_PRESETS.get(preset, GENERAL_PRESETS[DEFAULT_GENERAL_MODE])
    return {role: dict(base) for role in AUDIENCE_ROLES}


def merged_audience_prefs(
    stored: Optional[Mapping[str, Any]],
    fallback_preset: str = DEFAULT_GENERAL_MODE,
) -> Dict[str, Dict[str, bool]]:
    out = default_audience_prefs(fallback_preset)
    if not isinstance(stored, Mapping):
        return out
    for role in AUDIENCE_ROLES:
        role_cfg = stored.get(role)
        if isinstance(role_cfg, Mapping):
            for key in VISIBILITY_KEYS:
                if key in role_cfg:
                    out[role][key] = bool(role_cfg[key])
    return out


def infer_general_mode(
    audiences: Mapping[str, Mapping[str, bool]],
    requested_mode: Optional[str] = None,
) -> str:
    """Return matching preset key when all roles agree, otherwise 'custom'."""
    if requested_mode == "custom":
        # Keep explicit custom only if roles actually differ or don't match a preset cleanly;
        # still collapse to matching preset if all roles are identical? No, returning matching
        # preset when uniform keeps UI consistent and intuitive.
        pass
    first = {key: bool(audiences[AUDIENCE_ROLES[0]][key]) for key in VISIBILITY_KEYS}
    all_equal = all(
        {key: bool(audiences[role][key]) for key in VISIBILITY_KEYS} == first
        for role in AUDIENCE_ROLES[1:]
    )
    if all_equal:
        for mode_key, preset_map in GENERAL_PRESETS.items():
            if first == preset_map:
                return mode_key
    return "custom"


def normalize_visibility_payload(
    raw_data: Optional[Mapping[str, Any]],
    existing_audiences: Optional[Mapping[str, Any]] = None,
) -> Tuple[str, Dict[str, Dict[str, bool]]]:
    """Normalize JSON or structured update payload into (general_mode, audience_prefs)."""
    data = raw_data if isinstance(raw_data, Mapping) else {}
    requested_mode = str(data.get("general_mode") or "").strip().lower()
    apply_preset = bool(data.get("apply_preset"))

    if requested_mode in GENERAL_PRESETS and (apply_preset or "audiences" not in data):
        audiences = default_audience_prefs(requested_mode)
        return requested_mode, audiences

    audiences = merged_audience_prefs(existing_audiences)
    raw_audiences = data.get("audiences")
    if isinstance(raw_audiences, Mapping):
        for role in AUDIENCE_ROLES:
            role_cfg = raw_audiences.get(role)
            if isinstance(role_cfg, Mapping):
                for key in VISIBILITY_KEYS:
                    if key in role_cfg:
                        audiences[role][key] = bool(role_cfg[key])

    if requested_mode in GENERAL_PRESETS and apply_preset:
        audiences = default_audience_prefs(requested_mode)
        return requested_mode, audiences

    mode = infer_general_mode(audiences, requested_mode=requested_mode or None)
    return mode, audiences


def parse_visibility_form(form_data: Mapping[str, Any]) -> Dict[str, Any]:
    """Parse HTML form fields (`general_mode`, `apply_preset`, `audiences.<role>.<key>`)."""
    requested_mode = str(form_data.get("general_mode") or "").strip().lower()
    apply_preset = str(form_data.get("apply_preset") or "").strip().lower() in ("1", "true", "on", "yes")
    if requested_mode in GENERAL_PRESETS and apply_preset:
        return {"general_mode": requested_mode, "apply_preset": True}

    audiences: Dict[str, Dict[str, bool]] = {}
    for role in AUDIENCE_ROLES:
        audiences[role] = {}
        for key in VISIBILITY_KEYS:
            field_name = f"audiences.{role}.{key}"
            audiences[role][key] = field_name in form_data and str(form_data.get(field_name)).lower() not in (
                "0", "false", "off", "no",
            )
    return {
        "general_mode": requested_mode or "custom",
        "apply_preset": False,
        "audiences": audiences,
    }


def ensure_visibility_table() -> bool:
    """Create user_profile_visibility_preferences table if missing (SQLite/MySQL safe)."""
    try:
        from extensions import db
        from blockchain_models import UserProfileVisibilityPreference

        inspector = inspect(db.engine)
        if UserProfileVisibilityPreference.__tablename__ in set(inspector.get_table_names()):
            return True

        try:
            UserProfileVisibilityPreference.__table__.create(db.engine, checkfirst=True)
            db.session.commit()
            return True
        except Exception:
            db.session.rollback()

        if db.engine.dialect.name == "sqlite":
            db.session.execute(
                text(
                    """
                    CREATE TABLE IF NOT EXISTS user_profile_visibility_preferences (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id BIGINT NOT NULL UNIQUE,
                        general_mode VARCHAR(32) NOT NULL DEFAULT 'public_all',
                        audience_prefs JSON NOT NULL,
                        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
                    )
                    """
                )
            )
        else:
            db.session.execute(
                text(
                    """
                    CREATE TABLE IF NOT EXISTS user_profile_visibility_preferences (
                        id BIGINT AUTO_INCREMENT PRIMARY KEY,
                        user_id BIGINT NOT NULL UNIQUE,
                        general_mode VARCHAR(32) NOT NULL DEFAULT 'public_all',
                        audience_prefs JSON NOT NULL,
                        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                        INDEX ix_user_profile_visibility_preferences_user_id (user_id)
                    )
                    """
                )
            )
        db.session.commit()
        return True
    except Exception as exc:
        logger.warning("ensure_visibility_table failed: %s", exc)
        return False


def serialize_visibility_prefs(
    general_mode: str,
    audiences: Dict[str, Dict[str, bool]],
    updated_at: Any = None,
) -> Dict[str, Any]:
    return {
        "general_mode": general_mode,
        "audiences": audiences,
        "audience_roles": list(AUDIENCE_ROLES),
        "visibility_keys": list(VISIBILITY_KEYS),
        "audience_meta": AUDIENCE_META,
        "level_meta": VISIBILITY_LEVEL_META,
        "presets": GENERAL_PRESETS,
        "preset_meta": PRESET_META,
        "updated_at": updated_at.isoformat() if updated_at else None,
    }


def get_user_visibility_prefs(user_id: Optional[int]) -> Dict[str, Any]:
    """Load saved visibility preferences for a user, falling back to public_all defaults."""
    if not user_id:
        return serialize_visibility_prefs(DEFAULT_GENERAL_MODE, default_audience_prefs())

    if not ensure_visibility_table():
        return serialize_visibility_prefs(DEFAULT_GENERAL_MODE, default_audience_prefs())

    try:
        from blockchain_models import UserProfileVisibilityPreference

        row = UserProfileVisibilityPreference.query.filter_by(user_id=int(user_id)).first()
        if not row:
            return serialize_visibility_prefs(DEFAULT_GENERAL_MODE, default_audience_prefs())

        audiences = merged_audience_prefs(getattr(row, "audience_prefs", None))
        mode = infer_general_mode(audiences, getattr(row, "general_mode", None))
        return serialize_visibility_prefs(mode, audiences, getattr(row, "updated_at", None))
    except Exception as exc:
        logger.warning("Failed to load profile visibility prefs for user %s: %s", user_id, exc)
        return serialize_visibility_prefs(DEFAULT_GENERAL_MODE, default_audience_prefs())


def save_user_visibility_prefs(user_id: int, raw_data: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    """Persist visibility preferences for user_id and return normalized payload."""
    from extensions import db
    from blockchain_models import UserProfileVisibilityPreference
    from routes.helpers.helpers_complete import safe_commit

    ensure_visibility_table()
    current = get_user_visibility_prefs(user_id)
    mode, audiences = normalize_visibility_payload(raw_data, existing_audiences=current["audiences"])

    row = UserProfileVisibilityPreference.query.filter_by(user_id=int(user_id)).first()
    if row is None:
        row = UserProfileVisibilityPreference(
            user_id=int(user_id),
            general_mode=mode,
            audience_prefs=audiences,
        )
        db.session.add(row)
    else:
        row.general_mode = mode
        row.audience_prefs = audiences
    safe_commit(db.session)
    return serialize_visibility_prefs(mode, audiences, getattr(row, "updated_at", None))


def resolve_viewer_audience_role(viewer: Any) -> str:
    """Resolve viewer's canonical MusicChain triad role: activist | contributor | creator."""
    if not viewer:
        return "activist"
    try:
        from routes.helpers.user_badges import get_user_badge_and_role

        info = get_user_badge_and_role(viewer)
        if info and len(info) >= 3 and info[2] in AUDIENCE_ROLES:
            return info[2]
    except Exception:
        pass
    return "activist"


def effective_visibility_for_viewer(
    profile_user: Any,
    viewer: Any,
    *,
    preview_role: Optional[str] = None,
) -> Dict[str, Any]:
    """Compute effective visibility flags when `viewer` views `profile_user`."""
    profile_id = getattr(profile_user, "id", None)
    viewer_id = getattr(viewer, "id", None) if getattr(viewer, "is_authenticated", True) else None
    is_owner = bool(profile_id and viewer_id and int(profile_id) == int(viewer_id))

    prefs = get_user_visibility_prefs(profile_id)
    clean_preview = (preview_role or "").strip().lower()
    if is_owner and clean_preview in AUDIENCE_ROLES:
        role_flags = prefs["audiences"].get(clean_preview, GENERAL_PRESETS[DEFAULT_GENERAL_MODE])
        return {
            "is_owner": True,
            "preview_role": clean_preview,
            "viewer_role": clean_preview,
            "general_mode": prefs["general_mode"],
            **{key: bool(role_flags.get(key, True)) for key in VISIBILITY_KEYS},
        }

    if is_owner:
        return {
            "is_owner": True,
            "preview_role": None,
            "viewer_role": "owner",
            "general_mode": prefs["general_mode"],
            "next_tier": True,
            "stage_xp": True,
            "public_economics": True,
        }

    viewer_role = resolve_viewer_audience_role(viewer)
    role_flags = prefs["audiences"].get(viewer_role, GENERAL_PRESETS[DEFAULT_GENERAL_MODE])
    return {
        "is_owner": False,
        "preview_role": None,
        "viewer_role": viewer_role,
        "general_mode": prefs["general_mode"],
        **{key: bool(role_flags.get(key, True)) for key in VISIBILITY_KEYS},
    }
