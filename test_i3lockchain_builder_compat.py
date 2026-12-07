"""Tests for I3lockchain builder schema-compat helpers."""
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parent


class TestNormalizeJsonIdList(unittest.TestCase):
    def _fn(self):
        from routes.blockchain.i3_db_compat import normalize_json_id_list
        return normalize_json_id_list

    def test_empty(self):
        fn = self._fn()
        self.assertEqual(fn(None), [])
        self.assertEqual(fn([]), [])

    def test_list(self):
        fn = self._fn()
        self.assertEqual(fn([1, 2, "3"]), [1, 2, 3])

    def test_json_string(self):
        fn = self._fn()
        self.assertEqual(fn("[1, 2, 3]"), [1, 2, 3])

    def test_csv_string(self):
        fn = self._fn()
        self.assertEqual(fn("1,2,3"), [1, 2, 3])


class TestI3lockchainBuilderSource(unittest.TestCase):
    def test_builder_uses_safe_query_helpers(self):
        src = (ROOT / "routes/blockchain/i3lockchain_builder.py").read_text(encoding="utf-8")
        self.assertIn("safe_query_all", src)
        self.assertIn("normalize_json_id_list", src)


if __name__ == "__main__":
    unittest.main()
