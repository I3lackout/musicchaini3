"""Verify user-chain blocks never enter I3lockchain unified queue."""
import pathlib
import unittest


def _is_user_chain_block_type(block_type) -> bool:
    """Mirror of routes.blockchain.i3lockchain_builder._is_user_chain_block_type."""
    bt = (block_type or "").strip().lower()
    if not bt:
        return False
    if bt == "userblock":
        return True
    if bt.startswith("user_") or bt.startswith("user-"):
        return True
    return False


ROOT = pathlib.Path(__file__).resolve().parent
BUILDER_PATH = ROOT / "routes/blockchain/i3lockchain_builder.py"
USERCHAIN_BUILDER_PATH = ROOT / "routes/userchain/userchain_builder.py"
USERCHAIN_ROUTES_PATH = ROOT / "routes/userchain/userchain_routes.py"
TEMPLATE_PATH = ROOT / "templates/I3lockchain_view.html"
USER_TEMPLATE_PATH = ROOT / "templates/user_blockchain.html"


class TestUserChainBlockTypeDetection(unittest.TestCase):
    def test_userblock_variants_excluded(self):
        for bt in ("userblock", "UserBlock", "USERBLOCK", " userblock "):
            self.assertTrue(_is_user_chain_block_type(bt), bt)

    def test_user_prefix_excluded(self):
        for bt in ("user_active_chain", "user_passive_chain", "user_chunk", "USER_ACTIVE"):
            self.assertTrue(_is_user_chain_block_type(bt), bt)

    def test_user_hyphen_prefix_excluded(self):
        for bt in ("user-active-chain", "user-passive-chain"):
            self.assertTrue(_is_user_chain_block_type(bt), bt)

    def test_non_user_types_allowed(self):
        for bt in ("listenings", "genesis", "upload-block", "trackblock", None, ""):
            self.assertFalse(_is_user_chain_block_type(bt), bt)


class TestI3lockchainBuilderUserExclusion(unittest.TestCase):
    def test_builder_has_user_chain_exclusion(self):
        src = BUILDER_PATH.read_text(encoding="utf-8")
        self.assertIn("_is_user_chain_block_type", src)
        self.assertIn("_blockmodel_not_user_chain_filter", src)
        self.assertIn("_blockmodel_i3lockchain_filter", src)
        self.assertIn("_is_excluded_chain_block_type", src)

    def test_builder_does_not_wrap_user_chain_models(self):
        src = BUILDER_PATH.read_text(encoding="utf-8")
        self.assertNotIn("UserActiveChainBlock.query", src)
        self.assertNotIn("UserPassiveChainBlock.query", src)


class TestUserChainModuleExists(unittest.TestCase):
    def test_userchain_routes_registered_helper(self):
        src = USERCHAIN_ROUTES_PATH.read_text(encoding="utf-8")
        self.assertIn("url_prefix=\"/userchain\"", src)
        self.assertIn("register_userchain_routes", src)

    def test_userchain_builder_queries_dedicated_tables(self):
        src = USERCHAIN_BUILDER_PATH.read_text(encoding="utf-8")
        self.assertIn("UserActiveChainBlock", src)
        self.assertIn("UserPassiveChainBlock", src)
        self.assertIn("user-active-chain", src)
        self.assertIn("user-passive-chain", src)

    def test_userchain_template_exists(self):
        src = USER_TEMPLATE_PATH.read_text(encoding="utf-8")
        self.assertIn("User-Chain", src)
        self.assertIn("userchain.user_chain", src)


class TestI3lockchainTemplateUserDefense(unittest.TestCase):
    def test_template_skips_user_chain_blocks(self):
        src = TEMPLATE_PATH.read_text(encoding="utf-8")
        self.assertIn("userblock", src)
        self.assertIn("startswith('user_')", src)
        self.assertIn("startswith('user-')", src)


if __name__ == "__main__":
    unittest.main()
