"""
MusicChain Economic Kernel v2.0 - Real Production Values with Tiered Membership
Rule-driven economic tensor engine with correct role mappings and tiered membership system.
"""

from decimal import Decimal
from typing import Dict, Any, Optional, List
from datetime import datetime
import json
import yaml


class MusicChainKernelV2RealWithTiers:
    """
    Production-grade economic tensor engine with real values and tiered membership.
    
    Features:
    - Real economic values from app.py
    - Correct role mappings (activist/creator/chain)
    - Tiered membership system with multipliers
    - Rule-driven economic behavior
    """
    
    def __init__(self, weights: Optional[Dict[str, Any]] = None, rules: Optional[Dict[str, Any]] = None):
        """
        Initialize kernel with real weights, rules, and tier system.
        """
        self.W = weights or self._load_real_weights()
        self.rules = rules or self._load_real_rules()
        self.burn_config = self._load_burn_config()
        self.tier_multipliers = self._load_tier_multipliers()
        self.tier_order = ["Iron", "Bronze", "Silver", "Gold", "Platinum", "Emerald", "Diamond", "Saphir", "Pearl"]
        self.tier_alias_map = self._load_tier_alias_map()
    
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
                    "creator": {"mccc": 0.231, "fuel": 0.00120, "gas": -0.00280, "itc": 0},
                    "activist": {"mccc": -0.231, "fuel": -0.00350, "gas": 0.00120, "itc": 0},
                    "chain": {"mccc": 0.076, "fuel": 0.0166, "gas": 0.0166, "itc": 0}
                },
                "comment": {
                    "creator": {"mccc": 0.00016, "fuel": 0.00370, "gas": -0.00030, "itc": 0},
                    "activist": {"mccc": 0.00023, "fuel": -0.00100, "gas": -0.00130, "itc": 0},
                    "chain": {"mccc": 0.000466, "fuel": 0.0012, "gas": 0.0012, "itc": 0}
                }
            },
            
            "track_playtime": {
                "creator": {"mccc": 0.00000000361, "fuel": 0.0000000045313, "gas": -0.0000000131, "itc": 0},
                "activist": {"mccc": 0.0000003521316, "fuel": -0.0000007, "gas": 0.0000003, "itc": 0},
                "chain": {"mccc": 0.00000000301, "fuel": 0.0000000274, "gas": 0.0000000381, "itc": 0}
            },
            
            "sia_interactions": {
                "love": {
                    "creator": {"mccc": 0.000146, "fuel": 0.002580, "gas": 0.000903, "itc": 0},
                    "activist": {"mccc": -0.000340, "fuel": -0.006000, "gas": -0.002100, "itc": 0},
                    "chain": {"mccc": 0.000238, "fuel": 0.004200, "gas": 0.001470, "itc": 0}
                },
                "boost": {
                    "creator": {"mccc": 0.000451, "fuel": 0.005375, "gas": 0.001806, "itc": 0},
                    "activist": {"mccc": -0.001050, "fuel": -0.012500, "gas": -0.004200, "itc": 0},
                    "chain": {"mccc": 0.000735, "fuel": 0.008750, "gas": 0.002940, "itc": 0}
                },
                "tip": {
                    "creator": {"mccc": 0.001419, "fuel": 0.009460, "gas": 0.004085, "itc": 0},
                    "activist": {"mccc": -0.003300, "fuel": -0.022000, "gas": -0.009500, "itc": 0},
                    "chain": {"mccc": 0.002310, "fuel": 0.015400, "gas": 0.006650, "itc": 0}
                }
            },
            
            "aia_exchange": {
                "viewer": {
                    "creator": {"mccc": 0.00000000361, "fuel": 0.0000000045313, "gas": -0.0000000131, "itc": 0},
                    "activist": {"mccc": 0.0000003521316, "fuel": -0.0000007, "gas": 0.0000003, "itc": 0},
                    "chain": {"mccc": 0.00000000301, "fuel": 0.0000000274, "gas": 0.0000000381, "itc": 0}
                },
                "creator": {
                    "creator": {"mccc": 0.00000000361, "fuel": 0.0000000045313, "gas": -0.0000000131, "itc": 0},
                    "activist": {"mccc": 0.0000003521316, "fuel": -0.0000007, "gas": 0.0000003, "itc": 0},
                    "chain": {"mccc": 0.00000000301, "fuel": 0.0000000274, "gas": 0.0000000381, "itc": 0}
                }
            },
            "session-playtime": {
                "creator": {"mccc": 0.00000000451, "fuel": 0.0000000058313, "gas": -0.0000000151, "itc": 0},
                "activist": {"mccc": 0.0000004521316, "fuel": -0.0000009, "gas": 0.0000004, "itc": 0},
                "chain": {"mccc": 0.00000000401, "fuel": 0.0000000374, "gas": 0.0000000481, "itc": 0}
            },
            "campaign_playtime": {
                "creator": {"mccc": 0.00000000361, "fuel": 0.0000000045313, "gas": -0.0000000131, "itc": 0},
                "activist": {"mccc": 0.0000003521316, "fuel": -0.0000007, "gas": 0.0000003, "itc": 0},
                "chain": {"mccc": 0.00000000301, "fuel": 0.0000000274, "gas": 0.0000000381, "itc": 0}
            },
            "advertising": {
                "base_rates": {"mccc": 0.0, "fuel": 0.0, "gas": 0.0, "itc": 0.0},
                "burn_rate": 0.18
            },
        }
    
    def _load_burn_config(self) -> Dict[str, Any]:
        """Load hierarchical burn configuration for economic policy system."""
        return {
            "default": 0.18,
            "categories": {
                # PIA, TIA & Ad-InterActions: 18% burn rate
                "profile_interactions": 0.18,
                "track_interactions": 0.18,
                "advertising": 0.18,
                "aia_exchange": 0.18,
                
                # Sessions/Stream & SIA's: 13% burn rate
                "sia_interactions": 0.13,
                "session-playtime": 0.13,
                "campaign_playtime": 0.13,
                "stream_playtime": 0.13,
                
                # Track playtime: 18% burn rate (from app.py)
                "track_playtime": 0.18,
            },
            "events": {
                # Event-specific overrides (can be added later)
                "like": 0.18,
                "boost": 0.18,
                "follow": 0.18,
                "download": 0.18,
                "comment": 0.18,
                "love": 0.13,
                "sia_boost": 0.13,
                "tip": 0.13,
            },
            "metadata": {
                "version": "1.0",
                "last_updated": "2026-05-04",
                "governance": "admin_controlled"
            }
        }
    
    def _load_real_rules(self) -> Dict[str, Any]:
        """Load real economic behavior rules."""
        return {
            "profile_interactions": {
                "mode": "mirror",  # activist + creator get same rewards (sender/receiver)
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
            
            "aia_exchange": {
                "mode": "triad",  # viewer/creator/chain get different rewards
                "category": "aia_exchange"
            },
            "campaign_playtime": {
                "mode": "triad",  # activist/creator/chain get different rewards
                "category": "campaign_playtime"
            },
            
            "session-playtime": {
                "mode": "triad",  # activist/creator/chain get different rewards
                "category": "session-playtime"
            },
            
            "advertising": {
                "mode": "triad",  # activist/creator/chain get different rewards (same as track playtime)
                "category": "advertising"
            },
        }
    
    def _load_tier_multipliers(self) -> Dict[str, tuple]:
        """Load tier multipliers from app.py."""
        return {
            "Iron":      (1.0,  1.0,  1.0,  1.0,  1.0),
            "Bronze":    (1.3,  1.5,  1.5,  1.3,  2.5),
            "Silver":    (1.7,  2.0,  2.0,  1.7,  3.75),
            "Gold":      (2.5,  3.0,  3.0,  2.5,  5.1),
            "Platinum":  (3.1,  3.5,  3.5,  3.1,  7.3),
            "Emerald":   (3.9,  4.0,  4.0,  3.9, 10.3),
            "Diamond":   (4.5,  5.0,  5.0,  4.5, 14.3),
            "Saphir":    (5.2,  5.5,  5.5,  5.2, 19.3),
            "Pearl":     (6.1,  6.5,  6.5,  6.3, 25.0),
        }
    
    def _load_tier_alias_map(self) -> Dict[str, str]:
        """Load tier alias mappings from app.py."""
        return {
            "platin": "Platinum",
            "platinium": "Platinum",
            "gold+": "Gold",
            "sapphire": "Saphir",
            "saphire": "Saphir",
            "emerald+": "Emerald",
            "diamond": "Diamond",
            "pearl": "Pearl",
        }
    
    def normalize_tier_name(self, tier: str) -> str:
        """Normalize tier name using alias mapping."""
        if not tier:
            return "Iron"
        
        raw = str(tier).strip()
        lookup = self.tier_alias_map.get(raw.lower(), raw)
        normalized = lookup.title()
        return normalized if normalized in self.tier_multipliers else "Iron"
    
    def get_tier_multipliers(self, user_tier: str = None) -> Dict[str, float]:
        """
        Get tier multipliers for a user.
        
        Args:
            user_tier: User's tier (if None, returns Iron multipliers)
            
        Returns:
            Dictionary with multiplier values
        """
        tier = self.normalize_tier_name(user_tier) if user_tier else "Iron"
        mccc_mult, pia_mult, tia_mult, fuel_mult, gas_mult = self.tier_multipliers.get(tier, self.tier_multipliers["Iron"])
        
        fuel_cost_discount = {
            "Iron": 1.00, "Bronze": 0.96, "Silver": 0.92, "Gold": 0.88,
            "Platinum": 0.84, "Emerald": 0.80, "Diamond": 0.76,
            "Saphir": 0.72, "Pearl": 0.68,
        }
        gas_cost_discount = {
            "Iron": 1.00, "Bronze": 0.97, "Silver": 0.94, "Gold": 0.90,
            "Platinum": 0.86, "Emerald": 0.82, "Diamond": 0.78,
            "Saphir": 0.74, "Pearl": 0.70,
        }
        
        return {
            "mccc_gain": mccc_mult,
            "fuel_gain": fuel_mult,
            "fuel_cost": fuel_cost_discount.get(tier, 1.0),
            "gas_gain": gas_mult,
            "gas_cost": gas_cost_discount.get(tier, 1.0),
            "itc_gain": 1.0,  # ITC doesn't have tier multipliers
            "itc_cost": 1.0,  # ITC doesn't have cost multipliers
        }
    
    def apply_mult(self, value: float, gain_mult: float, cost_mult: float) -> float:
        """Apply multiplier to value, using gain_mult for positive values, cost_mult for negative."""
        if value >= 0:
            return value * gain_mult
        else:
            return value * cost_mult
    
    def compute_delta(self, event_type: str, count: int = 1, category: str = None,
                    activist_tier: str = None, creator_tier: str = None, **kwargs) -> Dict[str, Dict[str, Decimal]]:
        """
        Universal delta computation with real values and tier multipliers.
        
        Args:
            event_type: Type of event (e.g., 'like', 'stalk', 'love', 'playtime')
            count: Number of events
            category: Optional category override
            activist_tier: Tier of the activist (listener/viewer)
            creator_tier: Tier of the creator (track owner/session host)
            **kwargs: Additional context
            
        Returns:
            State delta dictionary with activist/creator/chain roles and tier-adjusted values
        """
        # Resolve weights and mode
        weights = self._resolve_weights(event_type, category)
        mode = self._resolve_mode(category)
        
        # Resolve burn rate for this interaction
        burn_rate = self.resolve_burn_rate(category=category, event=event_type)
        
        # Get tier multipliers
        activist_mults = self.get_tier_multipliers(activist_tier)
        creator_mults = self.get_tier_multipliers(creator_tier)
        
        # Initialize empty state with correct role names
        delta = {
            "activist": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
            "creator": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
            "chain": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0"), "itc": Decimal("0")},
        }
        
        # Apply mode-based distribution with tier multipliers
        if mode == "mirror":
            self._apply_mirror_mode_with_tiers(delta, weights, count, activist_mults, creator_mults)
        elif mode == "triad":
            self._apply_triad_mode_with_tiers(delta, weights, count, activist_mults, creator_mults)
        elif mode == "activist":
            self._apply_activist_mode_with_tiers(delta, weights, count, activist_mults, **kwargs)
        else:
            # Default to creator mode
            self._apply_creator_mode_with_tiers(delta, weights, count, creator_mults)
        
        # Add meta information for observability and governance
        delta["meta"] = {
            "burn_rate": float(burn_rate),
            "category": category,
            "event": event_type,
            "mode": mode,
            "config_version": self.burn_config.get("metadata", {}).get("version", "1.0"),
            "timestamp": str(datetime.utcnow())
        }
        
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
    
    def _apply_mirror_mode_with_tiers(self, delta: Dict, weights: Dict, count: int, 
                                    activist_mults: Dict, creator_mults: Dict):
        """Apply mirror mode with tier multipliers - activist and creator get same base rewards but different tiers."""
        # Handle PIA structure: weights contains role-specific weights
        if isinstance(weights, dict) and any(role in weights for role in ["activist", "creator", "chain"]):
            # Use activist weights as base for mirror mode
            base_weights = weights.get("activist", weights.get("creator", {}))
        else:
            # Use direct weights
            base_weights = weights
        
        for token, value in base_weights.items():
            # Apply activist's tier multipliers
            activist_value = Decimal(str(value)) * Decimal(count)
            # Apply mccc gain multiplier (no cost multiplier for mccc)
            if token == 'mccc':
                decimal_value = Decimal(str(activist_value)) * Decimal(str(activist_mults["mccc_gain"]))
            else:
                decimal_value = Decimal(str(self.apply_mult(
                    float(activist_value),
                    activist_mults[f"{token}_gain"],
                    activist_mults[f"{token}_cost"]
                )))
            delta["activist"][token] += decimal_value
            
            # Apply creator's tier multipliers (same base value)
            creator_value = Decimal(str(value)) * Decimal(count)
            if token == 'mccc':
                decimal_value = Decimal(str(creator_value)) * Decimal(str(creator_mults["mccc_gain"]))
            else:
                decimal_value = Decimal(str(self.apply_mult(
                    float(creator_value),
                    creator_mults[f"{token}_gain"],
                    creator_mults[f"{token}_cost"]
                )))
            delta["creator"][token] += decimal_value
    
    def _apply_triad_mode_with_tiers(self, delta: Dict, weights: Dict, count: int,
                                   activist_mults: Dict, creator_mults: Dict):
        """Apply triad mode with tier multipliers - activist/creator/chain get different rewards with tiers."""
        for role, role_weights in weights.items():
            if role in delta:
                # Use appropriate tier multipliers
                if role == "activist":
                    mults = activist_mults
                elif role == "creator":
                    mults = creator_mults
                else:  # chain - no tier multipliers
                    mults = {"mccc_gain": 1.0, "fuel_gain": 1.0, "gas_gain": 1.0, "fuel_cost": 1.0, "gas_cost": 1.0, "itc_gain": 1.0, "itc_cost": 1.0}
                
                for token, value in role_weights.items():
                    decimal_value = Decimal(str(value)) * Decimal(count)
                    # Apply mccc gain multiplier (no cost multiplier for mccc)
                    if token == 'mccc':
                        decimal_value = Decimal(str(decimal_value)) * Decimal(str(mults["mccc_gain"]))
                    else:
                        decimal_value = Decimal(str(self.apply_mult(
                            float(decimal_value),
                            mults[f"{token}_gain"],
                            mults[f"{token}_cost"]
                        )))
                    delta[role][token] += decimal_value
    
    def _apply_activist_mode_with_tiers(self, delta: Dict, weights: Dict, count: int,
                                      activist_mults: Dict, **kwargs):
        """Apply activist mode with tier multipliers - only activist gets rewards."""
        # Handle advertising special case
        if 'burn_rate' in weights:
            self._apply_advertising_economics_with_tiers(delta, weights, count, activist_mults, **kwargs)
        else:
            # Simple activist mode with tier multipliers
            for token, value in weights.items():
                decimal_value = Decimal(str(value)) * Decimal(count)
                # Apply mccc gain multiplier (no cost multiplier for mccc)
                if token == 'mccc':
                    decimal_value = Decimal(str(decimal_value)) * Decimal(str(activist_mults["mccc_gain"]))
                else:
                    decimal_value = Decimal(str(self.apply_mult(
                        float(decimal_value),
                        activist_mults[f"{token}_gain"],
                        activist_mults[f"{token}_cost"]
                    )))
                delta["activist"][token] += decimal_value
    
    def _apply_creator_mode_with_tiers(self, delta: Dict, weights: Dict, count: int,
                                      creator_mults: Dict):
        """Apply creator mode with tier multipliers - only creator gets rewards."""
        for token, value in weights.items():
            decimal_value = Decimal(str(value)) * Decimal(count)
            # Apply mccc gain multiplier (no cost multiplier for mccc)
            if token == 'mccc':
                decimal_value = Decimal(str(decimal_value)) * Decimal(str(creator_mults["mccc_gain"]))
            else:
                decimal_value = Decimal(str(self.apply_mult(
                    float(decimal_value),
                    creator_mults[f"{token}_gain"],
                    creator_mults[f"{token}_cost"]
                )))
            delta["creator"][token] += decimal_value
    
    def _apply_advertising_economics_with_tiers(self, delta: Dict, weights: Dict, count: int,
                                              activist_mults: Dict, **kwargs):
        """Handle complex advertising economics with tier multipliers."""
        seconds_viewed = kwargs.get('seconds_viewed', 1)
        campaign_rates = kwargs.get('campaign_rates', {})
        burn_rate = Decimal(str(weights.get('burn_rate', 0.18)))
        
        # Calculate base rewards
        for token in ['mccc', 'fuel', 'gas']:
            base_rate = Decimal(str(campaign_rates.get(token, 0))) * Decimal(seconds_viewed)
            multiplier = Decimal(str(activist_mults.get(f"{token}_gain", 1.0)))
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
    
    def resolve_burn_rate(self, category: str = None, event: str = None) -> Decimal:
        """
        Resolve burn rate using hierarchical configuration.
        
        Priority: event > category > default
        
        Args:
            category: Interaction category (e.g., 'track_interactions')
            event: Specific event type (e.g., 'like')
            
        Returns:
            Burn rate as Decimal
        """
        config = self.burn_config
        
        # Check event-specific override first
        if event and event in config.get("events", {}):
            return Decimal(str(config["events"][event]))
        
        # Check category-specific override
        if category and category in config.get("categories", {}):
            return Decimal(str(config["categories"][category]))
        
        # Fall back to default
        return Decimal(str(config.get("default", 0.18)))
    
    def get_burn_config_info(self) -> Dict[str, Any]:
        """Get burn configuration information."""
        return {
            "config": self.burn_config,
            "metadata": self.burn_config.get("metadata", {})
        }
    
    def reload_burn_config(self, new_config: Dict[str, Any]):
        """
        Hot reload burn configuration for live system updates.
        
        Args:
            new_config: New burn configuration dictionary
        """
        self.burn_config = new_config
    
    def get_tier_info(self) -> Dict[str, Any]:
        """Get tier system information."""
        return {
            "multipliers": self.tier_multipliers,
            "order": self.tier_order,
            "alias_map": self.tier_alias_map
        }
    
    def compute_aia_exchange(self, aia_balance: float, role: str = "viewer", 
                         user_tier: str = None) -> Dict[str, Dict[str, Decimal]]:
        """
        Compute AIA exchange with proper weight distributions and burn ratios.
        
        Args:
            aia_balance: Amount of AIA points to exchange
            role: User role ("viewer" or "creator")
            user_tier: User's membership tier
            
        Returns:
            Dictionary with exchange breakdown including burn and net results
        """
        # AIA exchange constants from app.py
        AIA_PER_EXCHANGE = 1000.0
        AIA_SECONDS = 4000.0
        CHAIN_BURN_RATIO = self.resolve_burn_rate(category="aia_exchange")
        
        # Check minimum exchange requirement
        if aia_balance < AIA_PER_EXCHANGE:
            return {
                "error": "Insufficient AIA points",
                "used_aia": 0,
                "net": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0")},
                "burn": {"mccc": Decimal("0"), "fuel": Decimal("0"), "gas": Decimal("0")}
            }
        
        # Calculate exchange volume
        exchanges = int(aia_balance // AIA_PER_EXCHANGE)
        used_aia = exchanges * AIA_PER_EXCHANGE
        total_seconds = exchanges * AIA_SECONDS
        
        # Role-based weight distributions from app.py
        distributions = {
            "viewer": {"mccc": 2/5, "fuel": 2/5, "gas": 1/5},
            "creator": {"mccc": 2/11, "fuel": 3/11, "gas": 6/11}
        }
        weights = distributions.get(role, distributions["viewer"])
        
        # Get base playtime rewards for the role
        role_key = "listener" if role == "viewer" else "creator"
        base_rewards = self.W["track_playtime"]
        
        # Calculate base totals using playtime rates
        base_totals = {}
        for token in ["mccc", "fuel", "gas"]:
            if role == "viewer":
                # Viewers use activist rates
                base_value = base_rewards["activist"][token] if token in base_rewards["activist"] else Decimal("0")
            else:
                # Creators use creator rates
                base_value = base_rewards["creator"][token] if token in base_rewards["creator"] else Decimal("0")
            base_totals[token] = Decimal(str(base_value)) * Decimal(str(total_seconds))
        
        # Apply weight distributions
        weighted_totals = {}
        for token, value in base_totals.items():
            weighted_totals[token] = value * Decimal(str(weights.get(token, 1.0)))
        
        # Apply tier multipliers
        tier_mults = self.get_tier_multipliers(user_tier)
        tiered_totals = {}
        for token, value in weighted_totals.items():
            if token == "mccc":
                tiered_totals[token] = value * Decimal(str(tier_mults["mccc_gain"]))
            elif token == "fuel":
                tiered_totals[token] = Decimal(str(self.apply_mult(
                    float(value), tier_mults["fuel_gain"], tier_mults["fuel_cost"]
                )))
            elif token == "gas":
                tiered_totals[token] = Decimal(str(self.apply_mult(
                    float(value), tier_mults["gas_gain"], tier_mults["gas_cost"]
                )))
        
        # Calculate burn amounts (chain gets 18%)
        burn_amounts = {}
        for token, value in tiered_totals.items():
            burn_amounts[token] = abs(value) * Decimal(str(CHAIN_BURN_RATIO))
        
        # Calculate net results
        net_results = {}
        for token in ["mccc", "fuel", "gas"]:
            if role.lower() == "viewer":
                # Viewers lose burn amount to chain
                net_results[token] = tiered_totals[token] - burn_amounts[token]
            else:
                # Creators keep full rewards
                net_results[token] = tiered_totals[token]
        
        return {
            "used_aia": used_aia,
            "exchanges": exchanges,
            "total_seconds": total_seconds,
            "base": {token: float(value) for token, value in base_totals.items()},
            "tiered": {token: float(value) for token, value in tiered_totals.items()},
            "burn": {token: float(value) for token, value in burn_amounts.items()},
            "net": {token: float(value) for token, value in net_results.items()},
            "weights": weights,
            "burn_ratio": CHAIN_BURN_RATIO
        }
    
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
MusicChainKernel = MusicChainKernelV2RealWithTiers
