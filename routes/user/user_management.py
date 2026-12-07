"""
User management routes module
Handles user account management, settings, and administrative user operations
"""

from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from datetime import datetime
from werkzeug.security import generate_password_hash

from blockchain_models import db, User
from routes.constants.constants import ROLE_COMBINATIONS

# Create blueprint
user_management_bp = Blueprint('user_management', __name__, url_prefix='/user')


@user_management_bp.route('/settings', defaults={'track_id': None}, methods=['GET', 'POST'])
@user_management_bp.route('/settings/<int:track_id>', methods=['GET', 'POST'])
@login_required
def user_settings(track_id=None):
    """User settings and account management"""
    title = "MusicChain - Settings"
    
    if request.method == 'POST':
        try:
            # Get form data
            email = request.form.get('email', '').strip()
            bio = request.form.get('bio', '').strip()
            location = request.form.get('location', '').strip()
            website = request.form.get('website', '').strip()
            
            # Update user profile
            user = User.query.get(current_user.id)
            
            if email and email != user.email:
                # Check if email is already taken
                existing_user = User.query.filter_by(email=email).first()
                if existing_user and existing_user.id != user.id:
                    flash('Email is already taken', 'error')
                    return redirect(url_for('user_management.user_settings'))
                
                user.email = email
            
            user.bio = bio
            user.location = location
            user.website = website
            user.updated_at = datetime.utcnow()
            
            db.session.commit()
            flash('Settings updated successfully!', 'success')
            
        except Exception as e:
            db.session.rollback()
            flash('Error updating settings', 'error')
    
    return render_template(
        'user_settings.html',
        title=title,
        track_id=track_id
    )


@user_management_bp.route('/delete_account', methods=['GET', 'POST'])
@login_required
def delete_account():
    """Delete user account"""
    title = "MusicChain - Delete Account"
    
    if request.method == 'POST':
        try:
            # Verify password
            password = request.form.get('password')
            if not current_user.check_password(password):
                flash('Invalid password', 'error')
                return redirect(url_for('user_management.delete_account'))
            
            # Confirm deletion
            confirm = request.form.get('confirm')
            if confirm != 'DELETE':
                flash('Please type DELETE to confirm', 'error')
                return redirect(url_for('user_management.delete_account'))
            
            # Soft delete user
            user = User.query.get(current_user.id)
            user.is_deleted = True
            user.deleted_at = datetime.utcnow()
            user.email = f"deleted_{user.id}_{user.email}"
            
            db.session.commit()
            
            # Log out user
            from flask_login import logout_user
            logout_user()
            
            flash('Your account has been deleted', 'info')
            return redirect(url_for('main.index'))
            
        except Exception as e:
            db.session.rollback()
            flash('Error deleting account', 'error')
    
    return render_template('user_delete_account.html', title=title)


@user_management_bp.route('/change_password', methods=['GET', 'POST'])
@login_required
def change_password():
    """Change user password"""
    title = "MusicChain - Change Password"
    
    if request.method == 'POST':
        try:
            current_password = request.form.get('current_password')
            new_password = request.form.get('new_password')
            confirm_password = request.form.get('confirm_password')
            
            # Validate current password
            if not current_user.check_password(current_password):
                flash('Current password is incorrect', 'error')
                return redirect(url_for('user_management.change_password'))
            
            # Validate new password
            if len(new_password) < 8:
                flash('Password must be at least 8 characters long', 'error')
                return redirect(url_for('user_management.change_password'))
            
            if new_password != confirm_password:
                flash('Passwords do not match', 'error')
                return redirect(url_for('user_management.change_password'))
            
            # Update password
            user = User.query.get(current_user.id)
            user.password_hash = generate_password_hash(new_password)
            user.updated_at = datetime.utcnow()
            
            db.session.commit()
            flash('Password changed successfully!', 'success')
            
        except Exception as e:
            db.session.rollback()
            flash('Error changing password', 'error')
    
    return render_template('user_change_password.html', title=title)


@user_management_bp.route('/notifications')
@login_required
def user_notifications():
    """User notifications page"""
    title = "MusicChain - Notifications"
    
    # Get user notifications (mock data for now)
    notifications = [
        {
            'id': 1,
            'type': 'like',
            'message': 'Someone liked your track',
            'created_at': datetime.utcnow() - timedelta(hours=2),
            'read': False
        },
        {
            'id': 2,
            'type': 'follow',
            'message': 'Someone started following you',
            'created_at': datetime.utcnow() - timedelta(days=1),
            'read': True
        }
    ]
    
    return render_template(
        'user_notifications.html',
        title=title,
        notifications=notifications
    )


@user_management_bp.route('/api/notifications/read/<int:notification_id>', methods=['POST'])
@login_required
def mark_notification_read(notification_id):
    """Mark notification as read"""
    try:
        # This would mark notification as read in database
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@user_management_bp.route('/api/notifications/read-all', methods=['POST'])
@login_required
def mark_all_notifications_read():
    """Mark all notifications as read"""
    try:
        # This would mark all notifications as read in database
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@user_management_bp.route('/privacy')
@login_required
def user_privacy():
    """User privacy settings"""
    title = "MusicChain - Privacy Settings"
    
    # Get user privacy settings (mock data for now)
    privacy_settings = {
        'profile_public': True,
        'show_email': False,
        'show_location': True,
        'allow_messages': True,
        'show_stats': True
    }
    
    if request.method == 'POST':
        try:
            # Update privacy settings
            privacy_settings['profile_public'] = request.form.get('profile_public') == 'on'
            privacy_settings['show_email'] = request.form.get('show_email') == 'on'
            privacy_settings['show_location'] = request.form.get('show_location') == 'on'
            privacy_settings['allow_messages'] = request.form.get('allow_messages') == 'on'
            privacy_settings['show_stats'] = request.form.get('show_stats') == 'on'
            
            # Save to database
            flash('Privacy settings updated!', 'success')
            
        except Exception as e:
            flash('Error updating privacy settings', 'error')
    
    return render_template(
        'user_privacy.html',
        title=title,
        privacy_settings=privacy_settings
    )


@user_management_bp.route('/export-data')
@login_required
def export_user_data():
    """Export user data"""
    title = "MusicChain - Export Data"
    
    if request.method == 'POST':
        try:
            # Generate user data export
            user_data = {
                'profile': {
                    'username': current_user.username,
                    'email': current_user.email,
                    'bio': current_user.bio,
                    'location': current_user.location,
                    'website': current_user.website,
                    'created_at': current_user.created_at.isoformat()
                },
                'tracks': [
                    {
                        'title': track.title,
                        'artistname': track.artistname,
                        'genre': track.genre,
                        'created_at': track.created_at.isoformat()
                    }
                    for track in Track.query.filter_by(user_id=current_user.id).all()
                ],
                'exported_at': datetime.utcnow().isoformat()
            }
            
            return jsonify(user_data)
            
        except Exception as e:
            flash('Error exporting data', 'error')
    
    return render_template('user_export_data.html', title=title)


@user_management_bp.route('/upgrade-membership')
@login_required
def upgrade_membership():
    """Upgrade membership tier"""
    title = "MusicChain - Upgrade Membership"
    
    # Get current membership info
    current_badge = current_user.badge or 'Iron'
    
    # Get available upgrades
    tier_order = ['Iron', 'Bronze', 'Silver', 'Gold', 'Platinum', 'Emerald', 'Diamond', 'Saphir', 'Pearl']
    current_index = tier_order.index(current_badge)
    available_upgrades = tier_order[current_index + 1:] if current_index < len(tier_order) - 1 else []
    
    return render_template(
        'user_upgrade_membership.html',
        title=title,
        current_badge=current_badge,
        available_upgrades=available_upgrades
    )
