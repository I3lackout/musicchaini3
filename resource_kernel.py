"""
MusicChain Resource Calculation Kernel
Centralized logic for all resource calculations across Flask routes
"""

from decimal import Decimal, InvalidOperation
from typing import Dict, List, Tuple, Any, Optional
from collections import defaultdict
from sqlalchemy import func, cast, Date, Numeric
from datetime import datetime, timedelta

# Import models (adjust imports as needed)
# from app import db, User, Track, UserLike, UserBoost, TrackFollower, Downloadings, Commentings
# from app import TrackLikenings, TInteraction, UserListening, MusicChainLog

class ResourceCalculationKernel:
    """Centralized kernel for all MusicChain resource calculations"""
    
    # Core resource constants
    INTERACTION_COSTS = {
        'like': {
            'mccc': [Decimal('0.00023'), Decimal('0.00016'), Decimal('0.0000466')],
            'fuel': [Decimal('-0.00850'), Decimal('0.00620'), Decimal('0.0012')],
            'gas': [Decimal('0.00120'), Decimal('-0.00280'), Decimal('0.0012')]
        },
        'boost': {
            'mccc': [Decimal('0.00023'), Decimal('0.00016'), Decimal('0.000046')],
            'fuel': [Decimal('-0.00350'), Decimal('0.00120'), Decimal('0.0012')],
            'gas': [Decimal('-0.00380'), Decimal('0.00220'), Decimal('0.0012')]
        },
        'follow': {
            'mccc': [Decimal('-0.025'), Decimal('0.025'), Decimal('0.000466')],
            'fuel': [Decimal('-0.00350'), Decimal('0.00120'), Decimal('0.0012')],
            'gas': [Decimal('0.00120'), Decimal('-0.00280'), Decimal('0.0012')]
        },
        'download': {
            'mccc': [Decimal('-0.231'), Decimal('0.231'), Decimal('0.076')],
            'fuel': [Decimal('-0.00350'), Decimal('0.00120'), Decimal('0.0166')],
            'gas': [Decimal('0.00120'), Decimal('-0.00280'), Decimal('0.0166')]
        },
        'comment': {
            'mccc': [Decimal('0.00023'), Decimal('0.00016'), Decimal('0.000466')],
            'fuel': [Decimal('-0.00100'), Decimal('0.00370'), Decimal('0.0012')],
            'gas': [Decimal('-0.00130'), Decimal('-0.00030'), Decimal('0.0012')]
        }
    }
    
    # Profile interaction rewards
    PINTERACTION_REWARDS = {
        'stalk': {'mccc': 0.25, 'fuel': 0.031, 'gas': 0.13},
        'hugg': {'mccc': 0, 'fuel': 0.52, 'gas': 1.03},
        'promote': {'mccc': 0.025, 'fuel': 0, 'gas': 2.13},
        'collab_request': {'mccc': 0.0013, 'fuel': 2.13, 'gas': 0},
        'inspire': {'mccc': 0.5, 'fuel': 1.31, 'gas': 0.013},
        'propose_trade': {'mccc': 0.075, 'fuel': 0.075, 'gas': 0.075},
        'favourite': {'mccc': 0.025, 'fuel': 1.013, 'gas': 1.75},
        'mentor': {'mccc': 2.13, 'fuel': 1, 'gas': 1},
        'send_gift': {'mccc': 1, 'fuel': 1, 'gas': 1},
        'remix_request': {'mccc': 0.031, 'fuel': 0.025, 'gas': 0.876},
        'mindblown': {'mccc': 1.25, 'fuel': 2.31, 'gas': 3.1},
        'peek': {'mccc': 0.049, 'fuel': 0.021, 'gas': 0.043},
    }
    
    # Live session interaction points
    SIA_POINTS = {'love': 1.0, 'boost': 2.0, 'tip': 4.0}
    SIA_ACTION_ICONS = {'love': '❤️', 'boost': '⚡', 'tip': '💸'}
    
    # Core roles and tokens
    ROLES = ['listener', 'creator', 'musicchain']
    TOKENS = ['mccc', 'fuel', 'gas']
    
    def __init__(self, db_session):
        self.db = db_session
        # Add ITC to all reward maps
        for reward_map in self.PINTERACTION_REWARDS.values():
            reward_map.setdefault("itc", 0)
    
    @staticmethod
    def safe_decimal(value) -> Decimal:
        """Safely convert value to Decimal"""
        if value is None:
            return Decimal('0')
        try:
            return Decimal(str(value))
        except (ValueError, TypeError, InvalidOperation):
            return Decimal('0')
    
    @staticmethod
    def sum_costs(count: Any, values: List[Decimal]) -> Dict[str, Decimal]:
        """Calculate costs for all roles based on count and rate values"""
        kernel = ResourceCalculationKernel(None)  # Create instance for safe_decimal
        return {
            'listener': kernel.safe_decimal(count) * kernel.safe_decimal(values[0]),
            'creator': kernel.safe_decimal(count) * kernel.safe_decimal(values[1]),
            'musicchain': kernel.safe_decimal(count) * kernel.safe_decimal(values[2])
        }
    
    def make_summary(self) -> Dict[str, Any]:
        """Create a fresh summary dictionary"""
        return {
            'count': Decimal('0'),
            'mccc': {role: Decimal('0') for role in self.ROLES},
            'fuel': {role: Decimal('0') for role in self.ROLES},
            'gas': {role: Decimal('0') for role in self.ROLES},
        }
    
    def calculate_track_interaction_costs(self, interactions_data: List[Dict]) -> Tuple[Dict, Dict, Dict]:
        """
        Calculate track interaction costs, base costs, and differences
        
        Returns:
            tuple: (track_interaction_costs, track_interaction_costs_base, track_interaction_costs_diff)
        """
        track_interaction_costs = {}
        track_interaction_costs_base = {}
        
        for record in interactions_data:
            interaction_type = record['type']
            
            if interaction_type not in track_interaction_costs:
                track_interaction_costs[interaction_type] = self.make_summary()
            if interaction_type not in track_interaction_costs_base:
                track_interaction_costs_base[interaction_type] = self.make_summary()
            
            summary = track_interaction_costs[interaction_type]
            base_summary = track_interaction_costs_base[interaction_type]
            
            # Increment counts
            summary['count'] = self.safe_decimal(summary['count']) + Decimal('1')
            base_summary['count'] = self.safe_decimal(base_summary['count']) + Decimal('1')
            
            # Process each token
            for token in self.TOKENS:
                # Current summary
                for role in self.ROLES:
                    current_value = self.safe_decimal(summary[token].get(role, 0))
                    reward_value = self.safe_decimal(record.get(f'{role}_rewards', {}).get(token, 0))
                    summary[token][role] = current_value + reward_value
                    
                    # Base summary (same logic for now)
                    base_value = self.safe_decimal(base_summary[token].get(role, 0))
                    base_summary[token][role] = base_value + reward_value
        
        # Calculate differences
        track_interaction_costs_diff = {}
        for interaction_type, summary in track_interaction_costs.items():
            base_summary = track_interaction_costs_base.get(interaction_type, self.make_summary())
            diff_summary = self.make_summary()
            diff_summary['count'] = summary['count']
            
            for token in self.TOKENS:
                for role in self.ROLES:
                    base_value = self.safe_decimal(base_summary[token].get(role, 0))
                    current_value = self.safe_decimal(summary[token].get(role, 0))
                    diff_summary[token][role] = current_value - base_value
            
            track_interaction_costs_diff[interaction_type] = diff_summary
        
        return track_interaction_costs, track_interaction_costs_base, track_interaction_costs_diff
    
    def finalize_costs(self, costs_dict: Dict) -> None:
        """Format costs in place with formatted values"""
        for summary in costs_dict.values():
            formatted = {token: {} for token in self.TOKENS}
            for token in self.TOKENS:
                for role in self.ROLES:
                    value = self.safe_decimal(summary[token].get(role, 0))
                    formatted[token][role] = self.format_signed(value, precision=10)
                    summary[token][role] = value  # Keep as Decimal
            summary['formatted'] = formatted
    
    def accumulate_totals(self, costs_dict: Dict) -> Dict[str, Dict[str, Decimal]]:
        """Accumulate totals across all interaction types"""
        totals = {token: {role: Decimal('0') for role in self.ROLES} for token in self.TOKENS}
        
        for summary in costs_dict.values():
            for token in self.TOKENS:
                for role in self.ROLES:
                    summary_value = self.safe_decimal(summary[token].get(role, 0))
                    current_total = self.safe_decimal(totals[token][role])
                    totals[token][role] = current_total + summary_value
        
        return totals
    
    def format_totals(self, totals: Dict) -> Dict[str, Dict[str, str]]:
        """Format totals for display"""
        formatted = {}
        for token in self.TOKENS:
            formatted[token] = {}
            for role in self.ROLES:
                value = self.safe_decimal(totals[token].get(role, 0))
                formatted[token][role] = self.format_signed(value, precision=10)
        return formatted
    
    @staticmethod
    def format_signed(value: Decimal, precision: int = 10) -> str:
        """Format Decimal value with sign and precision"""
        if value >= 0:
            return f"+{round(float(value), precision):.{precision}f}"
        else:
            return f"{round(float(value), precision):.{precision}f}"
    
    def calculate_burned_resources(self, reason: str = 'burned_TInteraction_passive_resource') -> Dict[str, float]:
        """Calculate burned resources from MusicChainLog"""
        try:
            # Import here to avoid circular imports
            from app import MusicChainLog
            
            burned = self.db.query(
                func.cast(func.sum(MusicChainLog.fuel_delta), Numeric(20, 10)).label('burned_fuel'),
                func.cast(func.sum(MusicChainLog.gas_delta), Numeric(20, 10)).label('burned_gas'),
                func.cast(func.sum(MusicChainLog.mccc_delta), Numeric(20, 10)).label('burned_mccc'),
                func.cast(func.sum(MusicChainLog.itc_delta), Numeric(20, 10)).label('burned_itc')
            ).filter(MusicChainLog.reason == reason).first()
            
            return {
                'fuel': round(float(burned.burned_fuel or 0.0), 10),
                'gas': round(float(burned.burned_gas or 0.0), 10),
                'mccc': round(float(burned.burned_mccc or 0.0), 10),
                'itc': round(float(burned.burned_itc or 0.0), 10),
                'total': round(
                    float(burned.burned_fuel or 0.0) + float(burned.burned_gas or 0.0) +
                    float(burned.burned_mccc or 0.0) + float(burned.burned_itc or 0.0), 10
                ),
            }
        except Exception:
            return {'fuel': 0.0, 'gas': 0.0, 'mccc': 0.0, 'itc': 0.0, 'total': 0.0}
    
    def get_profile_interaction_data(self, query: str = "") -> Tuple[List[Dict], Dict, Dict]:
        """Get profile interaction data with search support"""
        try:
            from app import PInteraction, User
            
            valid_interactions = set(self.PINTERACTION_REWARDS.keys())
            
            # Build base query
            profile_interaction_query = self.db.query(PInteraction).filter(
                PInteraction.interaction_type.in_(valid_interactions)
            )
            
            # Apply search filter
            if query:
                profile_interaction_query = profile_interaction_query.filter(
                    User.username.ilike(f"%{query}%")
                ).join(User, or_(
                    PInteraction.user_id == User.id,
                    PInteraction.target_user_id == User.id
                ))
            
            # Get data
            profile_interactions = profile_interaction_query.order_by(
                PInteraction.timestamp.desc()
            ).limit(1300).all()
            
            # Calculate total rewards
            total_profile_rewards = {'mccc': Decimal('0'), 'fuel': Decimal('0'), 'gas': Decimal('0'), 'itc': Decimal('0')}
            interaction_type_counts = {}
            
            for p in profile_interactions:
                rewards = self.PINTERACTION_REWARDS.get(p.interaction_type, {'mccc': 0.0, 'fuel': 0.0, 'gas': 0.0, 'itc': 0.0})
                for token in ['mccc', 'fuel', 'gas', 'itc']:
                    total_profile_rewards[token] += self.safe_decimal(rewards.get(token, 0))
                
                interaction_type_counts[p.interaction_type] = interaction_type_counts.get(p.interaction_type, 0) + 1
            
            # Format interactions data
            interactions_data = []
            for p in profile_interactions:
                interactions_data.append({
                    'type': p.interaction_type,
                    'time': p.timestamp.strftime("%Y-%m-%d %H:%M:%S") if p.timestamp else None,
                    'interactor_username': User.query.get(p.user_id).username if p.user_id else "Unknown",
                    'owner_username': User.query.get(p.target_user_id).username if p.target_user_id else "Unknown",
                    'sender_costs': self.PINTERACTION_REWARDS.get(p.interaction_type, {}),
                    'receiver_rewards': self.PINTERACTION_REWARDS.get(p.interaction_type, {}),
                })
            
            return interactions_data, total_profile_rewards, interaction_type_counts
            
        except Exception as e:
            print(f"Error in get_profile_interaction_data: {e}")
            return [], {}, {}
    
    def get_track_interaction_data(self, query: str = "") -> List[Dict]:
        """Get track interaction data with search support"""
        try:
            from app import (Track, TrackLikenings, UserBoost, TrackFollower, 
                           Downloadings, Commentings, User, TInteraction, UserListening)
            
            interactions_data = []
            
            def fetch_interactions(base_query, interaction_type):
                rows = base_query.limit(1300).all()
                return self.build_interaction_data(rows, interaction_type)
            
            def filter_query(base_query):
                if query:
                    return base_query.filter(
                        or_(
                            Track.artistname.ilike(f"%{query}%"),
                            Track.trackname.ilike(f"%{query}%")
                        )
                    )
                return base_query
            
            # Likes
            likes_query = self.db.query(
                Track.id, Track.trackname, Track.genre,
                Track.artistname.label("artist_username"),
                Track.user_id.label("artist_user_id"),
                TrackLikenings.timestamp.label("interaction_timestamp"),
                User.username.label("listener_username"),
                User.id.label("listener_user_id"),
                TrackLikenings.action
            ).join(TrackLikenings, TrackLikenings.track_id == Track.id) \
             .join(User, User.id == TrackLikenings.user_id) \
             .order_by(TrackLikenings.timestamp.desc())
            interactions_data.extend(fetch_interactions(filter_query(likes_query), "like"))
            
            # Boosts
            boost_query = self.db.query(
                Track.id, Track.trackname, Track.genre,
                Track.artistname.label("artist_username"),
                Track.user_id.label("artist_user_id"),
                UserBoost.timestamp.label("interaction_timestamp"),
                UserBoost.boost_count.label("interaction_count"),
                User.username.label("listener_username"),
                User.id.label("listener_user_id"),
                literal('boost').label("action")
            ).join(UserBoost, UserBoost.track_id == Track.id) \
             .join(User, User.id == UserBoost.user_id) \
             .order_by(UserBoost.timestamp.desc())
            interactions_data.extend(fetch_interactions(filter_query(boost_query), "boost"))
            
            # Follows, Downloads, Comments (similar pattern)
            # ... (implement similar queries for follow, download, comment)
            
            # Sort by timestamp
            interactions_data.sort(key=lambda x: x["interaction_timestamp"], reverse=True)
            return interactions_data
            
        except Exception as e:
            print(f"Error in get_track_interaction_data: {e}")
            return []
    
    def build_interaction_data(self, rows, interaction_type: str) -> List[Dict]:
        """Build interaction data from database rows"""
        from sqlalchemy import literal
        interactions = []
        
        for row in rows:
            # Calculate rewards based on interaction type
            costs = self.INTERACTION_COSTS.get(interaction_type, {})
            listener_rewards = {}
            creator_rewards = {}
            musicchain_rewards = {}
            
            for token in self.TOKENS:
                if token in costs:
                    token_costs = costs[token]
                    listener_rewards[token] = token_costs[0]
                    creator_rewards[token] = token_costs[1]
                    musicchain_rewards[token] = token_costs[2]
            
            interaction = {
                'type': interaction_type,
                'interaction_timestamp': getattr(row, 'interaction_timestamp', None),
                'track_id': getattr(row, 'id', None),
                'trackname': getattr(row, 'trackname', 'Unknown'),
                'genre': getattr(row, 'genre', 'Unknown'),
                'artist_username': getattr(row, 'artist_username', 'Unknown'),
                'listener_username': getattr(row, 'listener_username', 'Unknown'),
                'listener_rewards': listener_rewards,
                'creator_rewards': creator_rewards,
                'musicchain_rewards': musicchain_rewards,
            }
            interactions.append(interaction)
        
        return interactions
    
    def get_global_totals(self, total_rewards: Dict) -> Dict[str, float]:
        """Calculate global totals from reward data"""
        def safe_sum_decimal(values):
            total = Decimal('0')
            for v in values:
                total += self.safe_decimal(v)
            return total
        
        return {
            'mccc': round(float(safe_sum_decimal(total_rewards['mccc'].values())), 10),
            'fuel': round(float(safe_sum_decimal(total_rewards['fuel'].values())), 10),
            'gas': round(float(safe_sum_decimal(total_rewards['gas'].values())), 10),
            'itc': 0.0,  # placeholder
        }

# Utility function for easy instantiation
def get_resource_kernel(db_session):
    """Get a ResourceCalculationKernel instance"""
    return ResourceCalculationKernel(db_session)
