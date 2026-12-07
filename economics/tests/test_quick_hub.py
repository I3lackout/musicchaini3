from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace

from jinja2 import Environment, FileSystemLoader

from musicchain.i18n.catalog import i18n_slug
from musicchain.presentation.quick_hub import (
    QUICK_HUB_COLUMNS,
    QUICK_HUB_ROWS,
    QUICK_HUB_TILES,
    build_quick_hub,
    resolve_url,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _all_declared_endpoints() -> set[str]:
    endpoints: set[str] = set()
    for tile in QUICK_HUB_TILES:
        endpoints.update(tile.endpoints)
        for child in tile.children:
            endpoints.update(child.endpoints)
    return endpoints


def test_quick_hub_grid_structure_and_unique_ids():
    assert len(QUICK_HUB_TILES) == QUICK_HUB_COLUMNS * QUICK_HUB_ROWS == 15
    assert [tile.slot for tile in QUICK_HUB_TILES] == list(range(1, 16))
    tile_ids = [tile.id for tile in QUICK_HUB_TILES]
    assert len(tile_ids) == len(set(tile_ids))
    for tile in QUICK_HUB_TILES:
        child_ids = [child.id for child in tile.children]
        assert len(child_ids) == len(set(child_ids)), f"Duplicate child IDs in tile {tile.id}"


def test_quick_hub_fixes_previously_disabled_sublinks():
    registered = {
        "start": lambda **kw: f"/user/{kw['username']}/start",
        "search": lambda **kw: "/search",
        "economics_page": lambda **kw: "/economics/",
        "itc_epoch.dashboard": lambda **kw: "/itc-epoch/dashboard",
        "playlists": lambda **kw: "/playlists",
        "guide.guide_essence": lambda **kw: "/guide/",
        "ki_district.motion_studio": lambda **kw: "/ki-musicchain-district/motion",
        "ki_district.canvas_studio": lambda **kw: "/ki-musicchain-district/canvas",
        "stalk_bp.hub": lambda **kw: "/stalk/",
        "gift.received_gifts": lambda **kw: "/gift/received",
        "mobile_app.landing": lambda **kw: "/app",
        "test_pilot.test_pilot_page": lambda **kw: "/test-pilot/",
    }

    def fake_url_for(endpoint: str, **kwargs):
        if endpoint not in registered:
            raise LookupError(endpoint)
        return registered[endpoint](**kwargs)

    hub = build_quick_hub(
        user=SimpleNamespace(id=103, username="I3oOoMeR"),
        track=SimpleNamespace(id=27, title="Crunched", genre="Drum & BASS"),
        url_for=fake_url_for,
    )
    by_id = {tile["id"]: {c["id"]: c for c in tile["children"]} for tile in hub["tiles"]}

    assert by_id["musicchain"]["start"]["available"] is True
    assert by_id["musicchain"]["start"]["href"] == "/user/I3oOoMeR/start"
    assert by_id["musicchain"]["guide"]["href"] == "/guide/"

    assert by_id["kai"]["kai-search"]["available"] is True
    assert by_id["kai"]["kai-search"]["href"] == "/search"
    assert by_id["kai"]["kai-motion"]["href"] == "/ki-musicchain-district/motion"
    assert by_id["kai"]["kai-canvas"]["href"] == "/ki-musicchain-district/canvas"

    assert by_id["i3ank"]["economics"]["available"] is True
    assert by_id["i3ank"]["economics"]["href"] == "/economics/"

    assert by_id["blockchains"]["itc-epoch"]["available"] is True
    assert by_id["blockchains"]["itc-epoch"]["href"] == "/itc-epoch/dashboard"

    assert by_id["library-tracks"]["playlists"]["href"] == "/playlists"
    assert by_id["spotlight"]["stalk-hub"]["href"] == "/stalk/"
    assert by_id["spotlight"]["gifts"]["href"] == "/gift/received"
    assert by_id["system"]["mobile-app"]["href"] == "/app"
    assert by_id["system"]["test-pilot"]["href"] == "/test-pilot/"


def test_quick_hub_never_invents_paths_for_missing_endpoints(monkeypatch):
    import sys

    dummy_legacy = SimpleNamespace(
        ECONOMY_HARD_PATHS={},
        LEGACY_ENDPOINT_MAP={},
        NAV_HARD_FALLBACKS={},
    )
    monkeypatch.setitem(sys.modules, "application", SimpleNamespace(legacy_routing=dummy_legacy))
    monkeypatch.setitem(sys.modules, "application.legacy_routing", dummy_legacy)

    href, endpoint = resolve_url(
        ("nonexistent.route",),
        {},
        url_for=lambda *a, **k: (_ for _ in ()).throw(LookupError()),
    )
    assert href is None
    assert endpoint is None


def test_index_template_has_complete_idx_i18n_coverage_and_renders_cleanly():
    html = (PROJECT_ROOT / "templates" / "index.html").read_text(encoding="utf-8")
    en = json.loads((PROJECT_ROOT / "static" / "i18n" / "en" / "generated.json").read_text(encoding="utf-8"))
    de = json.loads((PROJECT_ROOT / "static" / "i18n" / "de" / "generated.json").read_text(encoding="utf-8"))

    item_texts: list[str] = []
    for line in html.splitlines():
        m1 = re.search(r'link_item\(counter,\s*.+?,\s*"([^"]+)"', line)
        m2 = re.search(r'disabled_item\(counter,\s*"([^"]+)"', line)
        if m1:
            item_texts.append(m1.group(1))
        elif m2:
            item_texts.append(m2.group(1))

    assert len(item_texts) > 180
    for text in item_texts:
        key = i18n_slug(text, "idx")
        assert key in en, f"Missing EN i18n key {key} for {text!r}"
        assert key in de, f"Missing DE i18n key {key} for {text!r}"

    # Parse and render templates/index.html standalone (stubbing base.html via DictLoader wrapper)
    class _StubLoader(FileSystemLoader):
        def get_source(self, environment, template):
            if template == "base.html":
                return "{% block content %}{% endblock %}", "base.html", lambda: True
            return super().get_source(environment, template)

    env = Environment(loader=_StubLoader(str(PROJECT_ROOT / "templates")))
    env.filters["i18n_slug"] = lambda val, prefix="": i18n_slug(str(val), prefix)

    def _url_for(endpoint: str, **kwargs):
        if endpoint == "static":
            return f"/static/{kwargs.get('filename', '')}"
        if endpoint == "userchain.user_chain":
            return "/userchain/"
        return f"/{endpoint.replace('.', '/')}"

    env.globals.update(
        url_for=_url_for,
        safe_url_for=_url_for,
        _=lambda key: en.get(key, key),
    )

    tpl = env.get_template("index.html")
    all_ep_builder = lambda ep, **kw: _url_for(ep, **kw)
    hub = build_quick_hub(
        user=SimpleNamespace(id=103, username="I3oOoMeR", is_admin=True),
        track=SimpleNamespace(id=27, title="Crunched", genre="Drum & BASS"),
        url_for=all_ep_builder,
    )

    rendered_admin = tpl.render(
        title="MusicChain - Quick",
        quick_hub=hub,
        user=SimpleNamespace(id=103, username="I3oOoMeR", is_admin=True),
        track=SimpleNamespace(id=27, title="Crunched", genre="Drum & BASS"),
        advertising_featured_campaign_id=3,
    )
    assert "idx." not in rendered_admin.replace('data-i18n="idx.', "")
    assert "/userchain/" in rendered_admin
    assert "/ki-search/search" not in rendered_admin
    assert "Me3r - Overview Console" not in rendered_admin

    rendered_guest = tpl.render(
        title="MusicChain - Quick",
        quick_hub=build_quick_hub(url_for=all_ep_builder),
        user=None,
        track=None,
        advertising_featured_campaign_id=None,
    )
    assert "Me3r - Overview Console" not in rendered_guest
    assert "Playlists - All Playlists" in rendered_guest
