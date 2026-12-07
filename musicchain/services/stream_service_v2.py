"""
Stream Service v2.0
Updated to use the new rule-driven kernel API.
"""

from decimal import Decimal
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime

from musicchain.core.kernel_v2 import MusicChainKernelV2


class StreamServiceV2:
    """
    Stream service using the new rule-driven kernel.
    
    Notice how much simpler this is - no more special case handling!
    """
    
    def __init__(self, kernel: MusicChainKernelV2, db):
        self.kernel = kernel
        self.db = db
        
        # SIA points mapping (still needed for display)
        self.sia_points = {'love': 1.0, 'boost': 2.0, 'tip': 4.0}
        self.sia_action_icons = {'love': '❤️', 'boost': '⚡', 'tip': '💸'}
    
    def compute_profile_interactions_state(self, interactions_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Compute profile interactions using the new kernel API.
        
        Notice: No more special case methods - just use compute_delta!
        """
        total_rewards = {'mccc': Decimal('0'), 'fuel': Decimal('0'), 'gas': Decimal('0'), 'itc': Decimal('0')}
        interaction_type_counts = {}
        
        # Process each interaction - SO MUCH SIMPLER NOW
        for interaction in interactions_data:
            interaction_type = interaction['type']
            
            # NEW: Single compute_delta call handles everything!
            delta = self.kernel.compute_delta(
                event_type=interaction_type,
                count=1,
                category='profile_interactions'  # Tell kernel which category
            )
            
            # Accumulate rewards
            for token in total_rewards:
                total_rewards[token] += delta['viewer'][token]  # viewer = creator for profile
            
            # Count interaction types
            interaction_type_counts[interaction_type] = interaction_type_counts.get(interaction_type, 0) + 1
        
        # Get reward constants from kernel (same as before)
        pinteraction_rewards = self.kernel.get_reward_constants('profile_interactions')
        
        # Auto-generate costs from negative reward values
        pinteraction_costs = {
            interaction: {k: -v for k, v in values.items()}
            for interaction, values in pinteraction_rewards.items()
        }
        
        # Format interactions data for template
        formatted_interactions = self._format_profile_interactions(interactions_data, pinteraction_rewards)
        
        return {
            'total_rewards': total_rewards,
            'interaction_type_counts': interaction_type_counts,
            'pinteraction_rewards': pinteraction_rewards,
            'pinteraction_costs': pinteraction_costs,
            'formatted_interactions': formatted_interactions
        }
    
    def compute_sia_interactions_state(self, sia_blocks: List[Tuple]) -> Dict[str, Any]:
        """
        Compute SIA interactions using the new kernel API.
        
        Notice: No more complex sia-specific logic in the service!
        """
        tokens = ("mccc", "fuel", "gas")
        roles = ("viewer", "host", "chain")
        
        sia_totals = {role: {token: 0.0 for token in tokens} for role in roles}
        sia_breakdown = {}
        sia_recent = []
        sia_points_total = 0.0
        
        for row in sia_blocks:
            (session_id, session_title, session_active, session_viewers,
             session_start, session_end, session_created,
             viewer_id, host_id, host_username, host_id_duplicate) = row
            
            # Calculate session duration
            session_duration = self._calculate_session_duration(session_start, session_end)
            
            # Estimate interaction counts
            estimated_interactions = int(session_viewers or 0) * int(session_duration / 60) if session_duration > 0 else 0
            
            # Distribute estimated interactions across action types
            love_count = int(estimated_interactions * 0.6)
            boost_count = int(estimated_interactions * 0.3)
            tip_count = int(estimated_interactions * Decimal("0.1"))
            
            # Process each action type - MUCH SIMPLER NOW!
            for action, count in [('love', love_count), ('boost', boost_count), ('tip', tip_count)]:
                if count == 0:
                    continue
                
                # NEW: Single compute_delta call handles all SIA logic!
                delta = self.kernel.compute_delta(
                    event_type=action,
                    count=count,
                    category='sia_interactions'  # Kernel handles triad mode automatically
                )
                
                # Convert to float for compatibility
                viewer_map = {token: float(delta['viewer'][token]) for token in tokens}
                host_map = {token: float(delta['creator'][token]) for token in tokens}  # creator = host
                chain_map = {token: float(delta['chain'][token]) for token in tokens}
                
                # Accumulate totals (same as before)
                for token in tokens:
                    sia_totals["viewer"][token] += viewer_map[token]
                    sia_totals["host"][token] += host_map[token]
                    sia_totals["chain"][token] += chain_map[token]
                
                # Update breakdown
                action_bucket = sia_breakdown.setdefault(action, {
                    "count": 0,
                    "viewer": {token: 0.0 for token in tokens},
                    "host": {token: 0.0 for token in tokens},
                    "chain": {token: 0.0 for token in tokens},
                })
                action_bucket["count"] += count
                for token in tokens:
                    action_bucket["viewer"][token] += viewer_map[token]
                    action_bucket["host"][token] += host_map[token]
                    action_bucket["chain"][token] += chain_map[token]
                
                # Calculate points
                points = float(self.sia_points.get(action, 1.0)) * count
                sia_points_total += points
                
                # Get viewer username
                viewer_username = self._get_viewer_username(viewer_id)
                
                # Add to recent interactions
                sia_recent.append({
                    "session_title": session_title or 'Unknown',
                    "icon": self.sia_action_icons.get(action, '💥'),
                    "label": f"{action.title()}",
                    "viewer_username": viewer_username,
                    "timestamp": session_created or session_start,
                    "host_username": host_username,
                    "viewer_rewards": {token: self._format_signed(viewer_map[token], precision=10) for token in tokens},
                    "host_rewards": {token: self._format_signed(host_map[token], precision=10) for token in tokens},
                    "points": points,
                })
        
        # Calculate audience totals and format (same as before)
        sia_audience_totals = {
            token: sia_totals["viewer"][token] + sia_totals["host"][token]
            for token in tokens
        }
        
        sia_totals_formatted = {
            role: {token: self._format_signed(amount, precision=10) for token, amount in sia_totals[role].items()}
            for role in roles
        }
        sia_totals_formatted["audience"] = {
            token: self._format_signed(sia_audience_totals[token], precision=10)
            for token in tokens
        }
        
        sia_breakdown_formatted = {
            action: {
                "count": data["count"],
                "viewer_host": {
                    token: self._format_signed(data["viewer"].get(token, 0.0) + data["host"].get(token, 0.0), precision=10)
                    for token in tokens
                },
                "viewer": {token: self._format_signed(value, precision=10) for token, value in data["viewer"].items()},
                "host": {token: self._format_signed(value, precision=10) for token, value in data["host"].items()},
            }
            for action, data in sia_breakdown.items()
        }
        
        sia_multiplier_breakdown = {1: len(sia_blocks), 3: 0, 5: 0, 8: 0, 13: 0}
        
        return {
            'sia_totals': sia_totals,
            'sia_totals_formatted': sia_totals_formatted,
            'sia_audience_totals': sia_audience_totals,
            'sia_breakdown': sia_breakdown,
            'sia_breakdown_formatted': sia_breakdown_formatted,
            'sia_recent_interactions': sia_recent[:150],
            'sia_points_total': sia_points_total,
            'sia_multiplier_breakdown': sia_multiplier_breakdown
        }
    
    def compute_track_interactions_state(self, interactions_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Compute track interactions using the new kernel API.
        
        NEW: Added this to show how simple track interactions are now!
        """
        total_rewards = {'mccc': Decimal('0'), 'fuel': Decimal('0'), 'gas': Decimal('0'), 'itc': Decimal('0')}
        
        # Process track interactions - SUPER SIMPLE NOW!
        for interaction in interactions_data:
            interaction_type = interaction['type']
            count = interaction.get('count', 1)
            
            # NEW: Single compute_delta call handles all track logic!
            delta = self.kernel.compute_delta(
                event_type=interaction_type,
                count=count,
                category='track_interactions'  # Kernel handles creator-only mode automatically
            )
            
            # Accumulate rewards (only creator gets rewards for track interactions)
            for token in total_rewards:
                total_rewards[token] += delta['creator'][token]
        
        return {
            'total_rewards': total_rewards,
            'interaction_count': len(interactions_data)
        }
    
    def compute_advertising_state(self, ad_views: List[Any], user) -> Dict[str, Any]:
        """
        Compute advertising using the new kernel API.
        
        Notice: Even complex advertising logic is now simple!
        """
        tokens = ("mccc", "fuel", "gas")
        ads_totals = {token: 0.0 for token in tokens}
        ads_aia_points_total = 0.0
        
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
            
            # Get user multipliers (simplified)
            viewer_mults = self._get_user_multipliers(viewer)
            
            # NEW: Even complex advertising is now a single call!
            delta = self.kernel.compute_delta(
                event_type='advertising',
                count=1,
                category='advertising',
                seconds_viewed=seconds_viewed,
                campaign_rates=campaign_rates,
                multipliers=viewer_mults
            )
            
            # Accumulate totals
            for token in tokens:
                ads_totals[token] += float(delta['viewer'][token])
            
            ads_aia_points_total += float(view.aia_points or 0.0)
        
        # Format totals
        ads_totals_formatted = {
            token: self._format_signed(round(ads_totals[token], 10), precision=10)
            for token in tokens
        }
        
        # AIA Exchange data
        aia_exchange_data = self._compute_aia_exchange_data(user)
        
        return {
            'ads_totals': ads_totals,
            'ads_totals_formatted': ads_totals_formatted,
            'ads_aia_points_total': ads_aia_points_total,
            'ads_aia_points_total_formatted': self._format_signed(round(ads_aia_points_total, 6), precision=6),
            'aia_exchange_data': aia_exchange_data
        }
    
    # Helper methods (unchanged from original)
    
    def _format_profile_interactions(self, interactions_data: List[Dict], pinteraction_rewards: Dict) -> List[Dict]:
        formatted = []
        for interaction in interactions_data:
            formatted.append({
                'type': interaction['type'],
                'time': interaction['timestamp'].strftime("%Y-%m-%d %H:%M:%S") if interaction.get('timestamp') else None,
                'interactor_username': interaction.get('interactor_username', 'Unknown'),
                'owner_username': interaction.get('owner_username', 'Unknown'),
                'sender_costs': pinteraction_rewards.get(interaction['type'], {}),
                'receiver_rewards': pinteraction_rewards.get(interaction['type'], {}),
            })
        return formatted
    
    def _calculate_session_duration(self, session_start, session_end) -> float:
        if session_start and session_end:
            return float((session_end - session_start).total_seconds())
        elif session_start:
            return float((datetime.utcnow() - session_start).total_seconds())
        return 0.0
    
    def _get_viewer_username(self, viewer_id) -> Optional[str]:
        if viewer_id:
            viewer_user = self._get_user_by_id(viewer_id)
            if viewer_user:
                return viewer_user.username
        return None
    
    def _get_user_by_id(self, user_id):
        from models import User
        return User.query.get(user_id)
    
    def _get_campaign_by_id(self, campaign_id):
        from models import AdvertisingCampaign
        return AdvertisingCampaign.query.get(campaign_id)
    
    def _get_user_multipliers(self, user) -> Dict[str, float]:
        return {
            "mccc_gain": 1.0,
            "fuel_gain": 1.0,
            "gas_gain": 1.0,
            "fuel_cost": 1.0,
            "gas_cost": 1.0,
        }
    
    def _format_signed(self, value: float, precision: int = 10) -> str:
        if value >= 0:
            return f"+{round(value, precision)}"
        else:
            return f"{round(value, precision)}"
    
    def _compute_aia_exchange_data(self, user) -> Dict[str, Any]:
        viewer_aia = float(user.ad_interaction_points or 0.0)
        creator_aia = float(user.ad_creator_interaction_points or 0.0)
        MIN_REQUIRED = 1000.0
        
        viewer_exchange_count = int(viewer_aia // MIN_REQUIRED)
        creator_exchange_count = int(creator_aia // MIN_REQUIRED)
        
        return {
            'viewer_aia': viewer_aia,
            'creator_aia': creator_aia,
            'viewer_exchange_count': viewer_exchange_count,
            'creator_exchange_count': creator_exchange_count,
            'min_required': MIN_REQUIRED
        }
