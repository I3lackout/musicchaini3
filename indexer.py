"""MusicChain-i3 Python Indexer skeleton.

Consumes on-chain events (via WebSocket/RPC/Alchemy) and off-chain logs
to emit canonical progression state, reward batches, and analytic feeds.
"""

import asyncio
import json
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, Dict, Iterable, List, Optional

from extensions import db
from blockchain_models import (
    Track,
    User,
    MusicChainLog,
)


class AlchemyEventSubscriber:
    """Subscribes to Alchemy WebSocket events for RewardEngine + TrackNFT."""

    def __init__(self, websocket_url: str, contract_addresses: Iterable[str]):
        self.websocket_url = websocket_url
        self.contracts = set(contract_addresses)
        self.session = None
        self.running = False

    async def connect(self):
        import websockets

        self.running = True
        async with websockets.connect(self.websocket_url) as ws:
            subscribe_payload = {
                "jsonrpc": "2.0",
                "id": 0,
                "method": "alchemy_pendingTransactions",
                "params": [{"fromAddress": None, "toAddress": list(self.contracts)}],
            }
            await ws.send(json.dumps(subscribe_payload))
            while self.running:
                payload = await ws.recv()
                try:
                    data = json.loads(payload)
                except Exception:
                    continue
                event = data.get("params", {}).get("result")
                if event:
                    yield event

    def stop(self):
        self.running = False


class RewardBatch:
    def __init__(self, user_id: int):
        self.user_id = user_id
        self.mccc = Decimal("0")
        self.fuel = Decimal("0")
        self.gas = Decimal("0")
        self.seconds = 0

    def add(self, mccc: Decimal, fuel: Decimal, gas: Decimal, seconds: int):
        self.mccc += mccc
        self.fuel += fuel
        self.gas += gas
        self.seconds += seconds


class Indexer:
    """Responsible for building progression, reward batches, anomaly detection, and event mirroring."""

    def __init__(self, rpc_url: str, contract_addresses: Iterable[str]):
        self.events = AlchemyEventSubscriber(
            websocket_url=rpc_url, contract_addresses=contract_addresses
        )
        self.reward_batches: Dict[int, RewardBatch] = {}
        self.progression_cache: Dict[int, Dict[str, Any]] = {}

    def ingest_offchain_logs(self, user_id: int, seconds_listened: int):
        """Translate off-chain listen logs into reward predictions."""
        reward = self._calculate_rewards(seconds_listened)
        batch = self.reward_batches.setdefault(user_id, RewardBatch(user_id))
        batch.add(
            mccc=reward["mccc"],
            fuel=reward["fuel"],
            gas=reward["gas"],
            seconds=seconds_listened,
        )

    def _calculate_rewards(self, seconds_listened: int) -> Dict[str, Decimal]:
        base_rate = Decimal("0.0000003521316")
        mccc = base_rate * Decimal(seconds_listened)
        fuel = Decimal("0.031") * Decimal(seconds_listened) / Decimal("60")
        gas = Decimal("0.13") * Decimal(seconds_listened) / Decimal("60")
        return {"mccc": mccc, "fuel": fuel, "gas": gas}

    def build_progression_snapshot(self):
        """Serializes progression rules for tracks to share with the UI."""
        tracks = Track.query.limit(200).all()
        snapshot: List[Dict[str, Any]] = []
        for track in tracks:
            snapshot.append(
                {
                    "track_id": track.id,
                    "title": track.title,
                    "playtime": track.playtime,
                    "like_count": track.like_count,
                    "repost_count": track.repost_count,
                    "progression": track.progression_json or {},
                }
            )
        self.progression_cache[datetime.utcnow().isoformat()] = {"tracks": snapshot}

    def emit_reward_batches(self):
        """Return compiled batches ready for on-chain submission."""
        payload = []
        for batch in list(self.reward_batches.values()):
            if batch.seconds == 0:
                continue
            payload.append(
                {
                    "user_id": batch.user_id,
                    "timestamp": datetime.utcnow().isoformat(),
                    "seconds": batch.seconds,
                    "mccc": str(batch.mccc),
                    "fuel": str(batch.fuel),
                    "gas": str(batch.gas),
                }
            )
            del self.reward_batches[batch.user_id]
        return payload

    async def run(self):
        """Main loop (websocket / Alchemy + off-chain integration)."""
        async for event in self.events.connect():
            parsed = self._parse_event(event)
            if parsed:
                self._handle_event(parsed)
            await asyncio.sleep(0.25)

    def _parse_event(self, event: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if not event:
            return None
        # placeholder for actual mapping logic
        return event

    def _handle_event(self, parsed_event: Dict[str, Any]):
        # handle RewardPaid, TrackUploaded, etc.
        MusicChainLog(
            user_id=parsed_event.get("user_id", 0),
            track_id=parsed_event.get("track_id", 0),
            fuel_delta=parsed_event.get("fuel", 0),
            gas_delta=parsed_event.get("gas", 0),
            mccc_delta=parsed_event.get("mccc", 0),
            itc_delta=0,
            reason="event mirrored",
            data=json.dumps(parsed_event),
        )
        db.session.commit()


def bootstrap_indexer() -> Indexer:
    rpc = "wss://eth-mainnet.g.alchemy.com/v2/your-key"
    contracts = ["0xTrackNFT", "0xRewardEngine"]
    indexer = Indexer(rpc_url=rpc, contract_addresses=contracts)
    indexer.build_progression_snapshot()
    return indexer
