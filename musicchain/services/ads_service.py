"""
Advertising Service Layer
Extracts advertising-related economic logic from Flask routes.
"""

from decimal import Decimal
from typing import Dict, List, Any, Optional, Tuple

from musicchain.core.kernel import MusicChainKernel


class AdsService:
    """
    Service layer for advertising-related economic calculations.
    
    This service handles:
    - Ad view rewards and calculations
    - AIA (Ad Interaction Analytics) exchanges
    - Campaign economics
    - Tier multiplier effects
    """
    
    def __init__(self, kernel: MusicChainKernel, db):
        """
        Initialize ads service with kernel and database session.
        
        Args:
            kernel: MusicChainKernel instance for economic calculations
            db: Database session for queries
        """
        self.kernel = kernel
        self.db = db
        self.burn_rate = kernel.get_reward_constants('advertising')['burn_rate']
    
    def compute_ad_view_rewards(self, ad_views: List[Any], user) -> Dict[str, Any]:
        """
        Compute rewards for advertising views.
        
        Args:
            ad_views: List of advertising view records
            user: Current user object
            
        Returns:
            Dictionary with computed rewards and formatted data
        """
        tokens = ("mccc", "fuel", "gas")
        
        ads_totals = {token: 0.0 for token in tokens}
        ads_totals_base = {token: 0.0 for token in tokens}
        ads_totals_delta = {token: 0.0 for token in tokens}
        ads_burn_totals = {token: 0.0 for token in tokens}
        ads_aia_points_total = 0.0
        
        # Get iron tier multipliers for baseline calculation
        iron_mults = self._get_iron_tier_multipliers()
        
        for view in ad_views:
            viewer = self._get_user_by_id(view.user_id)
            campaign = self._get_campaign_by_id(view.campaign_id) if view.campaign_id else None
            
            seconds_viewed = float(view.seconds_viewed or 0.0)
            
            # Get campaign rates
            campaign_rates = {
                "mccc": float(getattr(campaign, "reward_mccc", 0.0) or 0.0),
                "fuel": float(getattr(campaign, "reward_fuel", 0.0) or 0.0),
                "gas": float(getattr(campaign, "reward_gas", 0.0) or 0.0),
            }
            
            # Calculate base rates
            base_rates = {
                "mccc": campaign_rates["mccc"] * seconds_viewed,
                "fuel": campaign_rates["fuel"] * seconds_viewed,
                "gas": campaign_rates["gas"] * seconds_viewed,
                "itc": 0.0,
            }
            
            # Get user multipliers
            viewer_mults = self._get_user_multipliers(viewer)
            
            # Apply tier multipliers
            tiered_gross = {
                token: self._apply_tier_value(base_rates[token], token, viewer_mults)
                for token in tokens
            }
            base_gross = {
                token: self._apply_tier_value(base_rates[token], token, iron_mults)
                for token in tokens
            }
            
            # Calculate burn and net
            actual_burn = {token: tiered_gross[token] * self.burn_rate for token in tokens}
            base_burn = {token: base_gross[token] * self.burn_rate for token in tokens}
            
            # Get stored net rewards from view record
            stored_net = {
                "mccc": float(getattr(view, "reward_mccc", 0.0) or 0.0),
                "fuel": float(getattr(view, "reward_fuel", 0.0) or 0.0),
                "gas":  float(getattr(view, "reward_gas", 0.0) or 0.0),
                "itc":  float(getattr(view, "reward_itc", 0.0) or 0.0),
            }
            
            # Calculate actual net and deltas
            actual_net = {}
            for token in tokens:
                actual_net[token] = stored_net[token]
                actual_burn[token] = tiered_gross[token] - actual_net[token]
            
            base_net = {token: base_gross[token] - base_burn[token] for token in tokens}
            net_delta = {token: actual_net[token] - base_net[token] for token in tokens}
            burn_delta = {token: actual_burn[token] - base_burn[token] for token in tokens}
            
            # Accumulate totals
            for token in tokens:
                ads_totals[token] += actual_net[token]
                ads_totals_base[token] += base_net[token]
                ads_totals_delta[token] += net_delta[token]
                ads_burn_totals[token] += actual_burn[token]
            
            ads_aia_points_total += float(view.aia_points or 0.0)
        
        # Format totals for display
        formatted_totals = self._format_ad_totals(
            ads_totals, ads_totals_base, ads_totals_delta, ads_burn_totals
        )
        
        return {
            'ads_totals': ads_totals,
            'ads_totals_base': ads_totals_base,
            'ads_totals_delta': ads_totals_delta,
            'ads_burn_totals': ads_burn_totals,
            'ads_totals_formatted': formatted_totals['totals'],
            'ads_totals_base_formatted': formatted_totals['base'],
            'ads_totals_delta_formatted': formatted_totals['delta'],
            'ads_burn_totals_formatted': formatted_totals['burn'],
            'ads_aia_points_total': ads_aia_points_total,
            'ads_aia_points_total_formatted': self._format_signed(round(ads_aia_points_total, 6), precision=6)
        }
    
    def compute_aia_exchange_state(self, user) -> Dict[str, Any]:
        """
        Compute AIA exchange state for user.
        
        Args:
            user: Current user object
            
        Returns:
            Dictionary with AIA exchange data and previews
        """
        # Get user's AIA points
        viewer_aia = float(user.ad_interaction_points or 0.0)
        creator_aia = float(user.ad_creator_interaction_points or 0.0)
        MIN_REQUIRED = 1000.0
        
        # Calculate progress percentages
        viewer_progress = min((viewer_aia / MIN_REQUIRED) * 100, 100)
        creator_progress = min((creator_aia / MIN_REQUIRED) * 100, 100)
        
        # Calculate exchange counts
        viewer_exchange_count = int(viewer_aia // MIN_REQUIRED)
        creator_exchange_count = int(creator_aia // MIN_REQUIRED)
        
        # Build exchange previews
        viewer_preview_per_exchange = self._build_exchange_preview(user, "viewer", 1)
        creator_preview_per_exchange = self._build_exchange_preview(user, "creator", 1)
        
        viewer_preview_total = None
        if viewer_exchange_count > 0:
            viewer_preview_total = self._build_exchange_preview(user, "viewer", viewer_exchange_count)
        
        creator_preview_total = None
        if creator_exchange_count > 0:
            creator_preview_total = self._build_exchange_preview(user, "creator", creator_exchange_count)
        
        # Get recent exchanges
        recent_exchanges = self._get_recent_exchanges()
        
        return {
            'viewer_aia': viewer_aia,
            'creator_aia': creator_aia,
            'min_required': MIN_REQUIRED,
            'viewer_progress': viewer_progress,
            'creator_progress': creator_progress,
            'viewer_exchange_count': viewer_exchange_count,
            'creator_exchange_count': creator_exchange_count,
            'viewer_preview_per_exchange': viewer_preview_per_exchange,
            'creator_preview_per_exchange': creator_preview_per_exchange,
            'viewer_preview_total': viewer_preview_total,
            'creator_preview_total': creator_preview_total,
            'recent_exchanges': recent_exchanges
        }
    
    def compute_campaign_economics(self, campaign_id: int) -> Dict[str, Any]:
        """
        Compute economic statistics for a specific campaign.
        
        Args:
            campaign_id: Campaign ID
            
        Returns:
            Dictionary with campaign economic data
        """
        campaign = self._get_campaign_by_id(campaign_id)
        if not campaign:
            return {}
        
        # Get all views for this campaign
        campaign_views = self._get_campaign_views(campaign_id)
        
        # Calculate totals
        total_views = len(campaign_views)
        total_seconds = sum(float(view.seconds_viewed or 0.0) for view in campaign_views)
        total_rewards = sum(
            float(view.reward_mccc or 0.0) + 
            float(view.reward_fuel or 0.0) + 
            float(view.reward_gas or 0.0)
            for view in campaign_views
        )
        
        # Calculate averages
        avg_view_duration = total_seconds / total_views if total_views > 0 else 0
        avg_reward_per_view = total_rewards / total_views if total_views > 0 else 0
        
        return {
            'campaign': campaign,
            'total_views': total_views,
            'total_seconds': total_seconds,
            'total_rewards': total_rewards,
            'avg_view_duration': avg_view_duration,
            'avg_reward_per_view': avg_reward_per_view
        }
    
    # Helper methods
    
    def _apply_tier_value(self, value: float, token: str, mults: Dict[str, float]) -> float:
        """Apply tier multipliers to a value."""
        if token == "mccc":
            return value * mults.get("mccc_gain", 1.0)
        elif token == "fuel":
            return self._apply_mult(value, mults.get("fuel_gain", 1.0), mults.get("fuel_cost", 1.0))
        elif token == "gas":
            return self._apply_mult(value, mults.get("gas_gain", 1.0), mults.get("gas_cost", 1.0))
        return value
    
    def _apply_mult(self, value: float, gain_mult: float, cost_mult: float) -> float:
        """Apply gain and cost multipliers."""
        return value * gain_mult / cost_mult
    
    def _get_user_by_id(self, user_id):
        """Get user by ID."""
        from models import User
        return User.query.get(user_id)
    
    def _get_campaign_by_id(self, campaign_id):
        """Get campaign by ID."""
        from models import AdvertisingCampaign
        return AdvertisingCampaign.query.get(campaign_id)
    
    def _get_user_multipliers(self, user) -> Dict[str, float]:
        """Get user's tier multipliers."""
        # This would normally calculate based on user's tier
        # For now, return default multipliers
        return {
            "mccc_gain": 1.0,
            "fuel_gain": 1.0,
            "gas_gain": 1.0,
            "fuel_cost": 1.0,
            "gas_cost": 1.0,
        }
    
    def _get_iron_tier_multipliers(self) -> Dict[str, float]:
        """Get iron tier (baseline) multipliers."""
        return {
            "mccc_gain": 1.0,
            "fuel_gain": 1.0,
            "gas_gain": 1.0,
            "fuel_cost": 1.0,
            "gas_cost": 1.0,
        }
    
    def _format_ad_totals(self, ads_totals: Dict, ads_totals_base: Dict, 
                         ads_totals_delta: Dict, ads_burn_totals: Dict) -> Dict[str, Dict[str, str]]:
        """Format advertising totals for display."""
        def format_map(values):
            formatted = {}
            for token, value in values.items():
                formatted[token] = self._format_signed(round(value, 10), precision=10)
            return formatted
        
        return {
            'totals': format_map(ads_totals),
            'base': format_map(ads_totals_base),
            'delta': format_map(ads_totals_delta),
            'burn': format_map(ads_burn_totals)
        }
    
    def _format_signed(self, value: float, precision: int = 10) -> str:
        """Format signed number with precision."""
        if value >= 0:
            return f"+{round(value, precision)}"
        else:
            return f"{round(value, precision)}"
    
    def _build_exchange_preview(self, user, role: str, exchange_count: int) -> Optional[Dict[str, Any]]:
        """Build preview for AIA exchange."""
        if exchange_count <= 0:
            return None
        
        # Constants for AIA exchange
        AIA_SECONDS = 300  # 5 minutes per exchange
        AIA_PER_EXCHANGE = 1000.0
        
        total_seconds_preview = exchange_count * AIA_SECONDS
        breakdown = self._compute_aia_exchange_breakdown(user, role, total_seconds_preview)
        
        net = {k: round(v, 12) for k, v in breakdown["net"].items()}
        base = {k: round(v, 12) for k, v in breakdown["net_base"].items()}
        delta = {k: round(v, 12) for k, v in breakdown["net_delta"].items()}
        
        return {
            "count": exchange_count,
            "used_aia": exchange_count * AIA_PER_EXCHANGE,
            "net": net,
            "base": base,
            "delta": delta,
            "formatted": {
                "net": {k: self._format_signed(v, precision=10) for k, v in net.items()},
                "base": {k: self._format_signed(v, precision=10) for k, v in base.items()},
                "delta": {k: self._format_signed(v, precision=10) for k, v in delta.items()},
            },
        }
    
    def _compute_aia_exchange_breakdown(self, user, role: str, total_seconds: float) -> Dict[str, Any]:
        """Compute AIA exchange breakdown (simplified)."""
        # This would normally use the actual AIA exchange calculation logic
        # For now, return a simplified breakdown
        return {
            "net": {"mccc": 0.0, "fuel": 0.0, "gas": 0.0},
            "net_base": {"mccc": 0.0, "fuel": 0.0, "gas": 0.0},
            "net_delta": {"mccc": 0.0, "fuel": 0.0, "gas": 0.0}
        }
    
    def _get_recent_exchanges(self, limit: int = 50) -> List[Any]:
        """Get recent AIA exchanges."""
        from models import AIAExchange
        return (
            AIAExchange.query
            .order_by(AIAExchange.timestamp.desc())
            .limit(limit)
            .all()
        )
    
    def _get_campaign_views(self, campaign_id: int) -> List[Any]:
        """Get all views for a campaign."""
        from models import AdvertisingView
        return AdvertisingView.query.filter_by(campaign_id=campaign_id).all()
