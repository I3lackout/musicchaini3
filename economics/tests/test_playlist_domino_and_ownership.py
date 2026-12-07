"""Isolated regression tests for playlist Domino playback and ownership UI/guards."""

from __future__ import annotations

import ast
from pathlib import Path
from types import SimpleNamespace

from jinja2 import Environment, FileSystemLoader

ROOT = Path(__file__).resolve().parents[2]


class _FakeEnv:
    """Minimal template renderer using Base-stripped macro / card fragment or full Env."""

    @staticmethod
    def build():
        env = Environment(loader=FileSystemLoader(str(ROOT / "templates")), autoescape=True)
        env.globals["url_for"] = lambda endpoint, **kw: f"/mock/{endpoint}"
        env.globals["_"] = lambda text, **kw: text
        env.globals["current_user"] = SimpleNamespace(
            id=1,
            username="viewer",
            fuel_balance=0.0,
            gas_balance=0.0,
            mccc_balance=0.0,
            is_authenticated=True,
        )
        return env


def _base_context():
    return {
        "title": "Playlists",
        "user": SimpleNamespace(id=1, username="viewer"),
        "user_data": {"fuel_balance": 0.0, "gas_balance": 0.0, "mccc_balance": 0.0},
        "user_status": "outer",
        "track": None,
        "tracks_data": [],
        "library_tracks": [],
        "available_tracks": [],
        "user_level": "outer",
        "limits": {"playlists": 3, "base_playlists": 1, "extra_playlists": 2, "tracks_per_playlist": 13},
        "extra_playlists": 2,
        "current_user_likes": {},
        "current_user_boosts": {},
        "current_user_comments": {},
        "current_user_downloads": {},
        "current_user_playtime": {},
        "total_mccc_listener": 0,
        "total_mccc_creator": 0,
        "total_mccc_chain": 0,
        "total_mccc_combined": 0,
        "total_pages": 1,
        "page": 1,
    }


def _extract_playlist_grid_block(template_name: str) -> str:
    raw = (ROOT / "templates" / template_name).read_text(encoding="utf-8")
    start = raw.index("{% macro render_playlist_card")
    end = raw.index('<div class="empty-playlists">', start)
    # trim trailing `{% else %}` before empty-playlists and close the outer `{% if ... %}`
    block = raw[start:end].rsplit("{% else %}", 1)[0]
    return block + "\n{% endif %}"


def test_playlist_cards_hide_edit_ui_for_non_owners():
    env = _FakeEnv.build()
    foreign_playlist = {
        "id": 77,
        "user_id": 999,
        "is_owner": False,
        "owner_username": "creator_alice",
        "name": "Alice Public Mix",
        "description": "Read-only public mix",
        "tracks_count": 4,
        "duration_formatted": "12:00",
        "hit_count": 5,
        "like_count": 2,
        "follow_count": 1,
        "is_public": True,
        "cover_art": None,
        "lia_earnings": {
            "has_earnings": True,
            "current_window": {"mccc": 0.01, "points": 10, "hours_until_claim": 5},
            "available_to_claim": {"windows_count": 1, "mccc": 0.02},
        },
    }
    own_playlist = {
        "id": 88,
        "user_id": 1,
        "is_owner": True,
        "owner_username": "viewer",
        "name": "My Own Mix",
        "description": "Editable mix",
        "tracks_count": 2,
        "duration_formatted": "6:00",
        "hit_count": 1,
        "like_count": 0,
        "follow_count": 0,
        "is_public": False,
        "cover_art": None,
        "lia_earnings": None,
    }

    for tpl_name in ("playlists_library.html", "playlists.html"):
        tpl = env.from_string(_extract_playlist_grid_block(tpl_name))
        rendered_foreign = tpl.render(
            playlists_data=[],
            active_playlist=foreign_playlist,
            **_base_context(),
        )
        assert 'data-is-owner="false"' in rendered_foreign
        assert "Curated by" in rendered_foreign
        assert "@creator_alice" in rendered_foreign
        assert "readonly-actions" in rendered_foreign
        assert 'data-action="play-playlist"' in rendered_foreign
        assert 'data-action="view-tracks"' in rendered_foreign
        assert 'data-action="edit-playlist"' not in rendered_foreign
        assert 'data-action="delete-playlist"' not in rendered_foreign
        assert 'data-action="add-tracks-to-playlist"' not in rendered_foreign
        assert 'data-action="show-lia-status"' not in rendered_foreign

        rendered_own = tpl.render(
            playlists_data=[own_playlist],
            active_playlist=own_playlist,
            **_base_context(),
        )
        assert 'data-is-owner="true"' in rendered_own
        assert 'data-action="edit-playlist"' in rendered_own
        assert 'data-action="delete-playlist"' in rendered_own
        assert 'data-action="add-tracks-to-playlist"' in rendered_own
        assert 'data-action="show-lia-status"' in rendered_own


def test_app_playlist_mutation_routes_use_ownership_guard():
    src = (ROOT / "app.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    expected_guarded = {
        "add_tracks_to_playlist",
        "remove_from_playlist",
        "remove_track_from_playlist_rest",
        "update_playlist",
        "claim_lia_earnings",
        "get_lia_status",
        "delete_playlist",
        "toggle_playlist_public",
        "claim_lia",
        "api_mobile_playlist_detail",
        "api_mobile_playlist_update_post",
        "api_mobile_playlist_delete_post",
        "api_mobile_playlist_toggle_public",
        "api_mobile_playlist_tracks",
        "api_mobile_playlist_remove_track",
    }
    found_guarded = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name in expected_guarded:
            fn_src = ast.get_source_segment(src, node) or ""
            if "_require_owned_playlist(" in fn_src:
                found_guarded.add(node.name)
    assert found_guarded == expected_guarded
