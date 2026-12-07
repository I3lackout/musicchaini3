"""I³ Guide Panel — Essence View (system constitution / mental model)."""

from __future__ import annotations

import logging

from flask import Blueprint, render_template
from flask_login import current_user, login_required

from extensions import db
from musicchain.guide.essence_content import (
    GUIDE_LAYERS,
    dynamic_insert,
    live_status_items,
    user_role_layers,
)

logger = logging.getLogger(__name__)

guide_bp = Blueprint("guide", __name__)


def _load_i3ank():
    try:
        from musicchain.core.i3ank_engine import load_i3ank_payload

        return load_i3ank_payload(db.session)
    except Exception as exc:
        logger.warning("Guide I³ank payload failed: %s", exc)
        from musicchain.core.i3ank_engine import empty_i3ank_payload

        return empty_i3ank_payload()


@guide_bp.route("/guide/", strict_slashes=False)
@guide_bp.route("/I3/Guide/", strict_slashes=False)
@login_required
def guide_essence():
    i3ank = _load_i3ank()
    layers = []
    for layer in GUIDE_LAYERS:
        sections = []
        for sec in layer.get("sections") or []:
            entry = dict(sec)
            lk = sec.get("live_key")
            if lk:
                entry["live_html"] = dynamic_insert(lk, i3ank)
            sections.append(entry)
        layers.append({**layer, "sections": sections})

    return render_template(
        "guide/essence.html",
        title="MusicChain I³ Guide — Essence View",
        layers=layers,
        live_status=live_status_items(i3ank),
        user_roles=user_role_layers(current_user),
        i3ank=i3ank,
    )
