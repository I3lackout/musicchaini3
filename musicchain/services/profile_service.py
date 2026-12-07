"""
Profile Service Layer
Extracts profile-related economic logic from Flask routes.
"""

from decimal import Decimal
from typing import Dict, List, Any, Optional

from musicchain.core.kernel import MusicChainKernel


class ProfileService:
    """
    Service layer for profile-related economic calculations.
    
    This service handles:
    - User profile interactions
    - User resource balances
    - Profile-specific reward calculations
    """
    
    def __init__(self, kernel: MusicChainKernel, db):
        """
        Initialize profile service with kernel and database session.
        
        Args:
            kernel: MusicChainKernel instance for economic calculations
            db: Database session for queries
        """
        self.kernel = kernel
        self.db = db
    
    def compute_user_profile_state(self, user, track_id: Optional[int] = None) -> Dict[str, Any]:
        """
        Compute comprehensive profile state for a user.
        
        Args:
            user: User object
            track_id: Optional specific track ID to focus on
            
        Returns:
            Dictionary with user's profile economic state
        """
        # Get user's interaction data
        user_interactions = self._get_user_interactions(user.id, track_id)
        
        # Compute rewards for each interaction type
        total_rewards = {'mccc': Decimal('0'), 'fuel': Decimal('0'), 'gas': Decimal('0'), 'itc': Decimal('0')}
        interaction_breakdown = {}
        
        for interaction in user_interactions:
            interaction_type = interaction['type']
            count = interaction.get('count', 1)
            
            # Use kernel to compute delta
            delta = self.kernel.compute_delta(interaction_type, count)
            
            # Accumulate rewards
            for token in total_rewards:
                total_rewards[token] += delta['viewer'][token]  # User is typically the "viewer" role
            
            # Track breakdown by interaction type
            if interaction_type not in interaction_breakdown:
                interaction_breakdown[interaction_type] = {
                    'count': 0,
                    'rewards': {'mccc': Decimal('0'), 'fuel': Decimal('0'), 'gas': Decimal('0'), 'itc': Decimal('0')}
                }
            
            interaction_breakdown[interaction_type]['count'] += count
            for token in total_rewards:
                interaction_breakdown[interaction_type]['rewards'][token] += delta['viewer'][token]
        
        # Get user's current balances
        current_balances = self._get_user_balances(user)
        
        # Format for display
        formatted_rewards = {
            token: self._format_decimal(total_rewards[token], precision=10)
            for token in total_rewards
        }
        
        formatted_balances = {
            token: self._format_decimal(current_balances[token], precision=10)
            for token in current_balances
        }
        
        return {
            'total_rewards': total_rewards,
            'formatted_rewards': formatted_rewards,
            'current_balances': current_balances,
            'formatted_balances': formatted_balances,
            'interaction_breakdown': interaction_breakdown,
            'interaction_count': len(user_interactions)
        }
    
    def compute_track_profile_rewards(self, track_id: int, user_id: int) -> Dict[str, Any]:
        """
        Compute rewards for a specific track from user's profile perspective.
        
        Args:
            track_id: Track ID
            user_id: User ID
            
        Returns:
            Dictionary with track-specific rewards and interactions
        """
        # Get track data
        track = self._get_track_by_id(track_id)
        if not track:
            return {}
        
        # Get user's interactions with this track
        track_interactions = self._get_user_track_interactions(user_id, track_id)
        
        # Compute playtime rewards
        playtime_rewards = self._compute_playtime_rewards(track.playtime or 0)
        
        # Compute interaction rewards
        interaction_rewards = {'mccc': Decimal('0'), 'fuel': Decimal('0'), 'gas': Decimal('0'), 'itc': Decimal('0')}
        
        for interaction in track_interactions:
            delta = self.kernel.compute_delta(interaction['type'], interaction.get('count', 1))
            for token in interaction_rewards:
                interaction_rewards[token] += delta['viewer'][token]
        
        # Total rewards
        total_rewards = {}
        for token in playtime_rewards:
            total_rewards[token] = playtime_rewards[token] + interaction_rewards[token]
        
        return {
            'track': track,
            'playtime_rewards': playtime_rewards,
            'interaction_rewards': interaction_rewards,
            'total_rewards': total_rewards,
            'interactions': track_interactions
        }
    
    def compute_user_resource_history(self, user_id: int, limit: int = 50) -> Dict[str, Any]:
        """
        Compute user's resource transaction history.
        
        Args:
            user_id: User ID
            limit: Number of recent transactions to return
            
        Returns:
            Dictionary with transaction history and summaries
        """
        # Get recent transactions
        transactions = self._get_user_transactions(user_id, limit)
        
        # Summarize by transaction type
        summaries = {}
        running_balances = {'mccc': Decimal('0'), 'fuel': Decimal('0'), 'gas': Decimal('0'), 'itc': Decimal('0')}
        
        for tx in transactions:
            tx_type = tx['type']
            
            if tx_type not in summaries:
                summaries[tx_type] = {
                    'count': 0,
                    'total_delta': {'mccc': Decimal('0'), 'fuel': Decimal('0'), 'gas': Decimal('0'), 'itc': Decimal('0')}
                }
            
            summaries[tx_type]['count'] += 1
            
            for token in running_balances:
                delta_amount = Decimal(str(tx.get(f'{token}_delta', 0)))
                summaries[tx_type]['total_delta'][token] += delta_amount
                running_balances[token] += delta_amount
        
        return {
            'transactions': transactions,
            'summaries': summaries,
            'running_balances': running_balances
        }
    
    # Helper methods
    
    def _get_user_interactions(self, user_id: int, track_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """Get user's interactions, optionally filtered by track."""
        interactions = []
        
        # Get track interactions
        if track_id:
            track_interactions = self._get_user_track_interactions(user_id, track_id)
            interactions.extend(track_interactions)
        else:
            # Get all user interactions across all tracks
            interactions.extend(self._get_all_user_interactions(user_id))
        
        return interactions
    
    def _get_user_track_interactions(self, user_id: int, track_id: int) -> List[Dict[str, Any]]:
        """Get user's interactions with a specific track."""
        interactions = []
        
        # Import models here to avoid circular imports
        from models import UserLike, UserBoost, TrackFollower, Downloadings, Commentings, UserFavourite
        
        # Check each interaction type
        interaction_models = [
            (UserLike, 'like', 'like_count'),
            (UserBoost, 'boost', 'boost_count'),
            (TrackFollower, 'follow', 'follow_count'),
            (Downloadings, 'download', 'download_count'),
            (Commentings, 'comment', 'comment_count'),
            (UserFavourite, 'favourite', 'favourite_count'),
        ]
        
        for model, interaction_type, count_field in interaction_models:
            record = model.query.filter_by(user_id=user_id, track_id=track_id).first()
            if record:
                count = getattr(record, count_field, 1)
                if count > 0:
                    interactions.append({
                        'type': interaction_type,
                        'count': count,
                        'timestamp': getattr(record, 'timestamp', None)
                    })
        
        return interactions
    
    def _get_all_user_interactions(self, user_id: int) -> List[Dict[str, Any]]:
        """Get all user interactions across all tracks."""
        # This would aggregate all user interactions
        # Implementation depends on specific database schema
        return []
    
    def _get_user_balances(self, user) -> Dict[str, Decimal]:
        """Get user's current resource balances."""
        return {
            'mccc': Decimal(str(user.mccc_balance or 0)),
            'fuel': Decimal(str(user.fuel_balance or 0)),
            'gas': Decimal(str(user.gas_balance or 0)),
            'itc': Decimal(str(user.itc_balance or 0))
        }
    
    def _get_track_by_id(self, track_id: int):
        """Get track by ID."""
        from models import Track
        return Track.query.get(track_id)
    
    def _compute_playtime_rewards(self, playtime: int) -> Dict[str, Decimal]:
        """Compute playtime rewards using kernel."""
        delta = self.kernel.compute_delta('playtime', playtime)
        return delta['viewer']  # User gets viewer rewards
    
    def _get_user_transactions(self, user_id: int, limit: int) -> List[Dict[str, Any]]:
        """Get user's recent transactions."""
        # This would query the transaction log
        # Implementation depends on specific transaction tracking system
        return []
    
    def _format_decimal(self, value: Decimal, precision: int = 10) -> str:
        """Format decimal value for display."""
        rounded = round(value, precision)
        if rounded >= 0:
            return f"+{rounded}"
        else:
            return f"{rounded}"
