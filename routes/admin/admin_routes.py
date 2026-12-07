"""
Admin Dashboard routes module
Handles administrative functions and dashboard views
"""

from functools import wraps

from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash
from flask_login import login_required, current_user
from datetime import datetime, timedelta
from sqlalchemy import func, text
from blockchain_models import db, User, Track, TInteraction, MusicChain

# Constants
iTHREE_COIN_CAP = 21000000

# Create blueprint
admin_bp = Blueprint('admin', __name__, url_prefix='/admin')

# Admin required decorator
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not getattr(current_user, 'is_admin', False):
            flash('Admin access required', 'error')
            return redirect(url_for('main.home'))
        return f(*args, **kwargs)
    return decorated_function

@admin_bp.route('/tokenomics')
@login_required
@admin_required
def get_tokenomics():
    """Get tokenomics data for admin dashboard"""
    total_users = User.query.count()
    total_itc = db.session.query(func.sum(User.itc_coins)).scalar() or 0
    total_mc = db.session.query(func.sum(User.mc_coins)).scalar() or 0
    return jsonify({
        "total_users": total_users,
        "total_itc_generated": total_itc,
        "total_mc_generated": total_mc,
        "max_itc_cap": iTHREE_COIN_CAP
    })


@admin_bp.route('/dashboard')
@login_required
@admin_required
def dashboard():
    """Main admin dashboard"""
    
    # Get basic stats
    total_users = User.query.count()
    total_tracks = Track.query.count()
    total_interactions = TInteraction.query.count()
    
    # Get recent stats
    today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    new_users_today = User.query.filter(User.created_at >= today).count()
    new_tracks_today = Track.query.filter(Track.uploaded_at >= today).count()
    
    # Get token stats
    total_itc = db.session.query(func.sum(User.itc_balance)).scalar() or 0
    total_mccc = db.session.query(func.sum(User.mccc_balance)).scalar() or 0
    
    musicchain = MusicChain.query.get(1)
    musicchain_balance = musicchain.musicchain_balance_itc if musicchain else 0
    
    return render_template(
        'admin/dashboard.html',
        stats={
            'total_users': total_users,
            'total_tracks': total_tracks,
            'total_interactions': total_interactions,
            'new_users_today': new_users_today,
            'new_tracks_today': new_tracks_today,
            'total_itc': float(total_itc),
            'total_mccc': float(total_mccc),
            'musicchain_balance': float(musicchain_balance)
        }
    )

@admin_bp.route('/users')
@login_required
@admin_required
def users():
    """User management page"""
    page = request.args.get('page', 1, type=int)
    per_page = 50
    
    users = User.query.order_by(User.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return render_template('admin/users.html', users=users)

@admin_bp.route('/user/<int:user_id>/edit', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_user(user_id):
    """Edit user details"""
    user = User.query.get_or_404(user_id)
    
    if request.method == 'POST':
        # Update user details
        user.username = request.form.get('username', user.username)
        user.artistname = request.form.get('artistname', user.artistname)
        user.genre = request.form.get('genre', user.genre)
        user.is_admin = request.form.get('is_admin') == 'on'
        
        # Balance changes go through append-only adjustment membrane (never silent overwrite)
        try:
            from musicchain.core.admin_adjustment import apply_admin_balance_adjustment

            apply_admin_balance_adjustment(
                target_user=user,
                actor_user=current_user,
                requested={
                    "itc_balance": request.form.get("itc_balance"),
                    "mccc_balance": request.form.get("mccc_balance"),
                },
                reason=f"Admin edit_user by {getattr(current_user, 'username', current_user.id)}",
            )
        except ValueError:
            flash('Invalid balance values', 'error')
            return redirect(url_for('admin.edit_user', user_id=user_id))
        except PermissionError as exc:
            flash(str(exc), 'error')
            return redirect(url_for('admin.edit_user', user_id=user_id))
        except Exception as exc:
            db.session.rollback()
            flash(f'Balance adjustment failed: {exc}', 'error')
            return redirect(url_for('admin.edit_user', user_id=user_id))
        
        db.session.commit()
        flash('User updated successfully', 'success')
        return redirect(url_for('admin.users'))
    
    return render_template('admin/edit_user.html', user=user)

@admin_bp.route('/tracks')
@login_required
@admin_required
def tracks():
    """Track management page"""
    page = request.args.get('page', 1, type=int)
    per_page = 50
    
    tracks = Track.query.order_by(Track.uploaded_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return render_template('admin/tracks.html', tracks=tracks)

@admin_bp.route('/system/health')
@login_required
@admin_required
def system_health():
    """System health monitoring"""
    try:
        # Database health
        db.session.execute(text('SELECT 1'))
        db_status = 'healthy'
    except Exception as e:
        db_status = f'unhealthy: {str(e)}'
    
    # Get system stats
    stats = {
        'database_status': db_status,
        'total_users': User.query.count(),
        'total_tracks': Track.query.count(),
        'server_uptime': 'Unknown',  # Would implement actual uptime tracking
        'memory_usage': 'Unknown',   # Would implement actual memory tracking
        'disk_usage': 'Unknown'      # Would implement actual disk tracking
    }
    
    return render_template('admin/system_health.html', stats=stats)

@admin_bp.route('/api/stats')
@login_required
@admin_required
def api_stats():
    """API endpoint for admin statistics"""
    try:
        # User growth over last 30 days
        thirty_days_ago = datetime.utcnow() - timedelta(days=30)
        user_growth = db.session.query(
            func.date(User.created_at).label('date'),
            func.count(User.id).label('count')
        ).filter(
            User.created_at >= thirty_days_ago
        ).group_by(func.date(User.created_at)).all()
        
        # Track uploads over last 30 days
        track_growth = db.session.query(
            func.date(Track.uploaded_at).label('date'),
            func.count(Track.id).label('count')
        ).filter(
            Track.uploaded_at >= thirty_days_ago
        ).group_by(func.date(Track.uploaded_at)).all()
        
        # Interaction activity over last 30 days
        interaction_activity = db.session.query(
            func.date(TInteraction.timestamp).label('date'),
            func.count(TInteraction.id).label('count')
        ).filter(
            TInteraction.timestamp >= thirty_days_ago
        ).group_by(func.date(TInteraction.timestamp)).all()
        
        return jsonify({
            'success': True,
            'user_growth': [{'date': str(row.date), 'count': row.count} for row in user_growth],
            'track_growth': [{'date': str(row.date), 'count': row.count} for row in track_growth],
            'interaction_activity': [{'date': str(row.date), 'count': row.count} for row in interaction_activity],
            'timestamp': datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@admin_bp.route('/logs')
@login_required
@admin_required
def logs():
    """View system logs"""
    # This would implement log viewing functionality
    return render_template('admin/logs.html')

@admin_bp.route('/settings', methods=['GET', 'POST'])
@login_required
@admin_required
def settings():
    """Admin settings page"""
    if request.method == 'POST':
        # Update admin settings
        # This would implement settings persistence
        flash('Settings updated successfully', 'success')
        return redirect(url_for('admin.settings'))
    
    return render_template('admin/settings.html')
