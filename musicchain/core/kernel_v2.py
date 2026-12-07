"""
MusicChain Economic Kernel v2.0 - Production Grade
Rule-driven economic tensor engine - pure computation, no business logic.
"""

from decimal import Decimal
from typing import Dict, List, Any, Optional, Union
import json
import yaml


class MusicChainKernelV2:
    """
    Production-grade economic tensor engine.
    
    This is a pure computation engine that:
    - Takes events as input
    - Applies rule-driven transformations  
    - Returns deterministic state deltas
    
    Formal model: E × R × T → ΔS
    Where: E=event, R=role mode, T=token weights, ΔS=state delta
    """
    
    def __init__(self, weights: Optional[Dict[str, Any]] = None, rules: Optional[Dict[str, Any]] = None):
        """
        Initialize kernel with weights and rules.
        
        Args:
            weights: Token weight tensors
            rules: Economic behavior rules
        """
        self.W = weights or self._load_weights()
        self.rules = rules or self._load_rules()
    
    def _load_weights(self) -> Dict[str, Any]:
        """Load weight tensors - can be from file or defaults."""
        return {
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
            
            "track_interactions": {
                "like": {"mccc": 0.00023, "fuel": 0, "gas": 0, "itc": 0},
                "boost": {"mccc": 0.00023, "fuel": 0, "gas": 0, "itc": 0},
                "follow": {"mccc": 0.025, "fuel": 0, "gas": 0, "itc": 0},
                "download": {"mccc": 0.231, "fuel": 0, "gas": 0, "itc": 0},
                "comment": {"mccc": 0.00023, "fuel": 0, "gas": 0, "itc": 0},
            },
            
            "track_playtime": {
                "listener": {"mccc": 0.0000003521316, "fuel": 0, "gas": 0, "itc": 0},
                "creator": {"mccc": 0.00000000361, "fuel": 0, "gas": 0, "itc": 0},
                "chain": {"mccc": 0.00000000301, "fuel": 0, "gas": 0, "itc": 0},
            },
            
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
            
            "advertising": {
                "base_rates": {"mccc": 0.0, "fuel": 0.0, "gas": 0.0, "itc": 0.0},
                "burn_rate": 0.18,
            },
        }
    
    def _load_rules(self) -> Dict[str, Any]:
        """Load economic behavior rules."""
        return {
            "profile_interactions": {
                "mode": "mirror",  # viewer + creator get same rewards
                "category": "profile_interactions"
            },
            
            "track_interactions": {
                "mode": "creator",  # only creator gets rewards
                "category": "track_interactions"
            },
            
            "track_playtime": {
                "mode": "triad",  # viewer/creator/chain get rewards
                "category": "track_playtime"
            },
            
            "sia_interactions": {
                "mode": "triad",  # viewer/host/chain get rewards
                "category": "sia_interactions"
            },
            
            "advertising": {
                "mode": "viewer",  # only viewer gets rewards
                "category": "advertising"
            },
        }
    
    def compute_delta(self, event_type: str, count: int = 1, category: str = None, **kwargs) -> Dict[str, Dict[str, Decimal]]:
        """
        Universal delta computation - SINGLE FUNCTION FOR ALL ECONOMICS.
        
        Args:
            event_type: Type of event (e.g., 'like', 'stalk', 'love')
            count: Number of events
            category: Optional category override
            **kwargs: Additional context (for complex events like advertising)
            
        Returns:
            State delta dictionary
        """
        # Resolve weights and mode
        weights = self._resolve_weights(event_type, category)
        mode = self._resolve_mode(category)
        
        # Initialize empty state
        delta = self._init_state()
        
        # Apply mode-based distribution
        if mode == "mirror":
            self._apply_mirror_mode(delta, weights, count)
        elif mode == "creator":
            self._apply_creator_mode(delta, weights, count)
        elif mode == "triad":
            self._apply_triad_mode(delta, weights, count)
        elif mode == "viewer":
            self._apply_viewer_mode(delta, weights, count, **kwargs)
        else:
            # Default to creator mode
            self._apply_creator_mode(delta, weights, count)
        
        return delta
    
    def _resolve_weights(self, event_type: str, category: str = None) -> Dict[str, Any]:
        """
        Resolve weights for event type.
        Searches through all weight groups to find the event.
        """
        # If category specified, look there first
        if category and category in self.W:
            if event_type in self.W[category]:
                return self.W[category][event_type]
        
        # Search all categories
        for group_name, group_weights in self.W.items():
            if event_type in group_weights:
                return group_weights[event_type]
        
        return {}
    
    def _resolve_mode(self, category: str = None) -> str:
        """Resolve economic mode for category."""
        if not category:
            return "creator"  # default mode
        
        return self.rules.get(category, {}).get("mode", "creator")
    
    def _init_state(self) -> Dict[str, Dict[str, Decimal]]:
        """Initialize empty state delta."""
        return {
            "viewer": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
            "creator": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
            "chain": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
        }
    
    def _apply_mirror_mode(self, delta: Dict, weights: Dict, count: int):
        """Apply mirror mode - viewer and creator get same rewards."""
        for token, value in weights.items():
            decimal_value = Decimal(str(value)) * Decimal(count)
            delta["viewer"][token] += decimal_value
            delta["creator"][token] += decimal_value
    
    def _apply_creator_mode(self, delta: Dict, weights: Dict, count: int):
        """Apply creator mode - only creator gets rewards."""
        for token, value in weights.items():
            decimal_value = Decimal(str(value)) * Decimal(count)
            delta["creator"][token] += decimal_value
    
    def _apply_triad_mode(self, delta: Dict, weights: Dict, count: int):
        """Apply triad mode - viewer/creator/chain get different rewards."""
        for role, role_weights in weights.items():
            if role in delta:
                for token, value in role_weights.items():
                    decimal_value = Decimal(str(value)) * Decimal(count)
                    delta[role][token] += decimal_value
    
    def _apply_viewer_mode(self, delta: Dict, weights: Dict, count: int, **kwargs):
        """Apply viewer mode - only viewer gets rewards (for advertising)."""
        # Handle advertising special case
        if 'burn_rate' in weights:
            self._apply_advertising_economics(delta, weights, count, **kwargs)
        else:
            # Simple viewer mode
            for token, value in weights.items():
                decimal_value = Decimal(str(value)) * Decimal(count)
                delta["viewer"][token] += decimal_value
    
    def _apply_advertising_economics(self, delta: Dict, weights: Dict, count: int, **kwargs):
        """Handle complex advertising economics."""
        seconds_viewed = kwargs.get('seconds_viewed', 1)
        campaign_rates = kwargs.get('campaign_rates', {})
        multipliers = kwargs.get('multipliers', {})
        burn_rate = Decimal(str(weights.get('burn_rate', 0.18)))
        
        # Calculate base rewards
        for token in ['mccc', 'fuel', 'gas']:
            base_rate = Decimal(str(campaign_rates.get(token, 0))) * Decimal(seconds_viewed)
            multiplier = Decimal(str(multipliers.get(f"{token}_gain", 1.0)))
            gross_reward = base_rate * multiplier
            net_reward = gross_reward * (1 - burn_rate)
            
            delta["viewer"][token] += net_reward
    
    def aggregate_deltas(self, deltas: List[Dict[str, Dict[str, Decimal]]]) -> Dict[str, Dict[str, Decimal]]:
        """Aggregate multiple deltas into single state."""
        aggregated = self._init_state()
        
        for delta in deltas:
            for role in aggregated:
                for token in aggregated[role]:
                    aggregated[role][token] += delta[role][token]
        
        return aggregated
    
    def get_reward_constants(self, category: str) -> Dict[str, Any]:
        """Get reward constants for category."""
        return self.W.get(category, {})
    
    def get_rules(self) -> Dict[str, Any]:
        """Get economic rules."""
        return self.rules
    
    def load_from_file(self, weights_file: str = None, rules_file: str = None):
        """Load weights and rules from external files."""
        if weights_file:
            with open(weights_file, 'r') as f:
                if weights_file.endswith('.json'):
                    self.W = json.load(f)
                elif weights_file.endswith('.yaml') or weights_file.endswith('.yml'):
                    self.W = yaml.safe_load(f)
        
        if rules_file:
            with open(rules_file, 'r') as f:
                if rules_file.endswith('.json'):
                    self.rules = json.load(f)
                elif rules_file.endswith('.yaml') or rules_file.endswith('.yml'):
                    self.rules = yaml.safe_load(f)
    
    def save_to_file(self, weights_file: str = None, rules_file: str = None):
        """Save weights and rules to external files."""
        if weights_file:
            with open(weights_file, 'w') as f:
                if weights_file.endswith('.json'):
                    json.dump(self.W, f, indent=2)
                elif weights_file.endswith('.yaml') or weights_file.endswith('.yml'):
                    yaml.dump(self.W, f, default_flow_style=False)
        
        if rules_file:
            with open(rules_file, 'w') as f:
                if rules_file.endswith('.json'):
                    json.dump(self.rules, f, indent=2)
                elif rules_file.endswith('.yaml') or rules_file.endswith('.yml'):
                    yaml.dump(self.rules, f, default_flow_style=False)


# Backward compatibility alias
MusicChainKernel = MusicChainKernelV2
