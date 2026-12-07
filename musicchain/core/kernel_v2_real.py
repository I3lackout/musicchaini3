"""
MusicChain Economic Kernel v2.0 - Real Production Values
Rule-driven economic tensor engine with correct role mappings (creator/activist/chain).
"""

from decimal import Decimal
from typing import Dict, List, Any, Optional, Union
import json
import yaml


class MusicChainKernelV2Real:
    """
    Production-grade economic tensor engine with real values from app.py.
    
    Uses correct role mappings:
    - activist = listener/viewer (person taking action)
    - creator = track owner/session host (content creator)  
    - chain = MusicChain system (platform rewards)
    """
    
    def __init__(self, weights: Optional[Dict[str, Any]] = None, rules: Optional[Dict[str, Any]] = None):
        """
        Initialize kernel with real weights and rules.
        """
        self.W = weights or self._load_real_weights()
        self.rules = rules or self._load_real_rules()
    
    def _load_real_weights(self) -> Dict[str, Any]:
        """Load real weight tensors from app.py."""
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
                "like": {
                    "creator": {"mccc": 0.00016, "fuel": 0.00620, "gas": 0.00220, "itc": 0},
                    "activist": {"mccc": 0.00023, "fuel": -0.00850, "gas": -0.00380, "itc": 0},
                    "chain": {"mccc": 0.0000466, "fuel": 0.0012, "gas": 0.0012, "itc": 0}
                },
                "boost": {
                    "creator": {"mccc": 0.00016, "fuel": 0.00120, "gas": 0.00220, "itc": 0},
                    "activist": {"mccc": 0.00023, "fuel": -0.00350, "gas": -0.00380, "itc": 0},
                    "chain": {"mccc": 0.000046, "fuel": 0.0012, "gas": 0.0012, "itc": 0}
                },
                "follow": {
                    "creator": {"mccc": 0.025, "fuel": 0.00120, "gas": -0.00280, "itc": 0},
                    "activist": {"mccc": -0.025, "fuel": -0.00350, "gas": 0.00120, "itc": 0},
                    "chain": {"mccc": 0.000466, "fuel": 0.0012, "gas": 0.0012, "itc": 0}
                },
                "download": {
                    "creator": {"mccc": 0.231, "fuel": 0, "gas": 0, "itc": 0},
                    "activist": {"mccc": -0.231, "fuel": 0, "gas": 0, "itc": 0},
                    "chain": {"mccc": 0, "fuel": 0, "gas": 0, "itc": 0}
                },
                "comment": {
                    "creator": {"mccc": 0.00023, "fuel": 0, "gas": 0, "itc": 0},
                    "activist": {"mccc": -0.00023, "fuel": 0, "gas": 0, "itc": 0},
                    "chain": {"mccc": 0, "fuel": 0, "gas": 0, "itc": 0}
                }
            },
            
            "track_playtime": {
                "creator": {"mccc": 0.00000000361, "fuel": 0.0000000045313, "gas": -0.0000000131, "itc": 0},
                "activist": {"mccc": 0.0000003521316, "fuel": -0.0000007, "gas": 0.0000003, "itc": 0},
                "chain": {"mccc": 0.00000000301, "fuel": 0.0000000274, "gas": 0.0000000381, "itc": 0}
            },
            
            "sia_interactions": {
                "love": {
                    "creator": {"mccc": 0.00000000361, "fuel": 0.0000000045313, "gas": -0.0000000131, "itc": 0},
                    "activist": {"mccc": 0.0000003521316, "fuel": -0.0000007, "gas": 0.0000003, "itc": 0},
                    "chain": {"mccc": 0.00000000301, "fuel": 0.0000000274, "gas": 0.0000000381, "itc": 0}
                },
                "boost": {
                    "creator": {"mccc": 0.00000000361, "fuel": 0.0000000045313, "gas": -0.0000000131, "itc": 0},
                    "activist": {"mccc": 0.0000003521316, "fuel": -0.0000007, "gas": 0.0000003, "itc": 0},
                    "chain": {"mccc": 0.00000000301, "fuel": 0.0000000274, "gas": 0.0000000381, "itc": 0}
                },
                "tip": {
                    "creator": {"mccc": 0.00000000361, "fuel": 0.0000000045313, "gas": -0.0000000131, "itc": 0},
                    "activist": {"mccc": 0.0000003521316, "fuel": -0.0000007, "gas": 0.0000003, "itc": 0},
                    "chain": {"mccc": 0.00000000301, "fuel": 0.0000000274, "gas": 0.0000000381, "itc": 0}
                }
            },
            
            "advertising": {
                "base_rates": {"mccc": 0.0, "fuel": 0.0, "gas": 0.0, "itc": 0.0},
                "burn_rate": 0.18
            },
        }
    
    def _load_real_rules(self) -> Dict[str, Any]:
        """Load real economic behavior rules."""
        return {
            "profile_interactions": {
                "mode": "mirror",  # activist + creator get same rewards
                "category": "profile_interactions"
            },
            
            "track_interactions": {
                "mode": "triad",  # activist/creator/chain get different rewards
                "category": "track_interactions"
            },
            
            "track_playtime": {
                "mode": "triad",  # activist/creator/chain get different rewards
                "category": "track_playtime"
            },
            
            "sia_interactions": {
                "mode": "triad",  # activist/creator/chain get different rewards
                "category": "sia_interactions"
            },
            
            "advertising": {
                "mode": "activist",  # only activist gets rewards
                "category": "advertising"
            },
        }
    
    def compute_delta(self, event_type: str, count: int = 1, category: str = None, **kwargs) -> Dict[str, Dict[str, Decimal]]:
        """
        Universal delta computation with real values.
        
        Args:
            event_type: Type of event (e.g., 'like', 'stalk', 'love', 'playtime')
            count: Number of events
            category: Optional category override
            **kwargs: Additional context
            
        Returns:
            State delta dictionary with activist/creator/chain roles
        """
        # Resolve weights and mode
        weights = self._resolve_weights(event_type, category)
        
        mode = self._resolve_mode(category)
        
        # Initialize empty state with correct role names
        delta = {
            "activist": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
            "creator": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
            "chain": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
        }
        
        # Apply mode-based distribution
        if mode == "mirror":
            self._apply_mirror_mode(delta, weights, count)
        elif mode == "triad":
            self._apply_triad_mode(delta, weights, count)
        elif mode == "activist":
            self._apply_activist_mode(delta, weights, count, **kwargs)
        else:
            # Default to creator mode
            self._apply_creator_mode(delta, weights, count)
        
        return delta
    
    def _resolve_weights(self, event_type: str, category: str = None) -> Dict[str, Any]:
        """Resolve weights for event type."""
        # Special handling for playtime - return the category directly
        if category == 'track_playtime' and event_type == 'playtime':
            return self.W[category]
        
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
    
    def _apply_mirror_mode(self, delta: Dict, weights: Dict, count: int):
        """Apply mirror mode - activist and creator get same rewards."""
        for token, value in weights.items():
            decimal_value = Decimal(str(value)) * Decimal(count)
            delta["activist"][token] += decimal_value
            delta["creator"][token] += decimal_value
    
    def _apply_triad_mode(self, delta: Dict, weights: Dict, count: int):
        """Apply triad mode - activist/creator/chain get different rewards."""
        for role, role_weights in weights.items():
            if role in delta:
                for token, value in role_weights.items():
                    decimal_value = Decimal(str(value)) * Decimal(count)
                    delta[role][token] += decimal_value
    
    def _apply_activist_mode(self, delta: Dict, weights: Dict, count: int, **kwargs):
        """Apply activist mode - only activist gets rewards (for advertising)."""
        # Handle advertising special case
        if 'burn_rate' in weights:
            self._apply_advertising_economics(delta, weights, count, **kwargs)
        else:
            # Simple activist mode
            for token, value in weights.items():
                decimal_value = Decimal(str(value)) * Decimal(count)
                delta["activist"][token] += decimal_value
    
    def _apply_creator_mode(self, delta: Dict, weights: Dict, count: int):
        """Apply creator mode - only creator gets rewards."""
        for token, value in weights.items():
            decimal_value = Decimal(str(value)) * Decimal(count)
            delta["creator"][token] += decimal_value
    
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
            
            delta["activist"][token] += net_reward
    
    def aggregate_deltas(self, deltas: List[Dict[str, Dict[str, Decimal]]]) -> Dict[str, Dict[str, Decimal]]:
        """Aggregate multiple deltas into single state."""
        aggregated = {
            "activist": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
            "creator": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
            "chain": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
        }
        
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


# Backward compatibility alias
MusicChainKernel = MusicChainKernelV2Real
