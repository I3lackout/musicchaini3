"""
Extended admin routes module
Handles advanced admin functionality, moderation, and system management
"""

from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash
from flask_login import login_required, current_user
from datetime import datetime, timedelta
from sqlalchemy import func, and_, or_

from blockchain_models import db, User, Track, AdvertisingCampaign, Advertiser, TradeOffer, Trade

# Create blueprint
admin_extended_bp = Blueprint('admin_extended', __name__, url_prefix='/admin')


@admin_extended_bp.route('/claim/genesis', methods=['POST'])
@login_required
def claim_genesis_itc():
    """Claim ITC genesis reward"""
    try:
        if not current_user.is_authenticated:
            return jsonify({'error': 'Authentication required'}), 401
        
        # Check if user has already claimed genesis reward
        if hasattr(current_user, 'genesis_claimed') and current_user.genesis_claimed:
            return jsonify({'error': 'Genesis reward already claimed'}), 400
        
        # Claim genesis reward logic
        from blockchain_models import blockchain
        success, message = blockchain.claim_itc_genesis_reward(current_user)
        
        if success:
            # Mark as claimed
            current_user.genesis_claimed = True
            current_user.genesis_claimed_at = datetime.utcnow()
            db.session.commit()
            
            flash(message, 'success')
            return jsonify({'success': True, 'message': message})
        else:
            flash(message, 'error')
            return jsonify({'error': message})
            
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@admin_extended_bp.route('/system/overview', methods=['GET'])
@login_required
def system_overview():
    """System overview dashboard"""
    try:
        if not current_user.is_admin:
            return jsonify({'error': 'Admin access required'}), 403
        
        # Get system statistics
        stats = {
            'total_users': User.query.filter(User.is_deleted == False).count(),
            'active_users': User.query.filter(
                and_(User.is_deleted == False, User.last_login >= datetime.utcnow() - timedelta(days=30))
            ).count(),
            'total_tracks': Track.query.filter(Track.is_deleted == False).count(),
            'active_campaigns': AdvertisingCampaign.query.filter(AdvertisingCampaign.is_active == True).count(),
            'pending_trades': TradeOffer.query.filter(TradeOffer.status == 'open').count(),
            'system_uptime': get_system_uptime(),
            'database_size': get_database_size(),
            'memory_usage': get_memory_usage()
        }
        
        return render_template(
            'admin_system_overview.html',
            title='System Overview',
            stats=stats
        )
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@admin_extended_bp.route('/moderation/users', methods=['GET'])
@login_required
def moderate_users():
    """User moderation dashboard"""
    try:
        if not current_user.is_admin:
            return jsonify({'error': 'Admin access required'}), 403
        
        # Get user moderation data
        page = request.args.get('page', 1, type=int)
        per_page = 20
        search = request.args.get('search', '').strip()
        
        # Build query
        query = User.query
        
        if search:
            query = query.filter(
                or_(
                    User.username.ilike(f'%{search}%'),
                    User.email.ilike(f'%{search}%'),
                    User.display_name.ilike(f'%{search}%')
                )
            )
        
        # Get pagination
        total_users = query.count()
        users = query.offset((page - 1) * per_page).limit(per_page).all()
        total_pages = (total_users + per_page - 1) // per_page
        
        return render_template(
            'admin_moderate_users.html',
            title='User Moderation',
            users=users,
            page=page,
            total_pages=total_pages,
            total_users=total_users,
            search=search
        )
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@admin_extended_bp.route('/moderation/tracks', methods=['GET'])
@login_required
def moderate_tracks():
    """Track moderation dashboard"""
    try:
        if not current_user.is_admin:
            return jsonify({'error': 'Admin access required'}), 403
        
        # Get track moderation data
        page = request.args.get('page', 1, type=int)
        per_page = 20
        search = request.args.get('search', '').strip()
        status_filter = request.args.get('status', 'all')
        
        # Build query
        query = Track.query
        
        if search:
            query = query.filter(
                or_(
                    Track.title.ilike(f'%{search}%'),
                    Track.artistname.ilike(f'%{search}%'),
                    Track.genre.ilike(f'%{search}%')
                )
            )
        
        if status_filter != 'all':
            if status_filter == 'flagged':
                query = query.filter(Track.is_flagged == True)
            elif status_filter == 'deleted':
                query = query.filter(Track.is_deleted == True)
            else:
                query = query.filter(Track.is_deleted == False)
        
        # Get pagination
        total_tracks = query.count()
        tracks = query.offset((page - 1) * per_page).limit(per_page).all()
        total_pages = (total_tracks + per_page - 1) // per_page
        
        return render_template(
            'admin_moderate_tracks.html',
            title='Track Moderation',
            tracks=tracks,
            page=page,
            total_pages=total_pages,
            total_tracks=total_tracks,
            search=search,
            status_filter=status_filter
        )
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@admin_extended_bp.route('/moderation/comments', methods=['GET'])
@login_required
def moderate_comments():
    """Comment moderation dashboard"""
    try:
        if not current_user.is_admin:
            return jsonify({'error': 'Admin access required'}), 403
        
        # Get comment moderation data
        page = request.args.get('page', 1, type=int)
        per_page = 20
        search = request.args.get('search', '').strip()
        status_filter = request.args.get('status', 'all')
        
        # Get comments (mock data - would come from actual comment model)
        comments = [
            {
                'id': 1,
                'content': 'Great track!',
                'author': 'user1',
                'track_title': 'Sample Track',
                'created_at': datetime.utcnow() - timedelta(hours=2),
                'is_flagged': True,
                'flag_reason': 'Inappropriate content'
            },
            {
                'id': 2,
                'content': 'Love this song',
                'author': 'user2',
                'track_title': 'Another Track',
                'created_at': datetime.utcnow() - timedelta(hours=5),
                'is_flagged': False,
                'flag_reason': None
            }
        ]
        
        # Apply filters
        if search:
            comments = [c for c in comments if search.lower() in c['content'].lower()]
        
        if status_filter != 'all':
            if status_filter == 'flagged':
                comments = [c for c in comments if c.get('is_flagged', False)]
            elif status_filter == 'approved':
                comments = [c for c in comments if not c.get('is_flagged', False)]
        
        # Get pagination
        total_comments = len(comments)
        start_idx = (page - 1) * per_page
        end_idx = start_idx + per_page
        paginated_comments = comments[start_idx:end_idx]
        total_pages = (total_comments + per_page - 1) // per_page
        
        return render_template(
            'admin_moderate_comments.html',
            title='Comment Moderation',
            comments=paginated_comments,
            page=page,
            total_pages=total_pages,
            total_comments=total_comments,
            search=search,
            status_filter=status_filter
        )
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@admin_extended_bp.route('/moderation/trades', methods=['GET'])
@login_required
def moderate_trades():
    """Trade moderation dashboard"""
    try:
        if not current_user.is_admin:
            return jsonify({'error': 'Admin access required'}), 403
        
        # Get trade moderation data
        page = request.args.get('page', 1, type=int)
        per_page = 20
        status_filter = request.args.get('status', 'all')
        
        # Build query
        query = TradeOffer.query
        
        if status_filter != 'all':
            if status_filter == 'flagged':
                query = query.filter(TradeOffer.is_flagged == True)
            elif status_filter == 'suspicious':
                query = query.filter(TradeOffer.is_suspicious == True)
        
        # Get pagination
        total_trades = query.count()
        trades = query.offset((page - 1) * per_page).limit(per_page).all()
        total_pages = (total_trades + per_page - 1) // per_page
        
        return render_template(
            'admin_moderate_trades.html',
            title='Trade Moderation',
            trades=trades,
            page=page,
            total_pages=total_pages,
            total_trades=total_trades,
            status_filter=status_filter
        )
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@admin_extended_bp.route('/moderation/campaigns', methods=['GET'])
@login_required
def moderate_campaigns():
    """Advertising campaign moderation dashboard"""
    try:
        if not current_user.is_admin:
            return jsonify({'error': 'Admin access required'}), 403
        
        # Get campaign moderation data
        page = request.args.get('page', 1, type=int)
        per_page = 20
        status_filter = request.args.get('status', 'all')
        
        # Build query
        query = AdvertisingCampaign.query
        
        if status_filter != 'all':
            if status_filter == 'flagged':
                query = query.filter(AdvertisingCampaign.is_flagged == True)
            elif status_filter == 'suspended':
                query = query.filter(AdvertisingCampaign.is_active == False)
        
        # Get pagination
        total_campaigns = query.count()
        campaigns = query.offset((page - 1) * per_page).limit(per_page).all()
        total_pages = (total_campaigns + per_page - 1) // per_page
        
        return render_template(
            'admin_moderate_campaigns.html',
            title='Campaign Moderation',
            campaigns=campaigns,
            page=page,
            total_pages=total_pages,
            total_campaigns=total_campaigns,
            status_filter=status_filter
        )
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@admin_extended_bp.route('/api/user/<int:user_id>/ban', methods=['POST'])
@login_required
def ban_user(user_id):
    """Ban user account"""
    try:
        if not current_user.is_admin:
            return jsonify({'error': 'Admin access required'}), 403
        
        user = User.query.get(user_id)
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        data = request.get_json()
        reason = data.get('reason', '').strip()
        duration_days = int(data.get('duration_days', 7))

        try:
            from musicchain.core.privileged_membrane import enter_privileged_mutation

            enter_privileged_mutation(
                "user.ban",
                actor_user_id=int(current_user.id),
                subject_user_id=int(user.id),
                payload={"reason": reason, "duration_days": duration_days},
            )
        except PermissionError as exc:
            return jsonify({"error": str(exc)}), 403
        
        # Ban user
        user.is_banned = True
        user.banned_at = datetime.utcnow()
        user.banned_reason = reason
        user.banned_until = datetime.utcnow() + timedelta(days=duration_days)
        db.session.commit()

        try:
            from musicchain.core.trust_block_emitters import emit_user_banned

            emit_user_banned(int(user.id), reason=reason, duration_days=duration_days)
        except Exception:
            pass
        
        return jsonify({
            'success': True,
            'message': f'User {user.username} banned for {duration_days} days'
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@admin_extended_bp.route('/api/user/<int:user_id>/unban', methods=['POST'])
@login_required
def unban_user(user_id):
    """Unban user account"""
    try:
        if not current_user.is_admin:
            return jsonify({'error': 'Admin access required'}), 403
        
        user = User.query.get(user_id)
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        # Unban user
        user.is_banned = False
        user.banned_at = None
        user.banned_reason = None
        user.banned_until = None
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'User {user.username} unbanned'
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@admin_extended_bp.route('/api/track/<int:track_id>/approve', methods=['POST'])
@login_required
def approve_track(track_id):
    """Approve flagged track"""
    try:
        if not current_user.is_admin:
            return jsonify({'error': 'Admin access required'}), 403
        
        track = Track.query.get(track_id)
        if not track:
            return jsonify({'error': 'Track not found'}), 404
        
        # Approve track
        track.is_flagged = False
        track.flagged_reason = None
        track.approved_at = datetime.utcnow()
        track.approved_by = current_user.id
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Track {track.title} approved'
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@admin_extended_bp.route('/api/track/<int:track_id>/reject', methods=['POST'])
@login_required
def reject_track(track_id):
    """Reject flagged track"""
    try:
        if not current_user.is_admin:
            return jsonify({'error': 'Admin access required'}), 403
        
        track = Track.query.get(track_id)
        if not track:
            return jsonify({'error': 'Track not found'}), 404
        
        data = request.get_json()
        reason = data.get('reason', '').strip()
        
        # Reject track
        track.is_flagged = False
        track.flagged_reason = reason
        track.rejected_at = datetime.utcnow()
        track.rejected_by = current_user.id
        db.session.commit()

        try:
            owner_id = getattr(track, "user_id", None)
            if owner_id:
                from musicchain.core.trust_block_emitters import emit_track_rejected

                emit_track_rejected(int(owner_id), track_id=int(track.id), reason=reason)
        except Exception:
            pass
        
        return jsonify({
            'success': True,
            'message': f'Track {track.title} rejected: {reason}'
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@admin_extended_bp.route('/api/campaign/<int:campaign_id>/suspend', methods=['POST'])
@login_required
def suspend_campaign(campaign_id):
    """Suspend advertising campaign"""
    try:
        if not current_user.is_admin:
            return jsonify({'error': 'Admin access required'}), 403
        
        campaign = AdvertisingCampaign.query.get(campaign_id)
        if not campaign:
            return jsonify({'error': 'Campaign not found'}), 404
        
        # Suspend campaign
        campaign.is_active = False
        campaign.suspended_at = datetime.utcnow()
        campaign.suspended_by = current_user.id
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Campaign {campaign.title} suspended'
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


# Helper functions
def get_system_uptime():
    """Get system uptime"""
    import psutil
    return datetime.fromtimestamp(psutil.boot_time())


def get_database_size():
    """Get database size"""
    import os
    db_path = 'instance/musicchain.db'
    if os.path.exists(db_path):
        return os.path.getsize(db_path)
    return 0


def get_memory_usage():
    """Get memory usage"""
    import psutil
    memory = psutil.virtual_memory()
    return {
        'total': memory.total,
        'used': memory.used,
        'percent': memory.percent
    }
