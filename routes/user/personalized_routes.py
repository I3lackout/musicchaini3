"""
Personalized user routes module
Handles personalized content and user-specific pages
"""

from flask import Blueprint, render_template, jsonify
from flask_login import login_required, current_user

# Create blueprint
personalized_bp = Blueprint('personalized', __name__)

@personalized_bp.route('/')
@login_required
def personalized():
    """Personalized dashboard for the user"""
    # --- Recent Received Gifts ---
    recent_gifts = []
    try:
        # Try to import gift system if available
        from models import Gift, GiftRedemptionOption
        recent_gifts = Gift.query.filter_by(recipient_id=current_user.id)\
            .order_by(Gift.created_at.desc())\
            .limit(13).all()
    except ImportError:
        recent_gifts = []
    except Exception as e:
        # Handle case where Gift table doesn't exist yet
        print(f"Gift table not available: {e}")
        recent_gifts = []
    
    # --- Get Inspire & Promote Blueprint ---
    try:
        from blueprint_files.inspire_promote_bp import inspire_promote_bp
    except ImportError:
        inspire_promote_bp = None

    stalk_bp_flag = None
    try:
        from blueprint_files.stalk_bp import stalk_bp as _stalk_bp
        stalk_bp_flag = _stalk_bp
    except Exception:
        stalk_bp_flag = None

    gift_bp_flag = None
    try:
        from gift_system import gift_bp as _gift_bp
        gift_bp_flag = _gift_bp
    except Exception:
        gift_bp_flag = None

    return render_template(
        "personalized.html",
        recent_gifts=recent_gifts,
        gift_bp=gift_bp_flag,
        stalk_bp=stalk_bp_flag,
        inspire_promote_bp=inspire_promote_bp,
    )
