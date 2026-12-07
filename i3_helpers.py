"""
Useri3Lockchain Helper Functions

Helper functions for managing user i3 state, roles, and trust scores.
"""
from datetime import datetime
from blockchain_models import UserI3Profile, UserI3Block, db
from flask import current_app


def create_i3_profile(user):
    """Create an i3 profile for a user with default values"""
    if user.i3_profile:
        return user.i3_profile
    
    profile = UserI3Profile(
        user_id=user.id,
        primary_role='Fan',
        i3_code=13,
        state='active',
        trust_score=1.0,
        permissions={'can_stream': True, 'can_upload': False, 'can_trade': True}
    )
    db.session.add(profile)
    db.session.commit()
    
    # Log the profile creation event
    log_i3_event(
        user_id=user.id,
        event_type='state_change',
        old_value=None,
        new_value={'state': 'active', 'role': 'Fan', 'trust_score': 1.0},
        reason='Initial profile creation'
    )
    
    return profile


def log_i3_event(user_id, event_type, old_value, new_value, reason=None):
    """Log an i3 event to the blockchain"""
    # Get the previous block's hash
    previous_block = UserI3Block.query.filter_by(user_id=user_id).order_by(UserI3Block.created_at.desc()).first()
    previous_hash = previous_block.hash if previous_block else None
    
    # Create the new block
    block = UserI3Block(
        user_id=user_id,
        event_type=event_type,
        old_value=old_value,
        new_value=new_value,
        reason=reason,
        previous_hash=previous_hash
    )
    
    # Compute and set the hash
    block.hash = block.compute_hash()
    
    db.session.add(block)
    db.session.commit()
    
    return block


def set_user_state(user, new_state, reason=None):
    """Set a user's i3 state (active, blackout, probation, verified)"""
    if not user.i3_profile:
        create_i3_profile(user)
    
    old_state = user.i3_profile.state
    user.i3_profile.state = new_state
    user.i3_profile.updated_at = datetime.utcnow()
    
    db.session.commit()
    
    # Log the state change
    log_i3_event(
        user_id=user.id,
        event_type='state_change',
        old_value={'state': old_state},
        new_value={'state': new_state},
        reason=reason
    )
    
    return user.i3_profile


def set_user_role(user, new_role, reason=None):
    """Set a user's primary role (Fan, Artist, Admin, etc.)"""
    if not user.i3_profile:
        create_i3_profile(user)
    
    old_role = user.i3_profile.primary_role
    user.i3_profile.primary_role = new_role
    user.i3_profile.updated_at = datetime.utcnow()
    
    db.session.commit()
    
    # Log the role change
    log_i3_event(
        user_id=user.id,
        event_type='role_change',
        old_value={'role': old_role},
        new_value={'role': new_role},
        reason=reason
    )
    
    return user.i3_profile


def update_trust(user, delta, reason=None):
    """Update a user's trust score by a delta amount"""
    if not user.i3_profile:
        create_i3_profile(user)
    
    old_trust = user.i3_profile.trust_score
    new_trust = max(0.0, min(10.0, old_trust + delta))  # Clamp between 0 and 10
    user.i3_profile.trust_score = new_trust
    user.i3_profile.updated_at = datetime.utcnow()
    
    db.session.commit()
    
    # Log the trust update
    log_i3_event(
        user_id=user.id,
        event_type='trust_update',
        old_value={'trust_score': old_trust},
        new_value={'trust_score': new_trust, 'delta': delta},
        reason=reason
    )
    
    return user.i3_profile


def update_permissions(user, permissions, reason=None):
    """Update a user's permission flags"""
    if not user.i3_profile:
        create_i3_profile(user)
    
    old_permissions = user.i3_profile.permissions or {}
    user.i3_profile.permissions = {**(old_permissions or {}), **permissions}
    user.i3_profile.updated_at = datetime.utcnow()
    
    db.session.commit()
    
    # Log the permission update
    log_i3_event(
        user_id=user.id,
        event_type='permission_update',
        old_value=old_permissions,
        new_value=user.i3_profile.permissions,
        reason=reason
    )
    
    return user.i3_profile


def get_user_i3_chain(user_id, limit=50):
    """Get a user's i3 blockchain history"""
    return UserI3Block.query.filter_by(user_id=user_id).order_by(UserI3Block.created_at.asc()).limit(limit).all()


def is_user_blackout(user):
    """Check if a user is in blackout state"""
    if not user or not user.i3_profile:
        return False
    return user.i3_profile.state == 'blackout'


def get_i3_users_by_role(role):
    """Get all users with a specific i3 role"""
    return UserI3Profile.query.filter_by(primary_role=role).all()


def get_i3_users_by_state(state):
    """Get all users with a specific i3 state"""
    return UserI3Profile.query.filter_by(state=state).all()


def get_all_i3_profiles():
    """Get all i3 profiles"""
    return UserI3Profile.query.all()
