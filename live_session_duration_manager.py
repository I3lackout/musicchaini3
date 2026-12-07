"""
Live Session Duration Management
Handles 301-minute maximum duration limit for live sessions
"""

from datetime import datetime, timedelta
from flask import current_app
from blockchain_models import LiveSession
from extensions import db

# Maximum session duration in minutes
MAX_SESSION_DURATION_MINUTES = 301

def check_session_duration_limit(session_id):
    """
    Check if a live session has exceeded the 301-minute duration limit
    and automatically end it if it has.
    
    Args:
        session_id: ID of the live session to check
        
    Returns:
        tuple: (is_expired, session, remaining_minutes)
            - is_expired: bool - True if session has exceeded limit
            - session: LiveSession object or None
            - remaining_minutes: float - Minutes remaining until expiry (negative if expired)
    """
    try:
        session = db.session.get(LiveSession, session_id)
        if not session:
            return False, None, 0
            
        if not session.is_active or not session.start_time:
            return False, session, 0
            
        # Calculate session duration
        now = datetime.utcnow()
        session_duration = now - session.start_time
        duration_minutes = session_duration.total_seconds() / 60
        
        # Check if exceeded limit
        is_expired = duration_minutes > MAX_SESSION_DURATION_MINUTES
        remaining_minutes = MAX_SESSION_DURATION_MINUTES - duration_minutes
        
        # Auto-end session if expired
        if is_expired and session.is_active:
            current_app.logger.info(f"⏰ Session {session_id} auto-ended after {duration_minutes:.1f} minutes (limit: {MAX_SESSION_DURATION_MINUTES})")

            try:
                from live_session_economics import finalize_live_session_viewers
                finalized = finalize_live_session_viewers(session_id)
                if finalized:
                    current_app.logger.info(
                        "Finalized watchtime for %s viewer(s) on session %s expiry",
                        finalized,
                        session_id,
                    )
            except Exception as finalize_exc:
                current_app.logger.warning(
                    "Failed to finalize viewers on session %s expiry: %s",
                    session_id,
                    finalize_exc,
                )
            
            # End the session
            session.is_active = False
            session.ended_at = now
            session.is_live = False
            session.pipeline_status = "deactivated"
            
            # Clean up viewers
            from blockchain_models import LiveSessionView
            LiveSessionView.query.filter_by(session_id=session_id).delete()
            
            db.session.commit()
            
            # Create final host summary blockchain block
            try:
                from live_session_blockchain import create_live_session_host_summary_block
                
                # Create the host summary block using the blockchain function
                summary_block = create_live_session_host_summary_block(session_id, session.host_id)
                if summary_block:
                    current_app.logger.info(f"✅ Created auto-end live session host summary block: {summary_block.index}")
                else:
                    current_app.logger.warning("⚠️ Failed to create auto-end live session host summary block")
            except Exception as summary_exc:
                current_app.logger.warning("⚠️ Failed to create auto-end host summary block: %s", summary_exc)
            
            current_app.logger.info(f"✅ Session {session_id} successfully ended due to duration limit")
            
        return is_expired, session, remaining_minutes
        
    except Exception as e:
        current_app.logger.error(f"❌ Error checking session duration limit for session {session_id}: {e}")
        return False, None, 0

def get_session_status_with_duration(session_id):
    """
    Get session status including duration information
    
    Args:
        session_id: ID of the live session
        
    Returns:
        dict: Session status with duration info
    """
    try:
        is_expired, session, remaining_minutes = check_session_duration_limit(session_id)
        
        if not session:
            return {
                'exists': False,
                'status': 'not_found'
            }
            
        if not session.is_active or is_expired:
            return {
                'exists': True,
                'status': 'ended',
                'ended_at': session.ended_at.isoformat() if session.ended_at else None,
                'duration_exceeded': is_expired,
                'title': session.title
            }
            
        # Calculate current duration
        now = datetime.utcnow()
        if session.start_time:
            duration_minutes = (now - session.start_time).total_seconds() / 60
        else:
            duration_minutes = 0
            
        return {
            'exists': True,
            'status': 'active',
            'duration_minutes': duration_minutes,
            'remaining_minutes': remaining_minutes,
            'max_duration_minutes': MAX_SESSION_DURATION_MINUTES,
            'start_time': session.start_time.isoformat() if session.start_time else None,
            'title': session.title,
            'viewer_count': session.viewers_count or 0
        }
        
    except Exception as e:
        current_app.logger.error(f"❌ Error getting session status with duration for session {session_id}: {e}")
        return {
            'exists': False,
            'status': 'error',
            'error': str(e)
        }

def cleanup_expired_sessions():
    """
    Clean up all active sessions that have exceeded the duration limit
    This function can be called periodically (e.g., by a scheduled job)
    
    Returns:
        int: Number of sessions that were ended
    """
    try:
        # Get all active sessions
        active_sessions = LiveSession.query.filter_by(is_active=True).all()
        ended_count = 0
        
        for session in active_sessions:
            is_expired, _, _ = check_session_duration_limit(session.id)
            if is_expired:
                ended_count += 1
                
        if ended_count > 0:
            current_app.logger.info(f"🧹 Cleaned up {ended_count} expired live sessions")
            
        return ended_count
        
    except Exception as e:
        current_app.logger.error(f"❌ Error cleaning up expired sessions: {e}")
        return 0

def validate_session_access(session_id, user_id=None):
    """
    Validate if a user can access a live session (check duration limit)
    
    Args:
        session_id: ID of the live session
        user_id: Optional user ID for logging
        
    Returns:
        tuple: (can_access, session, error_message)
    """
    try:
        is_expired, session, remaining_minutes = check_session_duration_limit(session_id)
        
        if not session:
            return False, None, "Session not found"
            
        if is_expired or not session.is_active:
            return False, session, "This live session has ended (maximum duration exceeded)"
            
        if remaining_minutes <= 10:  # Warn if less than 10 minutes remaining
            current_app.logger.warning(f"⚠️ Session {session_id} has only {remaining_minutes:.1f} minutes remaining")
            
        return True, session, None
        
    except Exception as e:
        current_app.logger.error(f"❌ Error validating session access for session {session_id}: {e}")
        return False, None, f"Error validating session access: {str(e)}"
