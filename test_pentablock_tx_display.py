"""Tests for pentablock transaction display helper."""
import json
import unittest

from routes.helpers.pentablock_tx_display import (
    build_pentablock_tx_display,
    format_pentablock_number,
    is_pentablock_tx_type,
)


class TestFormatPentablockNumber(unittest.TestCase):
    def test_trims_trailing_zeros(self):
        self.assertEqual(format_pentablock_number("40.768000000000000000000"), "40.768")

    def test_no_scientific_notation(self):
        self.assertEqual(format_pentablock_number("1.43557e-05"), "0.00001436")

    def test_zero(self):
        self.assertEqual(format_pentablock_number(0), "0")


class TestListeningsDisplay(unittest.TestCase):
    def test_listen_listener_format(self):
        tx = {
            "tx_type": "listen_listener",
            "from_user": None,
            "to_user": 103,
            "amount": 1.43557e-05,
            "track_id": 3,
            "data": json.dumps({
                "track_id": 3,
                "playtime_seconds": 40.768,
                "listener_mccc": 1.43557e-05,
                "listener_fuel": -0.0000007,
                "listener_gas": 0.0000003,
            }),
        }
        d = build_pentablock_tx_display(tx, block_type="listenings")
        self.assertTrue(d["handled"])
        self.assertEqual(d["from_display"], "Isystem3")
        self.assertEqual(d["to_display"], "103")
        self.assertNotIn("e-", d["amount_display"].lower())
        self.assertTrue(any("track #3" in line["value"] for line in d["context_lines"]))
        self.assertTrue(any(line["label"] == "Playtime" for line in d["context_lines"]))
        playtime = next(line for line in d["context_lines"] if line["label"] == "Playtime")
        self.assertEqual(playtime["value"], "40.768s")
        self.assertTrue(any("Listener" in line["label"] for line in d["resource_lines"]))

    def test_listen_summary_totals(self):
        tx = {
            "tx_type": "listen_summary",
            "from_user": None,
            "to_user": None,
            "amount": 0.001,
            "data": {
                "track_id": 3,
                "total_mccc": 0.001,
                "total_fuel": -0.0005,
                "total_gas": 0.0002,
            },
        }
        d = build_pentablock_tx_display(tx)
        labels = [line["label"] for line in d["summary_lines"]]
        self.assertIn("Total MCCC", labels)
        self.assertIn("Total FUEL", labels)
        self.assertIn("Total GAS", labels)


class TestTinteractionDisplay(unittest.TestCase):
    def test_like_interaction(self):
        tx = {
            "tx_type": "tinteraction_like",
            "from_user": 5,
            "to_user": 10,
            "amount": 0.00023,
            "track_id": 7,
            "data": json.dumps({
                "interaction": "like",
                "emoji": "💖",
                "track_id": 7,
                "track_title": "Test Track",
                "activist_mccc": 0.00023,
                "creator_mccc": 0.00016,
                "burned_mccc": 0.0000466,
                "total_mccc": 0.0004366,
            }),
        }
        d = build_pentablock_tx_display(tx, block_type="interactions")
        self.assertTrue(d["handled"])
        self.assertTrue(any("Like" in line.get("value", "") for line in d["context_lines"]))


class TestPentablockTxTypes(unittest.TestCase):
    def test_known_types(self):
        for t in (
            "listen_listener",
            "tinteraction_boost",
            "pinteraction_mindblown",
            "trade_accept",
            "shop",
            "reward_daily_mccc",
            "track_upload",
            "advertising_summary",
        ):
            self.assertTrue(is_pentablock_tx_type(t))


class TestLiveSessionDisplay(unittest.TestCase):
    def test_watchtime_viewer_resources(self):
        tx = {
            "tx_type": "live_session_watchtime_viewer",
            "from_user": 42,
            "to_user": 7,
            "amount": 0.000123456789012345,
            "data": json.dumps({
                "session_id": 12,
                "session_title": "Late Night Set",
                "viewer_username": "listener1",
                "host_username": "dj_host",
                "watch_time_seconds": 90,
                "viewer_mccc": -0.000123456789012345,
                "viewer_fuel": -0.0000007,
                "viewer_gas": 0.0000003,
                "chain_mccc": 0.000000012345,
                "chain_fuel": 0.00000007,
                "chain_gas": 0.00000003,
            }),
        }
        d = build_pentablock_tx_display(tx, block_type="watchtime")
        self.assertTrue(d["handled"])
        self.assertNotIn("e-", d["amount_display"].lower())
        labels = [line["label"] for line in d["resource_lines"]]
        self.assertIn("Viewer McCC", labels)
        self.assertIn("Chain McCC", labels)
        watchtime = next(line for line in d["context_lines"] if line["label"] == "Watchtime")
        self.assertEqual(watchtime["value"], "90s")

    def test_watchtime_summary_totals_and_legs(self):
        tx = {
            "tx_type": "live_session_watchtime_summary",
            "from_user": None,
            "to_user": 7,
            "amount": 0.0015,
            "data": {
                "session_id": 12,
                "total_mccc": 0.0015,
                "total_fuel": -0.00063,
                "total_gas": 0.00027,
                "viewer_deltas": {"mccc": -0.001, "fuel": -0.00045, "gas": 0.0002},
                "host_deltas": {"mccc": 0.0005, "fuel": -0.00018, "gas": 0.00007},
                "total_chain_mccc": 0.00000015,
                "total_chain_fuel": 0.00000007,
                "total_chain_gas": 0.00000003,
            },
        }
        d = build_pentablock_tx_display(tx, block_type="watchtime")
        summary_labels = [line["label"] for line in d["summary_lines"]]
        self.assertEqual(summary_labels, ["McCC Total", "FUEL Total", "GAS Total"])
        self.assertEqual(d["summary_lines"][0]["emoji"], "💎")
        self.assertEqual(d["summary_lines"][0]["value"], "0.0015")
        resource_labels = [line["label"] for line in d["resource_lines"]]
        self.assertIn("Viewer McCC", resource_labels)
        self.assertIn("Host McCC", resource_labels)
        self.assertIn("Chain McCC", resource_labels)

    def test_host_summary_nested_rewards(self):
        tx = {
            "tx_type": "live_session_host_summary",
            "from_user": None,
            "to_user": 7,
            "amount": 0.05,
            "data": {
                "session_id": 99,
                "host_totals": {"mccc": 0.05, "fuel": 0.02, "gas": 0.01},
                "rewards": {
                    "viewer": {"mccc": 0.1, "fuel": 0.04, "gas": 0.02},
                    "host": {"mccc": 0.05, "fuel": 0.02, "gas": 0.01},
                    "chain": {"mccc": 0.001, "fuel": 0.0004, "gas": 0.0002},
                },
                "total_resources": {"mccc": 0.151, "fuel": 0.0604, "gas": 0.0302},
            },
        }
        d = build_pentablock_tx_display(tx)
        self.assertIn("Host McCC", [line["label"] for line in d["resource_lines"]])
        self.assertIn("Viewer McCC", [line["label"] for line in d["resource_lines"]])
        self.assertIn("McCC Total", [line["label"] for line in d["summary_lines"]])

    def test_live_session_summary_block_hides_leg_txs(self):
        leg = build_pentablock_tx_display(
            {"tx_type": "reward_host_mccc", "amount": 0.05},
            block_type="LIVE_SESSION_SUMMARY",
        )
        self.assertTrue(leg.get("hidden"))
        self.assertEqual(leg["resource_lines"], [])

    def test_live_session_summary_block_display(self):
        from routes.helpers.pentablock_tx_display import build_live_session_summary_block_display

        block = {
            "block_type": "LIVE_SESSION_SUMMARY",
            "transactions_rel": [
                {
                    "tx_type": "live_session_host_summary",
                    "session_id": 42,
                    "session_title": "Night Stream",
                    "host_username": "DJ",
                    "total_watch_time": 3600,
                    "total_viewers": 12,
                    "peak_viewers": 8,
                    "sia_points": 44.5,
                    "interaction_breakdown": {"love": 3, "boost": 1, "tip": 0},
                    "rewards": {
                        "viewer": {"mccc": 0.1, "fuel": 0.04, "gas": 0.02},
                        "host": {"mccc": 0.05, "fuel": 0.02, "gas": 0.01},
                        "chain": {"mccc": 0.001, "fuel": 0.0004, "gas": 0.0002},
                    },
                    "total_mccc": 0.151,
                    "total_fuel": 0.0604,
                    "total_gas": 0.0302,
                },
                {"tx_type": "reward_host_mccc", "amount": 0.05},
            ],
        }
        display = build_live_session_summary_block_display(block)
        labels = [line["label"] for line in display["context_lines"]]
        self.assertIn("Session", labels)
        self.assertIn("Watchtime", labels)
        self.assertIn("Viewers", labels)
        self.assertIn("SIA Points", labels)
        self.assertIn("Love", labels)
        self.assertIn("Viewer McCC", [line["label"] for line in display["resource_lines"]])
        self.assertIn("McCC Total", [line["label"] for line in display["summary_lines"]])


if __name__ == "__main__":
    unittest.main()
