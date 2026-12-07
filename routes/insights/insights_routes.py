"""
Insights and analytics routes module
Handles user insights, analytics, and diary functionality
"""

from flask import Blueprint, render_template, request
from flask_login import login_required, current_user

from routes.insights.diary_builder import build_insights_diary

# Create blueprint
insights_bp = Blueprint('insights', __name__)


@insights_bp.route('/')
def insights():
    """Main insights page"""
    return render_template(
        "insights.html",
        title="Insights",
    )


@insights_bp.route('/diary', strict_slashes=False)
@login_required
def insights_diary():
    """User's personal insights diary with daily metrics"""
    days = request.args.get("days", type=int) or 31
    diary_data = build_insights_diary(current_user, days=days)
    diary_rows = diary_data["rows"]

    resource_keys = ("mccc", "fuel", "gas", "itc")
    interaction_keys = (
        "pia_sent",
        "pia_received",
        "tia_sent",
        "tia_received",
        "sia_points",
        "aia_points",
    )
    activist_today = {key: 0.0 for key in resource_keys}
    activist_today_gains = {key: 0.0 for key in resource_keys}
    activist_today_losses = {key: 0.0 for key in resource_keys}
    passivist_today = {key: 0.0 for key in resource_keys}
    passivist_today_gains = {key: 0.0 for key in resource_keys}
    passivist_today_losses = {key: 0.0 for key in resource_keys}

    if diary_rows:
        latest = diary_rows[-1]
        resource_totals = {
            key: float(latest["resources"].get(key, 0.0)) for key in resource_keys
        }
        interaction_totals = {
            key: float(latest["interactions"].get(key, 0.0)) for key in interaction_keys
        }
        activist_today = {
            key: float(latest.get("activist", {}).get(key, 0.0)) for key in resource_keys
        }
        activist_today_gains = {
            key: float(latest.get("activist_gains", {}).get(key, 0.0))
            for key in resource_keys
        }
        activist_today_losses = {
            key: float(latest.get("activist_losses", {}).get(key, 0.0))
            for key in resource_keys
        }
        passivist_today = {
            key: float(latest.get("passivist", {}).get(key, 0.0)) for key in resource_keys
        }
        passivist_today_gains = {
            key: float(latest.get("passivist_gains", {}).get(key, 0.0))
            for key in resource_keys
        }
        passivist_today_losses = {
            key: float(latest.get("passivist_losses", {}).get(key, 0.0))
            for key in resource_keys
        }
    else:
        resource_totals = {key: 0.0 for key in resource_keys}
        interaction_totals = {key: 0.0 for key in interaction_keys}

    chart_data = {
        "labels": [row["date"] for row in diary_rows],
        "resources": {
            key: [row["resources"].get(key, 0.0) for row in diary_rows]
            for key in resource_keys
        },
        "interactions": {
            key: [row["interactions"].get(key, 0.0) for row in diary_rows]
            for key in interaction_keys
        },
        "playtime": {
            key: [row["playtime"].get(key, 0.0) for row in diary_rows]
            for key in ("tracks", "ads", "live", "sessions")
        },
    }

    interaction_window_totals = {key: 0.0 for key in interaction_keys}
    for row in diary_rows:
        interactions = row.get("interactions") or {}
        for key in interaction_keys:
            interaction_window_totals[key] += float(interactions.get(key, 0.0) or 0.0)

    resource_window_totals = {key: 0.0 for key in resource_keys}
    for row in diary_rows:
        resources = row.get("resources") or {}
        for key in resource_keys:
            resource_window_totals[key] += float(resources.get(key, 0.0) or 0.0)
    resource_window_totals["net"] = sum(resource_window_totals[key] for key in resource_keys)

    playtime_keys = ("tracks", "ads", "live", "sessions")
    playtime_window_totals = {key: 0.0 for key in playtime_keys}
    for row in diary_rows:
        playtime = row.get("playtime") or {}
        for key in playtime_keys:
            playtime_window_totals[key] += float(playtime.get(key, 0.0) or 0.0)

    leaderboards = diary_data.get("leaderboards", {})
    playtime_totals = diary_data.get(
        "playtime_totals", {"tracks": 0.0, "ads": 0.0, "live": 0.0, "sessions": 0.0}
    )
    activity_sums = {
        "activist": sum(activist_today.values()),
        "activist_gain": sum(activist_today_gains.values()),
        "activist_loss": sum(activist_today_losses.values()),
        "passivist": sum(passivist_today.values()),
        "passivist_gain": sum(passivist_today_gains.values()),
        "passivist_loss": sum(passivist_today_losses.values()),
        "net": sum(resource_totals.values()),
    }

    return render_template(
        "insights_diary.html",
        title="Insights Diary",
        days=len(diary_rows) or days,
        diary_rows=diary_rows,
        resource_totals=resource_totals,
        interaction_totals=interaction_totals,
        interaction_window_totals=interaction_window_totals,
        resource_window_totals=resource_window_totals,
        playtime_window_totals=playtime_window_totals,
        playtime_totals=playtime_totals,
        chart_data=chart_data,
        leaderboards=leaderboards,
        activist_today=activist_today,
        activist_today_gains=activist_today_gains,
        activist_today_losses=activist_today_losses,
        passivist_today=passivist_today,
        passivist_today_gains=passivist_today_gains,
        passivist_today_losses=passivist_today_losses,
        activity_sums=activity_sums,
    )
