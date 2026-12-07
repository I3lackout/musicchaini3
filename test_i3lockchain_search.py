"""Tests for I3lockchain on-page search wiring."""
import pathlib
import re
import unittest


ROOT = pathlib.Path(__file__).resolve().parent
JS_PATH = ROOT / "static/js/I3lockchain_view.js"
BUILDER_PATH = ROOT / "routes/blockchain/i3lockchain_builder.py"
TEMPLATE_PATH = ROOT / "templates/I3lockchain_view.html"


class TestI3lockchainSearchJs(unittest.TestCase):
    def test_js_reads_data_attributes_with_get_attribute(self):
        src = JS_PATH.read_text(encoding="utf-8")
        self.assertIn("getBlockSearchValue", src)
        self.assertIn('getAttribute("data-" + field)', src)
        self.assertNotIn("block.dataset[field]", src)

    def test_js_scroll_targets_bottom_pagination(self):
        src = JS_PATH.read_text(encoding="utf-8")
        self.assertIn("bottom-pagination-controls", src)
        self.assertIn("#unified-blockchain-list", src)

    def test_js_recovers_when_all_filters_off(self):
        src = JS_PATH.read_text(encoding="utf-8")
        self.assertIn("ALL_SEARCH_FIELDS", src)
        self.assertIn("clearSearch", src)

    def test_js_targets_blockchain_rows_only(self):
        src = JS_PATH.read_text(encoding="utf-8")
        self.assertIn("#unified-blockchain-list .block[data-block-type]", src)


class TestI3lockchainSearchTemplate(unittest.TestCase):
    def test_template_exposes_search_fields(self):
        src = TEMPLATE_PATH.read_text(encoding="utf-8")
        for attr in (
            "data-block-type",
            "data-block-id",
            "data-interaction-type",
            "data-username",
            "data-user-id",
            "data-track-id",
            "data-search-index",
        ):
            self.assertIn(attr, src)
        self.assertIn('id="blockSearch"', src)
        self.assertIn('id="executeSearch"', src)
        self.assertIn('id="unified-blockchain-list"', src)
        self.assertIn('id="clearSearch"', src)


class TestI3lockchainSearchBuilder(unittest.TestCase):
    def test_builder_sets_search_index_on_paginated_blocks(self):
        src = BUILDER_PATH.read_text(encoding="utf-8")
        start = src.index("# ----- Step 7c:")
        end = src.index("# ----- Step 8:", start)
        step = src[start:end]
        self.assertIn("for b in paginated_blocks:", step)
        self.assertIn('b["search_index"]', step)


if __name__ == "__main__":
    unittest.main()
