"""
Flask Routes for Live Session Viewer Database Operations - FIXED VERSION
Fixes the circular import issue by using a Blueprint
"""

from flask import Blueprint, request, jsonify, session, current_app
from flask_login import login_required, current_user
from datetime import datetime, timezone
from blockchain_models import LiveSession, LiveSessionView, User
from extensions import db
from live_session_duration_manager import validate_session_access

# Create blueprint
live_session_viewer_bp = Blueprint('live_session_viewer', __name__)

@live_session_viewer_bp.route('/api/live-session/add-viewer', methods=['POST'])
@login_required
def add_viewer_to_session():
    """Add a viewer to a live session"""
    try:
        data = request.get_json()
        session_id = data.get('session_id')
        user_id = data.get('user_id')
        
        if not session_id or not user_id:
            return jsonify({'error': 'Missing session_id or user_id'}), 400
        
        # Validate session access (check duration limit)
        can_access, live_session, error_message = validate_session_access(session_id, user_id)
        if not can_access:
            return jsonify({'error': error_message}), 404
        
        # Check if viewer already exists
        existing_viewer = LiveSessionView.query.filter_by(
            session_id=session_id, 
            user_id=user_id
        ).first()
        
        if existing_viewer:
            return jsonify({
                'success': True,
                'viewer_id': existing_viewer.id,
                'message': 'Viewer already in session',
                'already_exists': True
            })
        
        # Add new viewer
        new_viewer = LiveSessionView(
            session_id=session_id,
            user_id=user_id,
            seconds_viewed=0.0,
            created_at=datetime.now(timezone.utc)
        )
        
        db.session.add(new_viewer)
        
        # Economics + pending watchtime pool (required for blockchain mint on leave/end)
        try:
            from live_session_economics import initialize_viewer_resources

            initialize_viewer_resources(session_id, user_id, is_host=False)
        except Exception as init_exc:
            current_app.logger.warning("Viewer resource init skipped: %s", init_exc)
        
        # Update session viewer count
        live_session.viewers_count = LiveSessionView.query.filter_by(session_id=session_id).count()
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'viewer_id': new_viewer.id,
            'message': 'Viewer added successfully',
            'session_viewers': live_session.viewers_count
        })
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Error adding viewer to session: {e}")
        return jsonify({'error': f'Database error: {str(e)}'}), 500

@live_session_viewer_bp.route('/api/live-session/update-view-time', methods=['POST'])
@login_required
def update_viewer_watch_time():
    """Update viewer's watched time"""
    try:
        data = request.get_json()
        viewer_id = data.get('viewer_id')
        additional_seconds = data.get('seconds_viewed', 0)
        
        if not viewer_id:
            return jsonify({'error': 'Missing viewer_id'}), 400
        
        # Find viewer record
        viewer = LiveSessionView.query.filter_by(id=viewer_id).first()
        if not viewer:
            return jsonify({'error': 'Viewer not found'}), 404
        
        # Update watch time
        viewer.seconds_viewed = (viewer.seconds_viewed or 0) + float(additional_seconds)
        viewer.last_watched_at = datetime.now(timezone.utc)
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'seconds_viewed': viewer.seconds_viewed,
            'message': 'Watch time updated'
        })
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Error updating viewer watch time: {e}")
        return jsonify({'error': f'Database error: {str(e)}'}), 500

@live_session_viewer_bp.route('/api/live-session/remove-viewer', methods=['POST'])
@login_required
def remove_viewer_from_session():
    """Remove viewer from session"""
    try:
        data = request.get_json()
        session_id = data.get('session_id')
        user_id = data.get('user_id')
        final_seconds = data.get('final_seconds_viewed')
        
        if not session_id or not user_id:
            return jsonify({'error': 'Missing session_id or user_id'}), 400
        
        # Find and remove viewer
        viewer = LiveSessionView.query.filter_by(
            session_id=session_id,
            user_id=user_id
        ).first()
        
        if not viewer:
            return jsonify({'error': 'Viewer not found in session'}), 404
        
        # Update final watch time if provided
        if final_seconds is not None:
            viewer.seconds_viewed = float(final_seconds)
            viewer.last_watched_at = datetime.now(timezone.utc)

        try:
            from live_session_economics import (
                flush_pending_watchtime_for_user,
                update_viewer_resources,
            )

            flush_pending_watchtime_for_user(session_id, user_id, flush=True)
            update_viewer_resources(
                session_id,
                user_id,
                is_disconnect=True,
                create_block=False,
            )
        except Exception as eco_exc:
            current_app.logger.warning(
                "Watchtime flush on remove-viewer failed session=%s user=%s: %s",
                session_id,
                user_id,
                eco_exc,
            )
        
        db.session.delete(viewer)
        
        # Update session viewer count
        live_session = LiveSession.query.filter_by(id=session_id).first()
        if live_session:
            live_session.viewers_count = LiveSessionView.query.filter_by(session_id=session_id).count()
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Viewer removed successfully',
            'final_seconds_viewed': viewer.seconds_viewed
        })
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Error removing viewer from session: {e}")
        return jsonify({'error': f'Database error: {str(e)}'}), 500

@live_session_viewer_bp.route('/api/live-session/refresh', methods=['POST'])
@login_required
def refresh_session_watchtime():
    """Flush pending watchtime events on page refresh"""
    try:
        data = request.get_json()
        session_id = data.get('session_id')
        user_id = data.get('user_id')
        
        if not session_id or not user_id:
            return jsonify({'error': 'Missing session_id or user_id'}), 400
        
        # Validate session access (check duration limit)
        can_access, live_session, error_message = validate_session_access(session_id, user_id)
        if not can_access:
            return jsonify({'error': error_message}), 404
        
        # Flush pending watch events for this session
        from live_session_economics import flush_all_pending_watchtime_for_session

        committed = flush_all_pending_watchtime_for_session(session_id)
        db.session.commit()

        return jsonify({
            'success': True,
            'message': 'Watchtime events flushed on refresh',
            'session_id': session_id,
            'blocks_committed': committed,
        })
        
    except Exception as e:
        current_app.logger.error(f"Error in session refresh: {e}")
        return jsonify({'error': f'Database error: {str(e)}'}), 500

@live_session_viewer_bp.route('/api/live-session/<int:session_id>/blockchain', methods=['GET'])
@login_required
def get_live_session_blockchain(session_id):
    """Get filtered blockchain data for a live session"""
    try:
        # Validate session access (check duration limit)
        can_access, live_session, error_message = validate_session_access(session_id, current_user.id)
        if not can_access:
            return jsonify({'error': error_message}), 404
        
        # Get section parameter
        section = request.args.get('section', 'scoreboard')
        valid_sections = ['musicchain_stream', 'musicchain', 'stream', 'scoreboard']
        if section not in valid_sections:
            return jsonify({'error': f'Invalid section. Must be one of: {valid_sections}'}), 400
        
        # Get filtered blockchain data
        from live_session_blockchain_filter import filter_live_session_blocks
        blockchain_data = filter_live_session_blocks(section, session_id)
        
        return jsonify({
            'success': True,
            'session_id': session_id,
            'section': section,
            'blockchain_data': blockchain_data,
            'total_blocks': len(blockchain_data)
        })
        
    except Exception as e:
        current_app.logger.error(f"Error getting live session blockchain: {e}")
        return jsonify({'error': f'Database error: {str(e)}'}), 500

@live_session_viewer_bp.route('/api/live-session/heartbeat', methods=['POST'])
@login_required
def viewer_heartbeat():
    """Keep viewer connection alive"""
    try:
        data = request.get_json()
        session_id = data.get('session_id')
        user_id = data.get('user_id')
        
        if not session_id or not user_id:
            return jsonify({'error': 'Missing session_id or user_id'}), 400
        
        # Find viewer and update last watched time
        viewer = LiveSessionView.query.filter_by(
            session_id=session_id,
            user_id=user_id
        ).first()
        
        if not viewer:
            return jsonify({'error': 'Viewer not found'}), 404
        
        viewer.last_watched_at = datetime.now(timezone.utc)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Heartbeat received',
            'timestamp': viewer.last_watched_at.isoformat()
        })
        
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f"Error in viewer heartbeat: {e}")
        return jsonify({'error': f'Database error: {str(e)}'}), 500

@live_session_viewer_bp.route('/api/live-session/viewer-count/<int:session_id>', methods=['GET'])
def get_viewer_count(session_id):
    """Get current viewer count for a session"""
    try:
        # Validate session access (check duration limit)
        can_access, live_session, error_message = validate_session_access(session_id)
        
        if not live_session:
            return jsonify({'error': 'Session not found'}), 404
            
        if not can_access:
            # Return viewer count but indicate session has ended
            viewer_count = LiveSessionView.query.filter_by(session_id=session_id).count()
            return jsonify({
                'success': True,
                'session_id': session_id,
                'viewer_count': viewer_count,
                'session_viewers': live_session.viewers_count,
                'session_status': 'ended',
                'message': error_message
            })
        
        # Count viewers
        viewer_count = LiveSessionView.query.filter_by(session_id=session_id).count()
        
        return jsonify({
            'success': True,
            'session_id': session_id,
            'viewer_count': viewer_count,
            'session_viewers': live_session.viewers_count,
            'session_status': 'active'
        })
        
    except Exception as e:
        current_app.logger.error(f"Error getting viewer count: {e}")
        return jsonify({'error': f'Database error: {str(e)}'}), 500

@live_session_viewer_bp.route('/api/live-session/session-info/<int:session_id>', methods=['GET'])
def get_session_info(session_id):
    """Get detailed session info including viewers"""
    try:
        from live_session_duration_manager import get_session_status_with_duration
        
        # Get session status with duration information
        session_status = get_session_status_with_duration(session_id)
        
        if not session_status.get('exists'):
            return jsonify({'error': 'Session not found'}), 404
            
        # Get session object
        live_session = db.session.get(LiveSession, session_id)
        if not live_session:
            return jsonify({'error': 'Session not found'}), 404
        
        # Get viewers with user info
        viewers = db.session.query(
            LiveSessionView.id,
            LiveSessionView.seconds_viewed,
            LiveSessionView.created_at,
            LiveSessionView.last_watched_at,
            User.username,
            User.id.label('user_id')
        ).join(User, LiveSessionView.user_id == User.id)\
         .filter(LiveSessionView.session_id == session_id)\
         .all()
        
        viewer_data = []
        for viewer in viewers:
            viewer_data.append({
                'viewer_id': viewer.id,
                'user_id': viewer.user_id,
                'username': viewer.username,
                'seconds_viewed': float(viewer.seconds_viewed or 0),
                'joined_at': viewer.created_at.isoformat(),
                'last_watched_at': viewer.last_watched_at.isoformat()
            })
        
        return jsonify({
            'success': True,
            'session': {
                'id': live_session.id,
                'title': live_session.title,
                'host_id': live_session.host_id,
                'is_active': live_session.is_active,
                'viewers_count': live_session.viewers_count,
                'created_at': live_session.created_at.isoformat(),
                'start_time': live_session.start_time.isoformat() if live_session.start_time else None,
                'ended_at': live_session.ended_at.isoformat() if live_session.ended_at else None
            },
            'viewers': viewer_data,
            'viewer_count': len(viewer_data),
            'duration_info': session_status  # Add duration status information
        })
        
    except Exception as e:
        current_app.logger.error(f"Error getting session info: {e}")
        return jsonify({'error': f'Database error: {str(e)}'}), 500

@live_session_viewer_bp.route('/api/live-session/debug-db', methods=['GET'])
@login_required
def debug_live_session_db():
    """Debug database connection and tables"""
    try:
        # Test database connection
        db.session.execute("SELECT 1")
        
        # Check tables exist
        tables = db.session.execute("""
            SELECT table_name FROM information_schema.tables 
            WHERE table_schema = DATABASE()
            AND table_name IN ('live_session', 'live_session_view', 'user')
        """).fetchall()
        
        table_names = [table[0] for table in tables]
        
        # Get table stats
        stats = {}
        
        if 'live_session' in table_names:
            active_sessions = LiveSession.query.filter_by(is_active=True).count()
            total_sessions = LiveSession.query.count()
            stats['live_session'] = {
                'exists': True,
                'total_sessions': total_sessions,
                'active_sessions': active_sessions
            }
        
        if 'live_session_view' in table_names:
            total_viewers = LiveSessionView.query.count()
            stats['live_session_view'] = {
                'exists': True,
                'total_viewers': total_viewers
            }
        
        if 'user' in table_names:
            total_users = User.query.count()
            stats['user'] = {
                'exists': True,
                'total_users': total_users
            }
        
        return jsonify({
            'success': True,
            'database_connected': True,
            'tables': table_names,
            'stats': stats,
            'message': 'Database connection successful'
        })
        
    except Exception as e:
        current_app.logger.error(f"Database debug error: {e}")
        return jsonify({
            'success': False,
            'database_connected': False,
            'error': str(e),
            'message': 'Database connection failed'
        }), 500

print("✅ Live Session Viewer Database Routes loaded (FIXED VERSION)")
