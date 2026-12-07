"""
MusicChain Economic Kernel
The single source of truth for all economic calculations in the MusicChain system.
"""

from decimal import Decimal
from typing import Dict, Any, List, Optional


class MusicChainKernel:
    """
    Core economic engine for MusicChain.
    
    This kernel contains ALL economic logic - weight tensors, delta calculations,
    and state transitions. It is pure logic with no database dependencies.
    """
    
    def __init__(self, weights: Optional[Dict[str, Any]] = None):
        """
        Initialize the kernel with economic weights.
        
        Args:
            weights: Dictionary containing all economic weight tensors
        """
        self.W = weights or self._default_weights()
    
    def _default_weights(self) -> Dict[str, Any]:
        """
        Default weight tensor extracted from current Flask routes.
        This consolidates all the scattered reward constants.
        """
        return {
            # Profile Interaction Rewards (PINTERACTION_REWARDS from stream route)
            "profile_interactions": {
                "stalk": {"mccc": 0.25, "fuel": 0.031, "gas": 0.13, "itc": 0},
                "hugg": {"mccc": 0, "fuel": 0.52, "gas": 1.03, "itc": 0},
                "promote": {"mccc": 0.025, "fuel": 0, "gas": 2.13, "itc": 0},
                "collab_request": {"mccc": 0.0013, "fuel": 2.13, "gas": 0, "itc": 0},
                "inspire": {"mccc": 0.5, "fuel": 1.31, "gas": 0.013, "itc": 0},
                "propose_trade": {"mccc": 0.075, "fuel": 0.075, "gas": 0.075, "itc": 0},
                "favourite": {"mccc": 0.025, "fuel": 1.013, "gas": 1.75, "itc": 0},
                "mentor": {"mccc": 2.13, "fuel": 1, "gas": 1, "itc": 0},
                "send_gift": {"mccc": 1, "fuel": 1, "gas": 1, "itc": 0},
                "remix_request": {"mccc": 0.031, "fuel": 0.025, "gas": 0.876, "itc": 0},
                "mindblown": {"mccc": 1.25, "fuel": 2.31, "gas": 3.1, "itc": 0},
                "peek": {"mccc": 0.049, "fuel": 0.021, "gas": 0.043, "itc": 0},
            },
            
            # Track Playtime Rewards (from track route)
            "track_playtime": {
                "listener": {"mccc": 0.0000003521316, "fuel": 0, "gas": 0, "itc": 0},
                "creator": {"mccc": 0.00000000361, "fuel": 0, "gas": 0, "itc": 0},
                "chain": {"mccc": 0.00000000301, "fuel": 0, "gas": 0, "itc": 0},
            },
            
            # Track Interaction Rewards
            "track_interactions": {
                "like": {"mccc": 0.00023, "fuel": 0, "gas": 0, "itc": 0},
                "boost": {"mccc": 0.00023, "fuel": 0, "gas": 0, "itc": 0},
                "follow": {"mccc": 0.025, "fuel": 0, "gas": 0, "itc": 0},
                "download": {"mccc": 0.231, "fuel": 0, "gas": 0, "itc": 0},
                "comment": {"mccc": 0.00023, "fuel": 0, "gas": 0, "itc": 0},
            },
            
            # SIA (Live Session Interaction) Rewards
            "sia_interactions": {
                "love": {
                    "viewer": {"mccc": 0.0000003521316, "fuel": -0.0000007, "gas": 0.0000003, "itc": 0},
                    "host": {"mccc": 0.00000000361, "fuel": 0.0000000045313, "gas": -0.0000000131, "itc": 0},
                    "chain": {"mccc": 0.00000000301, "fuel": 0, "gas": 0, "itc": 0},
                },
                "boost": {
                    "viewer": {"mccc": 0.0000003521316, "fuel": -0.0000007, "gas": 0.0000003, "itc": 0},
                    "host": {"mccc": 0.00000000361, "fuel": 0.0000000045313, "gas": -0.0000000131, "itc": 0},
                    "chain": {"mccc": 0.00000000301, "fuel": 0, "gas": 0, "itc": 0},
                },
                "tip": {
                    "viewer": {"mccc": 0.0000003521316, "fuel": -0.0000007, "gas": 0.0000003, "itc": 0},
                    "host": {"mccc": 0.00000000361, "fuel": 0.0000000045313, "gas": -0.0000000131, "itc": 0},
                    "chain": {"mccc": 0.00000000301, "fuel": 0, "gas": 0, "itc": 0},
                },
            },
            
            # Advertising Rewards (base rates before multipliers)
            "advertising": {
                "base_rates": {
                    "mccc": 0.0,  # These come from campaign.reward_mccc
                    "fuel": 0.0,  # These come from campaign.reward_fuel  
                    "gas": 0.0,   # These come from campaign.reward_gas
                    "itc": 0.0,
                },
                "burn_rate": 0.18,
            },
        }
    
    def compute_delta(self, event_type: str, count: int = 1, **kwargs) -> Dict[str, Dict[str, Decimal]]:
        """
        Compute economic delta for a given event type.
        
        Args:
            event_type: The type of event (e.g., 'stalk', 'like', 'love')
            count: Number of events (default: 1)
            **kwargs: Additional parameters (duration, campaign_rates, etc.)
            
        Returns:
            Dictionary with deltas for each role (viewer/creator/chain)
        """
        # Initialize empty delta structure
        delta = {
            "viewer": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
            "creator": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
            "chain": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
        }
        
        # Handle different event types
        if event_type in self.W.get("profile_interactions", {}):
            return self._compute_profile_interaction_delta(event_type, count)
        elif event_type in self.W.get("track_interactions", {}):
            return self._compute_track_interaction_delta(event_type, count)
        elif event_type in self.W.get("sia_interactions", {}):
            return self._compute_sia_interaction_delta(event_type, count, **kwargs)
        elif event_type == "playtime":
            return self._compute_playtime_delta(count, **kwargs)
        elif event_type == "advertising":
            return self._compute_advertising_delta(**kwargs)
        
        return delta
    
    def _compute_profile_interaction_delta(self, event_type: str, count: int) -> Dict[str, Dict[str, Decimal]]:
        """Compute delta for profile interactions."""
        weights = self.W["profile_interactions"][event_type]
        
        delta = {
            "viewer": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
            "creator": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
            "chain": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
        }
        
        # Profile interactions reward both viewer and creator equally
        for token, value in weights.items():
            decimal_value = Decimal(str(value)) * Decimal(count)
            delta["viewer"][token] = decimal_value
            delta["creator"][token] = decimal_value
        
        return delta
    
    def _compute_track_interaction_delta(self, event_type: str, count: int) -> Dict[str, Dict[str, Decimal]]:
        """Compute delta for track interactions."""
        weights = self.W["track_interactions"][event_type]
        
        delta = {
            "viewer": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
            "creator": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
            "chain": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
        }
        
        # Track interactions reward creator primarily
        for token, value in weights.items():
            decimal_value = Decimal(str(value)) * Decimal(count)
            delta["creator"][token] = decimal_value
        
        return delta
    
    def _compute_sia_interaction_delta(self, event_type: str, count: int, **kwargs) -> Dict[str, Dict[str, Decimal]]:
        """Compute delta for SIA interactions."""
        weights = self.W["sia_interactions"][event_type]
        
        delta = {
            "viewer": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
            "creator": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
            "chain": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
        }
        
        # SIA interactions have different rewards for viewer, host, and chain
        for role in ["viewer", "creator", "chain"]:
            for token, value in weights[role].items():
                decimal_value = Decimal(str(value)) * Decimal(count)
                delta[role][token] = decimal_value
        
        return delta
    
    def _compute_playtime_delta(self, duration: int, **kwargs) -> Dict[str, Dict[str, Decimal]]:
        """Compute delta for track playtime."""
        weights = self.W["track_playtime"]
        
        delta = {
            "viewer": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
            "creator": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
            "chain": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
        }
        
        # Playtime rewards all three roles
        for role in ["viewer", "creator", "chain"]:
            for token, value in weights[role].items():
                decimal_value = Decimal(str(value)) * Decimal(duration)
                delta[role][token] = decimal_value
        
        return delta
    
    def _compute_advertising_delta(self, **kwargs) -> Dict[str, Dict[str, Decimal]]:
        """Compute delta for advertising views."""
        seconds_viewed = kwargs.get('seconds_viewed', 0)
        campaign_rates = kwargs.get('campaign_rates', {})
        multipliers = kwargs.get('multipliers', {})
        
        delta = {
            "viewer": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
            "creator": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
            "chain": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
        }
        
        # Calculate base rewards
        base_rates = {
            "mccc": Decimal(str(campaign_rates.get("mccc", 0))) * Decimal(seconds_viewed),
            "fuel": Decimal(str(campaign_rates.get("fuel", 0))) * Decimal(seconds_viewed),
            "gas": Decimal(str(campaign_rates.get("gas", 0))) * Decimal(seconds_viewed),
            "itc": Decimal("0"),
        }
        
        # Apply multipliers (simplified - in real implementation would handle tier multipliers)
        for token, base_rate in base_rates.items():
            multiplier = Decimal(str(multipliers.get(f"{token}_gain", 1.0)))
            gross_reward = base_rate * multiplier
            burn_rate = Decimal(str(self.W["advertising"]["burn_rate"]))
            net_reward = gross_reward * (1 - burn_rate)
            
            delta["viewer"][token] = net_reward
        
        return delta
    
    def aggregate_deltas(self, deltas: List[Dict[str, Dict[str, Decimal]]]) -> Dict[str, Dict[str, Decimal]]:
        """
        Aggregate multiple deltas into a single state.
        
        Args:
            deltas: List of delta dictionaries
            
        Returns:
            Aggregated state dictionary
        """
        aggregated = {
            "viewer": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
            "creator": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
            "chain": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
        }
        
        for delta in deltas:
            for role in aggregated:
                for token in aggregated[role]:
                    aggregated[role][token] += delta[role][token]
        
        return aggregated
    
    def get_reward_constants(self, category: str) -> Dict[str, Any]:
        """
        Get reward constants for a specific category.
        
        Args:
            category: Category name (e.g., 'profile_interactions', 'track_playtime')
            
        Returns:
            Dictionary of reward constants
        """
        return self.W.get(category, {})
