"""Shape tests for mobile wallet + I3lockchain API helpers."""
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parent


class TestI3BlocksForMobileApi(unittest.TestCase):
    def _merge(self, context):
        from routes.blockchain.i3lockchain_routes import _blocks_for_mobile_api

        return _blocks_for_mobile_api(context)

    def test_prepends_genesis_when_queue_empty(self):
        genesis = {
            "index": 0,
            "block_type": "genesis",
            "hash": "abc",
            "timestamp": "2020-01-01T00:00:00",
            "transactions_rel": [],
            "subblocks": [],
        }
        context = {
            "unified_blocks": [],
            "genesis_block": genesis,
            "genesis_pentablock": None,
            "genesis_itcblock": None,
        }
        blocks, genesis_map = self._merge(context)
        self.assertEqual(len(blocks), 1)
        self.assertEqual(blocks[0]["index"], 0)
        self.assertIn("genesis_block", genesis_map)

    def test_merges_queue_after_genesis(self):
        context = {
            "unified_blocks": [
                {
                    "index": 5,
                    "block_type": "listenings",
                    "hash": "h5",
                    "timestamp": "2021-01-01T00:00:00",
                    "transactions_rel": [],
                    "subblocks": [],
                }
            ],
            "genesis_block": {
                "index": 0,
                "block_type": "genesis",
                "hash": "g0",
                "timestamp": "2020-01-01T00:00:00",
                "transactions_rel": [],
                "subblocks": [],
            },
            "genesis_pentablock": {
                "index": 1,
                "block_type": "pentablock-genesis",
                "hash": "g1",
                "timestamp": "2020-01-01T00:00:01",
                "transactions_rel": [],
                "subblocks": [],
            },
            "genesis_itcblock": None,
        }
        blocks, _ = self._merge(context)
        self.assertEqual([b["index"] for b in blocks], [0, 1, 5])

    def test_queue_blocks_desc_after_genesis(self):
        context = {
            "unified_blocks": [
                {
                    "index": 3,
                    "block_type": "listenings",
                    "hash": "h3",
                    "timestamp": "2021-01-01T00:00:00",
                    "transactions_rel": [],
                    "subblocks": [],
                },
                {
                    "index": 7,
                    "block_type": "listenings",
                    "hash": "h7",
                    "timestamp": "2022-01-01T00:00:00",
                    "transactions_rel": [],
                    "subblocks": [],
                },
            ],
            "genesis_block": {
                "index": 0,
                "block_type": "genesis",
                "hash": "g0",
                "timestamp": "2020-01-01T00:00:00",
                "transactions_rel": [],
                "subblocks": [],
            },
            "genesis_pentablock": {
                "index": 1,
                "block_type": "pentablock-genesis",
                "hash": "g1",
                "timestamp": "2020-01-01T00:00:01",
                "transactions_rel": [],
                "subblocks": [],
            },
            "genesis_itcblock": {
                "index": 2,
                "block_type": "itc-genesis",
                "hash": "g2",
                "timestamp": "2020-01-01T00:00:02",
                "transactions_rel": [],
                "subblocks": [],
            },
        }
        blocks, _ = self._merge(context)
        self.assertEqual([b["index"] for b in blocks], [0, 1, 2, 7, 3])


class TestWalletBalanceRouteSource(unittest.TestCase):
    def test_api_balance_returns_wrapped_balances(self):
        src = (ROOT / "routes/wallet/wallet.py").read_text(encoding="utf-8")
        self.assertIn("'success': True", src)
        self.assertIn("'balances': balances", src)
        self.assertIn("json_with_session", src)


class TestI3BlocksApiAuth(unittest.TestCase):
    def test_blocks_api_is_public_read(self):
        src = (ROOT / "routes/blockchain/i3lockchain_routes.py").read_text(encoding="utf-8")
        marker = '@i3lockchain_bp.route("/api/i3lockchain/blocks", methods=["GET"])'
        start = src.index(marker)
        end = src.index("def api_i3lockchain_blocks", start)
        decorator_block = src[start:end]
        self.assertNotIn("@login_required", decorator_block)

    def test_blocks_route_path(self):
        src = (ROOT / "routes/blockchain/i3lockchain_routes.py").read_text(encoding="utf-8")
        self.assertIn('/api/i3lockchain/blocks', src)


class TestMobileApiHelpers(unittest.TestCase):
    def test_unauthorized_message_for_mobile(self):
        src = (ROOT / "routes/utils/mobile_api.py").read_text(encoding="utf-8")
        self.assertIn("Session expired. Please sign in again.", src)

    def test_json_with_session_helper_exists(self):
        src = (ROOT / "routes/utils/mobile_api.py").read_text(encoding="utf-8")
        self.assertIn("def json_with_session", src)
        self.assertIn("session_cookie", src)


if __name__ == "__main__":
    unittest.main()
