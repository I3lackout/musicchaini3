"""
Deterministic per-validator RNG for reproducible multi-node simulation.
"""

from __future__ import annotations

import hashlib
import random
from typing import Any, Dict, List, Optional


class DeterministicRNG:
    """Isolated RNG stream keyed by cluster seed + validator/node id."""

    def __init__(self, cluster_seed: int, scope: str):
        digest = hashlib.sha256(f"{cluster_seed}:{scope}".encode()).digest()
        self._rng = random.Random(int.from_bytes(digest[:8], "big"))
        self.scope = scope

    def random(self) -> float:
        return self._rng.random()

    def randint(self, a: int, b: int) -> int:
        return self._rng.randint(a, b)

    def choice(self, seq: List[Any]) -> Any:
        return self._rng.choice(seq)

    def hex(self, nbytes: int = 16) -> str:
        return self._rng.randbytes(nbytes).hex()

    def fork_roots(self, epoch_id: int) -> tuple[str, str]:
        """Generate two distinct synthetic system roots for equivocation tests."""
        a = hashlib.sha256(f"{self.scope}:fork_a:{epoch_id}".encode()).hexdigest()
        b = hashlib.sha256(f"{self.scope}:fork_b:{epoch_id}".encode()).hexdigest()
        return a, b
