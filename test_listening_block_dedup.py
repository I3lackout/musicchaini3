"""Unit tests for listening playtime block deduplication helpers."""
import unittest
from datetime import datetime, timedelta
from unittest.mock import MagicMock

from routes.helpers.listening_dedup import (
    MIN_BLOCK_SECONDS,
    MIN_BLOCK_MINT_COOLDOWN_SECONDS,
    is_duplicate_playtime_commit,
    mint_cooldown_active,
)


def _listening(**kwargs):
    row = MagicMock()
    row.paused_pending_playtime = kwargs.get("paused_pending_playtime", 0.0)
    row.last_committed_at = kwargs.get("last_committed_at")
    row.last_listen_at = kwargs.get("last_listen_at")
    return row


class ListeningBlockDedupTests(unittest.TestCase):
    def test_no_duplicate_without_prior_commit(self):
        now = datetime.utcnow()
        row = _listening()
        self.assertFalse(is_duplicate_playtime_commit(row, now, 10.0, False))

    def test_duplicate_when_same_chunk_reposted(self):
        now = datetime.utcnow()
        last_at = now - timedelta(seconds=2)
        row = _listening(last_committed_at=last_at, last_listen_at=last_at)
        self.assertTrue(
            is_duplicate_playtime_commit(row, now, MIN_BLOCK_SECONDS + 1, False)
        )

    def test_not_duplicate_when_pending_accumulated(self):
        now = datetime.utcnow()
        last_at = now - timedelta(seconds=2)
        row = _listening(
            last_committed_at=last_at,
            paused_pending_playtime=3.0,
        )
        self.assertFalse(is_duplicate_playtime_commit(row, now, 5.0, False))

    def test_mint_cooldown_within_window(self):
        now = datetime.utcnow()
        row = _listening(last_committed_at=now - timedelta(seconds=10))
        self.assertTrue(mint_cooldown_active(row, now))

    def test_mint_cooldown_expired(self):
        now = datetime.utcnow()
        row = _listening(
            last_committed_at=now - timedelta(seconds=MIN_BLOCK_MINT_COOLDOWN_SECONDS + 1)
        )
        self.assertFalse(mint_cooldown_active(row, now))

    def test_duplicate_end_track_race(self):
        now = datetime.utcnow()
        last_at = now - timedelta(seconds=1)
        row = _listening(last_committed_at=last_at, last_listen_at=last_at)
        self.assertTrue(is_duplicate_playtime_commit(row, now, 2.0, True))


if __name__ == "__main__":
    unittest.main()
