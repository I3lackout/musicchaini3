"""
Dashboard satellite routes (/dashboard/live, network terminal APIs).

Registered by ``ensure_dashboard_surface_routes`` when canonical ``main.*``
endpoints are missing on partial production deploys.

``apply_dashboard_surface_patches`` overwrites monolith ``app.py`` handlers at
startup (production still uses ``start_app.py`` → legacy ``app.py``).
"""

from __future__ import annotations

import logging

from flask import Response, current_app, jsonify, render_template

from extensions import db

logger = logging.getLogger(__name__)


def _metric_snapshot_model():
    try:
        from routes.models.models import MetricSnapshotSecond

        return MetricSnapshotSecond
    except ImportError:
        return None


def view_dashboard_live():
    from blockchain_models import PInteraction, TInteraction, UserListening
    from routes.helpers.live_dashboard_helpers import (
        build_live_metrics_payload,
        empty_dashboard_cached_data,
        get_blockchain_metrics_direct,
        get_global_blockchain_stats,
        get_global_model_stats,
    )

    MetricSnapshotSecond = _metric_snapshot_model()
    title = "Live Metricz"
    try:
        cached_data = build_live_metrics_payload(
            MetricSnapshotSecond=MetricSnapshotSecond,
            TInteraction=TInteraction,
            UserListening=UserListening,
            PInteraction=PInteraction,
            get_global_blockchain_stats=get_global_blockchain_stats,
            get_blockchain_metrics_direct=get_blockchain_metrics_direct,
            get_global_model_stats=get_global_model_stats,
        )
        return render_template("dashboardlive.html", title=title, cached_data=cached_data)
    except Exception as exc:
        current_app.logger.error("dashboard_surface dashboard_live: %s", exc)
        return render_template(
            "dashboardlive.html",
            title=title,
            cached_data=empty_dashboard_cached_data(),
        )


def view_network_terminal_html():
    from routes.main.main_routes import (
        _render_network_terminal_panel,
        resolve_network_terminal_payload,
    )

    network_terminal = resolve_network_terminal_payload(db.session)
    html = _render_network_terminal_panel(network_terminal)
    return Response(html, mimetype="text/html; charset=utf-8")


def view_network_terminal_json():
    from routes.main.main_routes import resolve_network_terminal_payload

    return jsonify(resolve_network_terminal_payload(db.session))


def view_dashboard_presence():
    from routes.main.main_routes import presence_snapshot

    return jsonify(presence_snapshot(minutes=15))


def view_index():
    from routes.main.main_routes import index as modular_index

    return modular_index()


def view_dashboard_main():
    from flask import request

    view_mode = (request.args.get("view") or request.args.get("tab") or "").strip().lower()
    if view_mode in ("live", "live-metricz", "live_metricz"):
        return view_dashboard_live()

    from routes.main.main_routes import _attach_trust_tutorial, _gather_dashboard_stats

    title = "Dashboard"
    try:
        ctx = _gather_dashboard_stats(title)
        return render_template("dashboard_new.html", **_attach_trust_tutorial(ctx))
    except Exception as exc:
        from routes.main.main_routes import _dashboard_default_context

        current_app.logger.exception("Dashboard render failed: %s", exc)
        fallback = _dashboard_default_context(title, light=False)
        fallback["dashboard_error"] = (
            "Some dashboard stats are temporarily unavailable — showing safe defaults."
        )
        return render_template("dashboard_new.html", **_attach_trust_tutorial(fallback))


DASHBOARD_SURFACE_SPECS = (
    ("/index", "main.index", ("GET", "HEAD"), view_index),
    ("/dashboard", "main.dashboard", ("GET", "HEAD"), view_dashboard_main),
    ("/dashboard/live", "main.dashboard_live", ("GET", "HEAD"), view_dashboard_live),
    (
        "/api/dashboard/network-terminal/html",
        "main.dashboard_network_terminal_html_api",
        ("GET", "HEAD"),
        view_network_terminal_html,
    ),
    (
        "/api/dashboard/network-terminal",
        "main.dashboard_network_terminal_api",
        ("GET", "HEAD"),
        view_network_terminal_json,
    ),
    (
        "/api/dashboard/presence",
        "main.dashboard_presence_api",
        ("GET", "HEAD"),
        view_dashboard_presence,
    ),
)


def apply_dashboard_surface_patches(app) -> int:
    """Replace monolith dashboard handlers and register missing satellite API paths."""
    patched = 0
    view_functions = app.view_functions
    rule_endpoints: dict[str, set[str]] = {}
    for rule in app.url_map.iter_rules():
        rule_endpoints.setdefault(rule.rule, set()).add(rule.endpoint)

    for rule, endpoint, methods, view in DASHBOARD_SURFACE_SPECS:
        existing = rule_endpoints.get(rule)
        if existing:
            for ep in existing:
                view_functions[ep] = view
                patched += 1
            if endpoint not in view_functions:
                view_functions[endpoint] = view
                patched += 1
            continue
        if endpoint in view_functions:
            continue
        try:
            app.add_url_rule(
                rule,
                endpoint=endpoint,
                view_func=view,
                methods=list(methods),
            )
            patched += 1
            logger.info("Dashboard surface: registered %s (%s)", endpoint, rule)
        except Exception as exc:
            logger.warning("Dashboard surface: could not bind %s: %s", rule, exc)

    try:
        from application.legacy_routing import _bind_legacy_alias

        if "main.dashboard_live" in view_functions and "dashboard_live" not in view_functions:
            _bind_legacy_alias(app, "dashboard_live", "main.dashboard_live")
        if "main.dashboard" in view_functions and "dashboard" not in view_functions:
            _bind_legacy_alias(app, "dashboard", "main.dashboard")
        if "main.index" in view_functions and "index" not in view_functions:
            _bind_legacy_alias(app, "index", "main.index")
    except Exception as exc:
        logger.debug("Dashboard surface legacy aliases skipped: %s", exc)

    return patched
