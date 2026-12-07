"""
ResourceEngine.py - Single Source of Truth for MusicChain Economic Logic

Centralizes all MCCC/Fuel/Gas calculations to eliminate duplication across:
- Flask routes (playtime, interactions, live sessions)
- Blockchain system (block generation, aggregation)
- TOVS system (economic modeling)

All economic computations MUST use this engine to ensure consistency.
"""

from dataclasses import dataclass
from typing import Dict, Optional
import math


@dataclass(frozen=True)
class ResourceRates:
    """Immutable resource rate container."""
    mccc: float
    fuel: float
    gas: float


class ResourceEngine:
    """
    Single source of truth for MusicChain economic logic.
    All routes (playtime, blockchain, live sessions) MUST use this.
    """

    # -----------------------------
    # Canonical per-second rates
    # -----------------------------

    LISTENER = ResourceRates(
        mccc=0.0000003521316,
        fuel=-0.0000007,
        gas=0.0000003
    )

    CREATOR = ResourceRates(
        mccc=0.00000000361,
        fuel=0.0000000045313,
        gas=-0.0000000131
    )

    CHAIN = ResourceRates(
        mccc=0.00000000301,
        fuel=0.0000000274,
        gas=0.0000000381
    )

    # Session playtime rates (enhanced for live sessions)
    SESSION_LISTENER = ResourceRates(
        mccc=0.0000004521316,
        fuel=-0.0000009,
        gas=0.0000004
    )

    SESSION_CREATOR = ResourceRates(
        mccc=0.00000000451,
        fuel=0.0000000058313,
        gas=-0.0000000151
    )

    SESSION_CHAIN = ResourceRates(
        mccc=0.00000000401,
        fuel=0.0000000374,
        gas=0.0000000481
    )

    # -----------------------------
    # Interaction-specific deltas (from verified TOVS system)
    # -----------------------------

    # Track Interactions (TIA)
    INTERACTIONS = {
        "like": {
            "creator": ResourceRates(mccc=0.00016, fuel=0.00620, gas=0.00220),
            "activist": ResourceRates(mccc=0.00023, fuel=-0.00850, gas=-0.00380),
            "chain": ResourceRates(mccc=0.0000466, fuel=0.0012, gas=0.0012)
        },
        "boost": {
            "creator": ResourceRates(mccc=0.00016, fuel=0.00120, gas=0.00220),
            "activist": ResourceRates(mccc=0.00023, fuel=-0.00350, gas=-0.00380),
            "chain": ResourceRates(mccc=0.000046, fuel=0.0012, gas=0.0012)
        },
        "follow": {
            "creator": ResourceRates(mccc=0.025, fuel=0.00120, gas=-0.00280),
            "activist": ResourceRates(mccc=-0.025, fuel=-0.00350, gas=0.00120),
            "chain": ResourceRates(mccc=0.000466, fuel=0.0012, gas=0.0012)
        },
        "download": {
            "creator": ResourceRates(mccc=0.231, fuel=0.00120, gas=-0.00280),
            "activist": ResourceRates(mccc=-0.231, fuel=-0.00350, gas=0.00120),
            "chain": ResourceRates(mccc=0.076, fuel=0.0166, gas=0.0166)
        },
        "comment": {
            "creator": ResourceRates(mccc=0.00016, fuel=0.00370, gas=-0.00030),
            "activist": ResourceRates(mccc=0.00023, fuel=-0.00100, gas=-0.00130),
            "chain": ResourceRates(mccc=0.000466, fuel=0.0012, gas=0.0012)
        }
    }

    # SIA Interactions (Live Sessions)
    SIA_INTERACTIONS = {
        "love": {
            "creator": ResourceRates(mccc=0.000146, fuel=0.002580, gas=0.000903),
            "activist": ResourceRates(mccc=-0.000340, fuel=-0.006000, gas=-0.002100),
            "chain": ResourceRates(mccc=0.000238, fuel=0.004200, gas=0.001470)
        },
        "boost": {
            "creator": ResourceRates(mccc=0.000451, fuel=0.005375, gas=0.001806),
            "activist": ResourceRates(mccc=-0.001050, fuel=-0.012500, gas=-0.004200),
            "chain": ResourceRates(mccc=0.000735, fuel=0.008750, gas=0.002940)
        },
        "tip": {
            "creator": ResourceRates(mccc=0.001419, fuel=0.009460, gas=0.004085),
            "activist": ResourceRates(mccc=-0.003300, fuel=-0.022000, gas=-0.009500),
            "chain": ResourceRates(mccc=0.002310, fuel=0.015400, gas=0.006650)
        }
    }

    # -----------------------------
    # Core computation engine
    # -----------------------------

    @staticmethod
    def _scale(rate: ResourceRates, multiplier: float) -> Dict[str, float]:
        """Scale resource rates by a multiplier."""
        return {
            "mccc": rate.mccc * multiplier,
            "fuel": rate.fuel * multiplier,
            "gas": rate.gas * multiplier,
        }

    @staticmethod
    def _to_dict(rate: ResourceRates) -> Dict[str, float]:
        """Convert ResourceRates to dictionary."""
        return {
            "mccc": rate.mccc,
            "fuel": rate.fuel,
            "gas": rate.gas,
        }

    # -----------------------------
    # Public API - Playtime
    # -----------------------------

    @classmethod
    def listener_delta(cls, seconds: float) -> Dict[str, float]:
        """Calculate listener (activist) delta for playtime."""
        return cls._scale(cls.LISTENER, seconds)

    @classmethod
    def creator_delta(cls, seconds: float) -> Dict[str, float]:
        """Calculate creator delta for playtime."""
        return cls._scale(cls.CREATOR, seconds)

    @classmethod
    def chain_delta(cls, seconds: float) -> Dict[str, float]:
        """Calculate chain delta for playtime."""
        return cls._scale(cls.CHAIN, seconds)

    @classmethod
    def session_listener_delta(cls, seconds: float) -> Dict[str, float]:
        """Calculate listener delta for session playtime."""
        return cls._scale(cls.SESSION_LISTENER, seconds)

    @classmethod
    def session_creator_delta(cls, seconds: float) -> Dict[str, float]:
        """Calculate creator delta for session playtime."""
        return cls._scale(cls.SESSION_CREATOR, seconds)

    @classmethod
    def session_chain_delta(cls, seconds: float) -> Dict[str, float]:
        """Calculate chain delta for session playtime."""
        return cls._scale(cls.SESSION_CHAIN, seconds)

    # -----------------------------
    # Public API - Interactions
    # -----------------------------

    @classmethod
    def interaction_delta(cls, interaction_type: str, role: str = "activist", category: str = "track_interactions") -> Dict[str, float]:
        """
        Get delta for a specific interaction type and role.
        
        Args:
            interaction_type: Type of interaction (like, boost, follow, etc.)
            role: Role (activist, creator, chain)
            category: Category to search in ('track_interactions' or 'sia_interactions')
        
        Returns:
            Dictionary with mccc, fuel, gas deltas
        """
        # Check based on specified category
        if category == "sia_interactions" and interaction_type in cls.SIA_INTERACTIONS:
            interaction_data = cls.SIA_INTERACTIONS[interaction_type]
            if role in interaction_data:
                return cls._to_dict(interaction_data[role])
        
        # Check regular interactions (default)
        if interaction_type in cls.INTERACTIONS:
            interaction_data = cls.INTERACTIONS[interaction_type]
            if role in interaction_data:
                return cls._to_dict(interaction_data[role])
        
        # Check SIA interactions as fallback
        if interaction_type in cls.SIA_INTERACTIONS:
            interaction_data = cls.SIA_INTERACTIONS[interaction_type]
            if role in interaction_data:
                return cls._to_dict(interaction_data[role])
        
        # Default to zero if not found
        return {"mccc": 0.0, "fuel": 0.0, "gas": 0.0}

    @classmethod
    def compute_interaction_flow(cls, interaction_type: str, category: str = "track_interactions") -> Dict[str, Dict[str, float]]:
        """
        Compute full economic flow for an interaction.
        
        Args:
            interaction_type: Type of interaction
            category: Category ('track_interactions' or 'sia_interactions')
        
        Returns:
            Dictionary with activist, creator, chain deltas and net totals
        """
        activist = cls.interaction_delta(interaction_type, "activist", category)
        creator = cls.interaction_delta(interaction_type, "creator", category)
        chain = cls.interaction_delta(interaction_type, "chain", category)

        return {
            "activist": activist,
            "creator": creator,
            "chain": chain,
            "net": {
                "mccc": activist["mccc"] + creator["mccc"] + chain["mccc"],
                "fuel": activist["fuel"] + creator["fuel"] + chain["fuel"],
                "gas": activist["gas"] + creator["gas"] + chain["gas"],
            }
        }

    # -----------------------------
    # Combined transaction model
    # -----------------------------

    @classmethod
    def compute_full_flow(cls, seconds: float) -> Dict[str, Dict[str, float]]:
        """
        Returns full economic breakdown for a single interaction window.
        """

        listener = cls.listener_delta(seconds)
        creator = cls.creator_delta(seconds)
        chain = cls.chain_delta(seconds)

        return {
            "listener": listener,
            "creator": creator,
            "chain": chain,
            "net": {
                "mccc": listener["mccc"] + creator["mccc"] + chain["mccc"],
                "fuel": listener["fuel"] + creator["fuel"] + chain["fuel"],
                "gas": listener["gas"] + creator["gas"] + chain["gas"],
            }
        }

    # -----------------------------
    # Blockchain aggregation helper
    # -----------------------------

    @classmethod
    def aggregate_daily(cls, seconds: float, weight: float = 1.0) -> Dict[str, float]:
        """
        Used by 13-day blockchain system.
        weight = engagement multiplier (likes, boosts, etc.)
        """

        flow = cls.compute_full_flow(seconds)

        return {
            "mccc": flow["net"]["mccc"] * weight,
            "fuel": flow["net"]["fuel"] * weight,
            "gas": flow["net"]["gas"] * weight,
        }

    # -----------------------------
    # Burn-specific logic
    # -----------------------------

    @staticmethod
    def burn_pressure(mccc: float, fuel: float, gas: float) -> float:
        """
        Abstract metric for blockchain visualization.
        Higher = more economic instability / burn activity.
        """

        return abs(mccc) + abs(fuel) + abs(gas)

    @staticmethod
    def burn_intensity(mccc: float, fuel: float, gas: float) -> Dict[str, float]:
        """
        Calculate burn intensity metrics for visualization.
        """
        total = abs(mccc) + abs(fuel) + abs(gas)
        
        if total == 0:
            return {"intensity": 0.0, "entropy": 0.0, "pressure": 0.0}
        
        # Normalize contributions
        mccc_ratio = abs(mccc) / total
        fuel_ratio = abs(fuel) / total
        gas_ratio = abs(gas) / total
        
        # Calculate entropy (measure of distribution evenness)
        entropy = 0.0
        for ratio in [mccc_ratio, fuel_ratio, gas_ratio]:
            if ratio > 0:
                entropy -= ratio * math.log2(ratio)
        
        return {
            "intensity": total,
            "entropy": entropy,
            "pressure": total * (1 + entropy),  # Higher entropy = more complex burn
            "distribution": {
                "mccc": mccc_ratio,
                "fuel": fuel_ratio,
                "gas": gas_ratio
            }
        }

    # -----------------------------
    # Utility methods
    # -----------------------------

    @classmethod
    def get_all_interaction_types(cls) -> Dict[str, list]:
        """Get all available interaction types by category."""
        return {
            "track_interactions": list(cls.INTERACTIONS.keys()),
            "sia_interactions": list(cls.SIA_INTERACTIONS.keys())
        }

    @classmethod
    def validate_conservation(cls, flow: Dict[str, Dict[str, float]]) -> bool:
        """
        Validate economic conservation law (net should be close to zero).
        """
        net = flow.get("net", {})
        tolerance = 1e-10
        
        return (
            abs(net.get("mccc", 0)) < tolerance and
            abs(net.get("fuel", 0)) < tolerance and
            abs(net.get("gas", 0)) < tolerance
        )

    @classmethod
    def format_for_display(cls, deltas: Dict[str, float]) -> Dict[str, str]:
        """Format deltas for UI display with proper signs and formatting."""
        formatted = {}
        for resource, value in deltas.items():
            if value >= 0:
                formatted[resource] = f"+{value:.8f}"
            else:
                formatted[resource] = f"{value:.8f}"
        return formatted
