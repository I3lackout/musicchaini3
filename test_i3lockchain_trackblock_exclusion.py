"""Verify track-chain blocks never enter I3lockchain unified queue."""
import pathlib
import unittest


def _is_track_chain_block_type(block_type) -> bool:
    """Mirror of routes.blockchain.i3lockchain_builder._is_track_chain_block_type."""
    bt = (block_type or "").strip().lower()
    if not bt:
        return False
    if bt == "trackblock":
        return True
    return bt.startswith("track_")


ROOT = pathlib.Path(__file__).resolve().parent
BUILDER_PATH = ROOT / "routes/blockchain/i3lockchain_builder.py"
MONOLITH_PATH = ROOT / "app_monolith.py"
TEMPLATE_PATH = ROOT / "templates/I3lockchain_view.html"


class TestTrackChainBlockTypeDetection(unittest.TestCase):
    def test_trackblock_variants_excluded(self):
        for bt in ("trackblock", "TrackBlock", "TRACKBLOCK", " trackblock "):
            self.assertTrue(_is_track_chain_block_type(bt), bt)

    def test_track_prefix_excluded(self):
        for bt in ("track_upload", "track_lized", "track_snapshot", "TRACK_UPLOAD"):
            self.assertTrue(_is_track_chain_block_type(bt), bt)

    def test_non_track_types_allowed(self):
        for bt in ("listenings", "genesis", "upload-block", "action-block", None, ""):
            self.assertFalse(_is_track_chain_block_type(bt), bt)


class TestI3lockchainBuilderSource(unittest.TestCase):
    def test_no_trackblock_wrapping_in_builder(self):
        src = BUILDER_PATH.read_text(encoding="utf-8")
        self.assertNotIn("TrackBlock.query", src)
        self.assertNotIn('block_type="trackblock"', src)
        self.assertNotIn("block_type='trackblock'", src)

    def test_builder_filters_track_chain_at_multiple_stages(self):
        src = BUILDER_PATH.read_text(encoding="utf-8")
        self.assertIn("_blockmodel_not_track_chain_filter", src)
        self.assertIn('_is_excluded_chain_block_type(b.get("block_type"))', src)
        self.assertGreaterEqual(src.count("_is_excluded_chain_block_type"), 3)

    def test_builder_also_excludes_user_chain_blockmodel(self):
        src = BUILDER_PATH.read_text(encoding="utf-8")
        self.assertIn("_blockmodel_i3lockchain_filter", src)
        self.assertIn("_is_user_chain_block_type", src)


class TestMonolithI3lockchainSource(unittest.TestCase):
    def test_monolith_delegates_to_shared_builder(self):
        src = MONOLITH_PATH.read_text(encoding="utf-8")
        start = src.index("def I3lockchain_view")
        end = src.index("\n\n", start)
        fn_src = src[start:end]
        self.assertIn("build_i3lockchain_context", fn_src)
        self.assertNotIn("TrackBlock.query", fn_src)
        self.assertNotIn('block_type="trackblock"', fn_src)
        self.assertNotIn("Step 6b", fn_src)


class TestI3lockchainTemplateDefense(unittest.TestCase):
    def test_template_skips_track_chain_blocks(self):
        src = TEMPLATE_PATH.read_text(encoding="utf-8")
        self.assertIn("_bt_lc", src)
        self.assertIn("not _bt_lc.startswith('track_')", src)
        self.assertNotIn("{% elif block.block_type == 'trackblock' %}", src)

    def test_template_skips_user_chain_blocks(self):
        src = TEMPLATE_PATH.read_text(encoding="utf-8")
        self.assertIn("userblock", src)
        self.assertIn("startswith('user_')", src)


if __name__ == "__main__":
    unittest.main()
