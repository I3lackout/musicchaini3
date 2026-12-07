"""
Listen Triad — one play commit as activist + creator + bridge (chain) legs.

Architecture (keep in mind):
  Event → Meaning → Memory → Identity

  listen_triad is the single source of truth per play commit:
    commit_blockchain → notify_creator → feed_tfps → feed_fragments

  See docs/triad_soul_architecture.md

No hardcoded ritual tracks: any track earns RITUAL_TRACK / CULT_CLASSIC from
listen_triad density over the 13-day memory window (TFPS-aligned).

Early visitors naturally boost founder/creator catalog — founding listeners
(weight in ritual score) without naming a single track on-chain.

Future: McCC mints inherit triad signals (origin, fragment_tags, field_state)
for coin genealogy — invisible in trade, visible in Soul views.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Sequence
from uuid import uuid4

# Message templates — Layer 1 uses keys only; UI resolves track title from track_id.
MESSAGE_KEYS = {
    "activist_listen": "You listened to {track_title}",
    "creator_listen": "{listener_name} listened to {track_title}",
    "bridge_closed": "Triad closed · stabilizer {stabilizer:.0%}",
}

MEMORY_DAYS = 13

# Ritual qualification (any track — density, not hardcoded IDs)
RITUAL_MIN_TRIADS = 40
RITUAL_MIN_UNIQUE_LISTENERS = 8
RITUAL_MIN_REPEAT_RATIO = 0.25  # share of listeners with 2+ triads on same track
FOUNDING_LISTENER_RANK_MAX = 500  # user.id order / account age proxy
FOUNDING_WEIGHT = 1.5


@dataclass
class TriadLegRewards:
    mccc: float = 0.0
    fuel: float = 0.0
    gas: float = 0.0


@dataclass
class ListenTriadEvent:
    """Single bound listen commit — three legs + bridge."""

    event_id: str
    track_id: int
    listener_id: int
    creator_id: int
    seconds: float
    activist: TriadLegRewards
    creator: TriadLegRewards
    bridge: TriadLegRewards
    stabilizer: float
    message_key_activist: str = "activist_listen"
    message_key_creator: str = "creator_listen"
    listener_is_founding: bool = False

    def activist_message(self, *, track_title: str, listener_name: str = "") -> str:
        return MESSAGE_KEYS[self.message_key_activist].format(
            track_title=track_title,
            listener_name=listener_name,
        )

    def creator_message(self, *, track_title: str, listener_name: str) -> str:
        return MESSAGE_KEYS[self.message_key_creator].format(
            track_title=track_title,
            listener_name=listener_name,
        )

    def to_chain_dict(self) -> Dict[str, Any]:
        return {
            "tx_family": "listen_triad",
            "event_id": self.event_id,
            "track_id": self.track_id,
            "listener_id": self.listener_id,
            "creator_id": self.creator_id,
            "seconds": self.seconds,
            "stabilizer": round(self.stabilizer, 6),
            "listener_is_founding": self.listener_is_founding,
            "legs": {
                "activist": {
                    "mccc": self.activist.mccc,
                    "fuel": self.activist.fuel,
                    "gas": self.activist.gas,
                    "message_key": self.message_key_activist,
                },
                "creator": {
                    "mccc": self.creator.mccc,
                    "fuel": self.creator.fuel,
                    "gas": self.creator.gas,
                    "message_key": self.message_key_creator,
                },
                "bridge": {
                    "mccc": self.bridge.mccc,
                    "fuel": self.bridge.fuel,
                    "gas": self.bridge.gas,
                    "message_key": "bridge_closed",
                },
            },
        }


def compute_bridge_stabilizer(
    activist: TriadLegRewards,
    creator: TriadLegRewards,
    bridge: TriadLegRewards,
) -> float:
    """
    1.0 = triad numerically closed; lower = imbalance (burn vs gain drift).
    Uses magnitude balance across McCC legs vs chain leg (heuristic, deterministic).
    """
    mccc_in = abs(activist.mccc) + abs(creator.mccc)
    mccc_chain = abs(bridge.mccc)
    if mccc_in < 1e-12 and mccc_chain < 1e-12:
        return 1.0
    mccc_ratio = min(mccc_chain, mccc_in) / max(mccc_chain, mccc_in, 1e-12)

    fuel_net = activist.fuel + creator.fuel + bridge.fuel
    gas_net = activist.gas + creator.gas + bridge.gas
    fuel_penalty = 1.0 / (1.0 + abs(fuel_net) * 1e4)
    gas_penalty = 1.0 / (1.0 + abs(gas_net) * 1e4)

    stabilizer = mccc_ratio * 0.6 + fuel_penalty * 0.2 + gas_penalty * 0.2
    return round(max(0.0, min(1.0, stabilizer)), 6)


def build_listen_triad(
    *,
    track_id: int,
    listener_id: int,
    creator_id: int,
    seconds: float,
    rewards_flat: Mapping[str, float],
    listener_is_founding: bool = False,
    event_id: Optional[str] = None,
) -> ListenTriadEvent:
    activist = TriadLegRewards(
        mccc=float(rewards_flat.get("listener_mccc") or 0),
        fuel=float(rewards_flat.get("listener_fuel") or 0),
        gas=float(rewards_flat.get("listener_gas") or 0),
    )
    creator = TriadLegRewards(
        mccc=float(rewards_flat.get("creator_mccc") or 0),
        fuel=float(rewards_flat.get("creator_fuel") or 0),
        gas=float(rewards_flat.get("creator_gas") or 0),
    )
    bridge = TriadLegRewards(
        mccc=float(rewards_flat.get("chain_mccc") or 0),
        fuel=float(rewards_flat.get("chain_fuel") or 0),
        gas=float(rewards_flat.get("chain_gas") or 0),
    )
    stabilizer = compute_bridge_stabilizer(activist, creator, bridge)
    return ListenTriadEvent(
        event_id=event_id or str(uuid4()),
        track_id=int(track_id),
        listener_id=int(listener_id),
        creator_id=int(creator_id),
        seconds=float(seconds),
        activist=activist,
        creator=creator,
        bridge=bridge,
        stabilizer=stabilizer,
        listener_is_founding=bool(listener_is_founding),
    )


@dataclass
class TrackTriadMetrics:
    track_id: int
    triad_count: int = 0
    unique_listeners: int = 0
    repeat_listener_count: int = 0
    founding_weighted_triads: float = 0.0
    avg_stabilizer: float = 0.0
    stabilizer_sum: float = 0.0

    @property
    def repeat_ratio(self) -> float:
        if self.unique_listeners <= 0:
            return 0.0
        return self.repeat_listener_count / self.unique_listeners


def aggregate_triad_metrics(events: Sequence[Mapping[str, Any]]) -> TrackTriadMetrics:
    """Replay listen_triad rows into per-track metrics (Layer 2 input)."""
    if not events:
        return TrackTriadMetrics(track_id=0)

    track_id = int(events[0].get("track_id") or 0)
    per_listener: Dict[int, int] = {}
    metrics = TrackTriadMetrics(track_id=track_id)

    for ev in events:
        lid = int(ev.get("listener_id") or 0)
        per_listener[lid] = per_listener.get(lid, 0) + 1
        metrics.triad_count += 1
        stab = float(ev.get("stabilizer") or 0)
        metrics.stabilizer_sum += stab
        weight = FOUNDING_WEIGHT if ev.get("listener_is_founding") else 1.0
        metrics.founding_weighted_triads += weight

    metrics.unique_listeners = len(per_listener)
    metrics.repeat_listener_count = sum(1 for c in per_listener.values() if c >= 2)
    if metrics.triad_count:
        metrics.avg_stabilizer = metrics.stabilizer_sum / metrics.triad_count
    return metrics


def derive_fragments(metrics: TrackTriadMetrics) -> List[str]:
    """Layer 3 — deterministic fragment labels from triad density (no hardcoded tracks)."""
    fragments: List[str] = []
    weighted = metrics.founding_weighted_triads

    if metrics.triad_count >= RITUAL_MIN_TRIADS and metrics.unique_listeners >= RITUAL_MIN_UNIQUE_LISTENERS:
        fragments.append("RITUAL_TRACK")
    if metrics.repeat_ratio >= RITUAL_MIN_REPEAT_RATIO and metrics.triad_count >= 20:
        fragments.append("HIGH_RETENTION")
    if weighted >= RITUAL_MIN_TRIADS * 0.6 and metrics.unique_listeners >= 5:
        fragments.append("FOUNDING_FAVORITE")
    if metrics.avg_stabilizer >= 0.85 and metrics.triad_count >= 30:
        fragments.append("STABLE_TRIAD")
    if "RITUAL_TRACK" in fragments and "HIGH_RETENTION" in fragments and "STABLE_TRIAD" in fragments:
        fragments.append("CULT_CLASSIC")
    return fragments


def derive_genome_axes(metrics: TrackTriadMetrics) -> Dict[str, int]:
    """Layer 2 UI projection — perceived axes from behavior, not BPM/tags."""
    if metrics.triad_count <= 0:
        return {
            "love": 0,
            "energy": 0,
            "community": 0,
            "flow": 0,
            "hype": 0,
        }

    love = min(100, int(40 + metrics.repeat_ratio * 120))
    energy = min(100, int(30 + math.log1p(metrics.triad_count) * 12))
    community = min(100, int(20 + metrics.unique_listeners * 3))
    flow = min(100, int(metrics.avg_stabilizer * 100))
    hype = min(100, int(25 + metrics.founding_weighted_triads / max(metrics.triad_count, 1) * 40))

    return {
        "love": love,
        "energy": energy,
        "community": community,
        "flow": flow,
        "hype": hype,
    }


def evolution_stage(fragments: Sequence[str]) -> str:
    if "CULT_CLASSIC" in fragments:
        return "Cult Classic"
    if "RITUAL_TRACK" in fragments:
        return "Loved"
    if "HIGH_RETENTION" in fragments or "FOUNDING_FAVORITE" in fragments:
        return "Rising"
    return "Seed"


def _genealogy_field_state(stabilizer: float) -> str:
    if stabilizer >= 0.85:
        return "stable"
    if stabilizer >= 0.70:
        return "balancing"
    return "drifting"


def _genealogy_retention(repeat_depth: int) -> str:
    if repeat_depth >= 5:
        return "high"
    if repeat_depth >= 2:
        return "medium"
    return "low"


def build_mccc_genealogy_metadata(
    triad: ListenTriadEvent,
    *,
    field_state: str = "",
    fragment_tags: Optional[Sequence[str]] = None,
    repeat_depth: int = 0,
    retention: str = "",
) -> Dict[str, Any]:
    """
    Stub metadata stamped on McCC mints from listen_triad commits.
    Signals only — invisible in trade UIs, visible in Soul / genealogy views.
    """
    tags = [str(t).lower() for t in (fragment_tags or [])]
    if triad.listener_is_founding and "founding" not in tags:
        tags.append("founding")
    if triad.stabilizer >= 0.85 and "stable_triad" not in tags:
        tags.append("stable_triad")

    return {
        "origin": "listen_triad",
        "event_id": triad.event_id,
        "track_id": int(triad.track_id),
        "field_state": field_state or _genealogy_field_state(triad.stabilizer),
        "retention": retention or _genealogy_retention(int(repeat_depth)),
        "repeat_depth": int(repeat_depth),
        "fragment_tags": tags,
        "stabilizer": round(float(triad.stabilizer), 6),
        "listener_is_founding": bool(triad.listener_is_founding),
    }
