"""
Useri3Lockchain Security Hooks

Security decorators and hooks to enforce i3 state-based access control.
"""
from functools import wraps
from flask import flash, redirect, url_for, abort
from flask_login import current_user
from i3_helpers import is_user_blackout, create_i3_profile


def require_not_blackout(f):
    """Decorator to prevent users in blackout state from accessing a route"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for('login'))
        
        # Ensure user has an i3 profile
        if not current_user.i3_profile:
            create_i3_profile(current_user)
        
        # Check if user is in blackout state
        if is_user_blackout(current_user):
            flash('⚠️ Your account is currently in BLACKOUT state. Access to this feature is restricted.', 'danger')
            return redirect(url_for('i3.i3_user_chain', user_id=current_user.id))
        
        return f(*args, **kwargs)
    return decorated_function


def require_minimum_trust(min_trust=1.0):
    """Decorator to require a minimum trust score to access a route"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for('login'))
            
            # Ensure user has an i3 profile
            if not current_user.i3_profile:
                create_i3_profile(current_user)
            
            # Check trust score
            if current_user.i3_profile.trust_score < min_trust:
                flash(f'⚠️ You need a minimum trust score of {min_trust} to access this feature.', 'warning')
                return redirect(url_for('i3.i3_user_chain', user_id=current_user.id))
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def require_role(*allowed_roles):
    """Decorator to require specific i3 roles to access a route"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for('login'))
            
            # Ensure user has an i3 profile
            if not current_user.i3_profile:
                create_i3_profile(current_user)
            
            # Check role
            if current_user.i3_profile.primary_role not in allowed_roles:
                flash(f'⚠️ This feature is restricted to: {", ".join(allowed_roles)}', 'warning')
                return redirect(url_for('i3.i3_user_chain', user_id=current_user.id))
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def require_permission(permission):
    """Decorator to require a specific permission flag to access a route"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for('login'))
            
            # Ensure user has an i3 profile
            if not current_user.i3_profile:
                create_i3_profile(current_user)
            
            # Check permission
            permissions = current_user.i3_profile.permissions or {}
            if not permissions.get(permission, False):
                flash(f'⚠️ You do not have permission to access this feature.', 'warning')
                return redirect(url_for('i3.i3_user_chain', user_id=current_user.id))
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def check_playtime_anomaly(user, playtime_seconds, threshold=3600):
    """
    Check if user's playtime is abnormal and update trust score accordingly.
    Returns True if anomaly detected (user should be restricted).
    
    Args:
        user: User object
        playtime_seconds: Current playtime in seconds
        threshold: Threshold in seconds (default: 1 hour)
    """
    if not user.i3_profile:
        create_i3_profile(user)
    
    # If playtime exceeds threshold significantly, reduce trust
    if playtime_seconds > threshold * 2:  # More than 2x threshold
        from i3_helpers import update_trust, set_user_state
        
        # Reduce trust score
        update_trust(user, -0.5, reason='Abnormal playtime detected')
        
        # If trust score drops too low, put in blackout
        if user.i3_profile.trust_score < 0.5:
            set_user_state(user, 'blackout', reason='Trust score too low due to abnormal activity')
            return True
    
    return False
