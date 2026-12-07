"""
SIA (Live Session Interaction) Service Layer
Extracts SIA-related economic logic from Flask routes.
"""

from decimal import Decimal
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime

from musicchain.core.kernel import MusicChainKernel


class SIAService:
    """
    Service layer for SIA (Live Session Interaction) economic calculations.
    
    This service handles:
    - Live session interaction rewards
    - Viewer and host economics
    - Session duration calculations
    - Multiplier effects
    """
    
    def __init__(self, kernel: MusicChainKernel, db):
        """
        Initialize SIA service with kernel and database session.
        
        Args:
            kernel: MusicChainKernel instance for economic calculations
            db: Database session for queries
        """
        self.kernel = kernel
        self.db = db
        
        # SIA configuration
        self.sia_points = {'love': 1.0, 'boost': 2.0, 'tip': 4.0}
        self.sia_action_icons = {'love': '❤️', 'boost': '⚡', 'tip': '💸'}
        self.tokens = ("mccc", "fuel", "gas")
        self.roles = ("viewer", "host", "chain")
    
    def compute_sia_session_state(self, session_id: int) -> Dict[str, Any]:
        """
        Compute economic state for a specific live session.
        
        Args:
            session_id: Live session ID
            
        Returns:
            Dictionary with session economic data
        """
        # Get session data
        session = self._get_live_session(session_id)
        if not session:
            return {}
        
        # Get session interactions
        interactions = self._get_session_interactions(session_id)
        
        # Compute session economics
        session_state = self._compute_session_economics(session, interactions)
        
        return session_state
    
    def compute_sia_global_state(self, limit: int = 500) -> Dict[str, Any]:
        """
        Compute global SIA state across all sessions.
        
        Args:
            limit: Number of sessions to analyze
            
        Returns:
            Dictionary with global SIA economic data
        """
        # Get recent sessions
        sessions_data = self._get_recent_sessions(limit)
        
        # Initialize totals
        sia_totals = {role: {token: 0.0 for token in self.tokens} for role in self.roles}
        sia_breakdown = {}
        sia_recent = []
        sia_points_total = 0.0
        
        for session_row in sessions_data:
            (session_id, session_title, session_active, session_viewers,
             session_start, session_end, session_created,
             viewer_id, host_id, host_username, host_id_duplicate) = session_row
            
            # Calculate session duration
            session_duration = self._calculate_session_duration(session_start, session_end)
            
            # Estimate interaction counts based on session metrics
            interaction_counts = self._estimate_interaction_counts(session_viewers, session_duration)
            
            # Process each action type
            for action, count in interaction_counts.items():
                if count == 0:
                    continue
                
                # Use kernel to compute deltas
                delta = self.kernel.compute_delta(action, count)
                
                # Convert to float for compatibility
                viewer_map = {token: float(delta['viewer'][token]) for token in self.tokens}
                host_map = {token: float(delta['creator'][token]) for token in self.tokens}  # creator = host
                chain_map = {token: float(delta['chain'][token]) for token in self.tokens}
                
                # Accumulate totals
                for token in self.tokens:
                    sia_totals["viewer"][token] += viewer_map[token]
                    sia_totals["host"][token] += host_map[token]
                    sia_totals["chain"][token] += chain_map[token]
                
                # Update breakdown
                action_bucket = sia_breakdown.setdefault(action, {
                    "count": 0,
                    "viewer": {token: 0.0 for token in self.tokens},
                    "host": {token: 0.0 for token in self.tokens},
                    "chain": {token: 0.0 for token in self.tokens},
                })
                action_bucket["count"] += count
                for token in self.tokens:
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
                    "viewer_rewards": {token: self._format_signed(viewer_map[token], precision=10) for token in self.tokens},
                    "host_rewards": {token: self._format_signed(host_map[token], precision=10) for token in self.tokens},
                    "points": points,
                    "session_id": session_id,
                    "action": action,
                    "count": count
                })
        
        # Calculate audience totals
        sia_audience_totals = {
            token: sia_totals["viewer"][token] + sia_totals["host"][token]
            for token in self.tokens
        }
        
        # Format totals
        sia_totals_formatted = self._format_sia_totals(sia_totals, sia_audience_totals)
        sia_breakdown_formatted = self._format_sia_breakdown(sia_breakdown)
        
        # Calculate multiplier breakdown
        sia_multiplier_breakdown = self._calculate_multiplier_distribution(sessions_data)
        
        return {
            'sia_totals': sia_totals,
            'sia_totals_formatted': sia_totals_formatted,
            'sia_audience_totals': sia_audience_totals,
            'sia_breakdown': sia_breakdown,
            'sia_breakdown_formatted': sia_breakdown_formatted,
            'sia_recent_interactions': sia_recent[:150],
            'sia_points_total': sia_points_total,
            'sia_multiplier_breakdown': sia_multiplier_breakdown,
            'total_sessions': len(sessions_data)
        }
    
    def compute_host_economics(self, host_id: int, time_period_days: int = 30) -> Dict[str, Any]:
        """
        Compute economics for a specific host over a time period.
        
        Args:
            host_id: Host user ID
            time_period_days: Number of days to analyze
            
        Returns:
            Dictionary with host's economic performance
        """
        # Get host's sessions in time period
        sessions = self._get_host_sessions(host_id, time_period_days)
        
        # Aggregate host economics
        host_totals = {token: 0.0 for token in self.tokens}
        session_count = 0
        total_viewers = 0
        total_duration = 0.0
        
        for session in sessions:
            session_state = self.compute_sia_session_state(session.id)
            if session_state:
                # Accumulate host rewards
                for token in self.tokens:
                    host_totals[token] += session_state.get('host_rewards', {}).get(token, 0.0)
                
                session_count += 1
                total_viewers += session.get('viewers_count', 0)
                total_duration += session_state.get('duration_seconds', 0.0)
        
        # Calculate averages
        avg_viewers_per_session = total_viewers / session_count if session_count > 0 else 0
        avg_duration_per_session = total_duration / session_count if session_count > 0 else 0
        
        return {
            'host_id': host_id,
            'time_period_days': time_period_days,
            'session_count': session_count,
            'total_viewers': total_viewers,
            'total_duration_seconds': total_duration,
            'avg_viewers_per_session': avg_viewers_per_session,
            'avg_duration_per_session': avg_duration_per_session,
            'host_rewards': host_totals,
            'formatted_host_rewards': {token: self._format_signed(host_totals[token], precision=10) for token in self.tokens}
        }
    
    def compute_viewer_economics(self, viewer_id: int, time_period_days: int = 30) -> Dict[str, Any]:
        """
        Compute economics for a specific viewer over a time period.
        
        Args:
            viewer_id: Viewer user ID
            time_period_days: Number of days to analyze
            
        Returns:
            Dictionary with viewer's economic activity
        """
        # Get viewer's session participations
        participations = self._get_viewer_participations(viewer_id, time_period_days)
        
        # Aggregate viewer economics
        viewer_totals = {token: 0.0 for token in self.tokens}
        sessions_watched = 0
        total_watch_time = 0.0
        interaction_counts = {'love': 0, 'boost': 0, 'tip': 0}
        
        for participation in participations:
            # Get session details
            session = self._get_live_session(participation.session_id)
            if not session:
                continue
            
            # Calculate watch time
            watch_time = self._calculate_participation_duration(participation)
            total_watch_time += watch_time
            
            # Estimate interactions based on watch time
            estimated_interactions = self._estimate_interactions_from_watch_time(watch_time)
            
            # Accumulate interaction counts
            for action, count in estimated_interactions.items():
                interaction_counts[action] += count
                
                # Use kernel to compute rewards
                delta = self.kernel.compute_delta(action, count)
                for token in self.tokens:
                    viewer_totals[token] += float(delta['viewer'][token])
            
            sessions_watched += 1
        
        return {
            'viewer_id': viewer_id,
            'time_period_days': time_period_days,
            'sessions_watched': sessions_watched,
            'total_watch_time_seconds': total_watch_time,
            'interaction_counts': interaction_counts,
            'viewer_rewards': viewer_totals,
            'formatted_viewer_rewards': {token: self._format_signed(viewer_totals[token], precision=10) for token in self.tokens}
        }
    
    # Helper methods
    
    def _get_live_session(self, session_id: int):
        """Get live session by ID."""
        from models import LiveSession
        return LiveSession.query.get(session_id)
    
    def _get_session_interactions(self, session_id: int) -> List[Any]:
        """Get interactions for a specific session."""
        # This would query the blockchain or interaction logs
        # For now, return empty list as placeholder
        return []
    
    def _compute_session_economics(self, session: Any, interactions: List[Any]) -> Dict[str, Any]:
        """Compute economics for a single session."""
        session_duration = self._calculate_session_duration(session.start_time, session.ended_at)
        
        # Estimate interactions from session data
        interaction_counts = self._estimate_interaction_counts(session.viewers_count, session_duration)
        
        # Compute rewards using kernel
        total_rewards = {role: {token: 0.0 for token in self.tokens} for role in self.roles}
        
        for action, count in interaction_counts.items():
            delta = self.kernel.compute_delta(action, count)
            for role in self.roles:
                for token in self.tokens:
                    total_rewards[role][token] += float(delta[role][token])
        
        return {
            'session_id': session.id,
            'duration_seconds': session_duration,
            'viewers_count': session.viewers_count or 0,
            'interaction_counts': interaction_counts,
            'rewards': total_rewards,
            'host_rewards': total_rewards['host'],
            'viewer_rewards': total_rewards['viewer']
        }
    
    def _get_recent_sessions(self, limit: int) -> List[Tuple]:
        """Get recent live sessions with viewer data."""
        sql = """
        SELECT
            ls.id as session_id,
            ls.title as session_title,
            ls.is_active as session_active,
            ls.viewers_count as session_viewers,
            ls.start_time as session_start,
            ls.ended_at as session_end,
            ls.created_at as session_created,
            lsv.user_id as viewer_id,
            ls.host_id,
            host.username as host_username,
            host.id as host_id_duplicate
        FROM live_session ls
        INNER JOIN user host ON host.id = ls.host_id
        LEFT JOIN live_session_view lsv ON lsv.session_id = ls.id
        ORDER BY ls.start_time DESC
        LIMIT ?
        """
        
        result = self.db.session.execute(text(sql), (limit,)).fetchall()
        return result
    
    def _calculate_session_duration(self, start_time, end_time) -> float:
        """Calculate session duration in seconds."""
        if start_time and end_time:
            return float((end_time - start_time).total_seconds())
        elif start_time:
            return float((datetime.utcnow() - start_time).total_seconds())
        return 0.0
    
    def _estimate_interaction_counts(self, viewers_count: int, duration_seconds: float) -> Dict[str, int]:
        """Estimate interaction counts based on viewers and duration."""
        if viewers_count is None or duration_seconds <= 0:
            return {'love': 0, 'boost': 0, 'tip': 0}
        
        # Base interaction rate: 1 interaction per viewer per minute
        estimated_interactions = int(viewers_count) * int(duration_seconds / 60)
        
        # Distribute across action types
        love_count = int(estimated_interactions * 0.6)  # 60% love
        boost_count = int(estimated_interactions * 0.3)  # 30% boost
        tip_count = int(estimated_interactions * 0.1)    # 10% tip
        
        return {'love': love_count, 'boost': boost_count, 'tip': tip_count}
    
    def _estimate_interactions_from_watch_time(self, watch_time_seconds: float) -> Dict[str, int]:
        """Estimate interactions from individual watch time."""
        # Individual interaction rate: 1 interaction per 5 minutes of watching
        estimated_interactions = int(watch_time_seconds / 300)
        
        return {
            'love': int(estimated_interactions * 0.6),
            'boost': int(estimated_interactions * 0.3),
            'tip': int(estimated_interactions * 0.1)
        }
    
    def _get_viewer_username(self, viewer_id) -> Optional[str]:
        """Get username for viewer ID."""
        if viewer_id:
            viewer_user = self._get_user_by_id(viewer_id)
            if viewer_user:
                return viewer_user.username
        return None
    
    def _get_user_by_id(self, user_id):
        """Get user by ID."""
        from models import User
        return User.query.get(user_id)
    
    def _format_sia_totals(self, sia_totals: Dict, sia_audience_totals: Dict) -> Dict[str, Dict[str, str]]:
        """Format SIA totals for display."""
        formatted = {
            role: {token: self._format_signed(amount, precision=10) for token, amount in sia_totals[role].items()}
            for role in self.roles
        }
        formatted["audience"] = {
            token: self._format_signed(sia_audience_totals[token], precision=10)
            for token in self.tokens
        }
        return formatted
    
    def _format_sia_breakdown(self, sia_breakdown: Dict) -> Dict[str, Any]:
        """Format SIA breakdown for display."""
        return {
            action: {
                "count": data["count"],
                "viewer_host": {
                    token: self._format_signed(data["viewer"].get(token, 0.0) + data["host"].get(token, 0.0), precision=10)
                    for token in self.tokens
                },
                "viewer": {token: self._format_signed(value, precision=10) for token, value in data["viewer"].items()},
                "host": {token: self._format_signed(value, precision=10) for token, value in data["host"].items()},
            }
            for action, data in sia_breakdown.items()
        }
    
    def _calculate_multiplier_distribution(self, sessions_data: List[Tuple]) -> Dict[int, int]:
        """Calculate distribution of multipliers (placeholder)."""
        # This would normally calculate actual multiplier distribution
        # For now, return placeholder distribution
        total_sessions = len(sessions_data)
        return {
            1: int(total_sessions * 0.7),  # 70% x1
            3: int(total_sessions * 0.2),  # 20% x3
            5: int(total_sessions * 0.07), # 7% x5
            8: int(total_sessions * 0.02), # 2% x8
            13: int(total_sessions * 0.01) # 1% x13
        }
    
    def _format_signed(self, value: float, precision: int = 10) -> str:
        """Format signed number with precision."""
        if value >= 0:
            return f"+{round(value, precision)}"
        else:
            return f"{round(value, precision)}"
    
    def _get_host_sessions(self, host_id: int, time_period_days: int) -> List[Any]:
        """Get host's sessions in time period."""
        from models import LiveSession
        from datetime import datetime, timedelta
        
        start_date = datetime.utcnow() - timedelta(days=time_period_days)
        return (
            LiveSession.query
            .filter_by(host_id=host_id)
            .filter(LiveSession.start_time >= start_date)
            .order_by(LiveSession.start_time.desc())
            .all()
        )
    
    def _get_viewer_participations(self, viewer_id: int, time_period_days: int) -> List[Any]:
        """Get viewer's session participations in time period."""
        from models import LiveSessionView
        from datetime import datetime, timedelta
        
        start_date = datetime.utcnow() - timedelta(days=time_period_days)
        return (
            LiveSessionView.query
            .filter_by(user_id=viewer_id)
            .filter(LiveSessionView.joined_at >= start_date)
            .order_by(LiveSessionView.joined_at.desc())
            .all()
        )
    
    def _calculate_participation_duration(self, participation: Any) -> float:
        """Calculate duration of viewer participation."""
        if participation.left_at and participation.joined_at:
            return float((participation.left_at - participation.joined_at).total_seconds())
        elif participation.joined_at:
            return float((datetime.utcnow() - participation.joined_at).total_seconds())
        return 0.0
