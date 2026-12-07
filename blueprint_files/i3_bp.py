"""
Useri3Lockchain Blueprint

Flask blueprint for i3 user identity and blockchain views.
"""
from flask import Blueprint, render_template, request, jsonify
from flask_login import login_required
from blockchain_models import User
from i3_helpers import (
    get_all_i3_profiles,
    get_i3_users_by_role,
    get_i3_users_by_state,
    get_user_i3_chain,
)

i3_bp = Blueprint('i3', __name__, url_prefix='/i3')

_VALID_SORTS = {'trust_desc', 'trust_asc', 'username', 'recent'}


def _compute_directory_stats(all_profiles, filtered_count: int) -> dict:
    total = len(all_profiles)
    verified_count = 0
    active_count = 0
    flagged_count = 0
    trust_sum = 0.0
    for profile in all_profiles:
        state = (profile.state or '').lower()
        if state == 'verified':
            verified_count += 1
        elif state == 'active':
            active_count += 1
        elif state in ('probation', 'blackout'):
            flagged_count += 1
        trust_sum += float(profile.trust_score or 0.0)
    avg_trust = (trust_sum / total) if total else 0.0
    return {
        'total_profiles': total,
        'filtered_count': filtered_count,
        'verified_count': verified_count,
        'active_count': active_count,
        'flagged_count': flagged_count,
        'avg_trust': avg_trust,
    }


@i3_bp.route('/users')
@login_required
def i3_users_directory():
    """Directory of all i3 users with filtering by role, state, search query, and sort."""
    role_filter = (request.args.get('role') or 'all').strip()
    state_filter = (request.args.get('state') or 'all').strip()
    search_query = (request.args.get('q') or '').strip()
    sort_by = (request.args.get('sort') or 'trust_desc').strip()
    if sort_by not in _VALID_SORTS:
        sort_by = 'trust_desc'

    all_profiles = get_all_i3_profiles()

    if role_filter != 'all' and state_filter != 'all':
        profiles = [
            p for p in get_i3_users_by_role(role_filter)
            if p.state == state_filter
        ]
    elif role_filter != 'all':
        profiles = get_i3_users_by_role(role_filter)
    elif state_filter != 'all':
        profiles = get_i3_users_by_state(state_filter)
    else:
        profiles = list(all_profiles)

    user_ids = [p.user_id for p in profiles]
    users_by_id = (
        {u.id: u for u in User.query.filter(User.id.in_(user_ids)).all()}
        if user_ids
        else {}
    )

    q_lower = search_query.lower()
    users_data = []
    for profile in profiles:
        user = users_by_id.get(profile.user_id)
        if not user:
            continue
        if q_lower:
            username_match = q_lower in (user.username or '').lower()
            id_match = q_lower == str(user.id)
            code_match = q_lower in str(profile.i3_code or '').lower()
            if not (username_match or id_match or code_match):
                continue
        users_data.append({'user': user, 'profile': profile})

    if sort_by == 'trust_desc':
        users_data.sort(
            key=lambda item: (
                -float(item['profile'].trust_score or 0.0),
                (item['user'].username or '').lower(),
            )
        )
    elif sort_by == 'trust_asc':
        users_data.sort(
            key=lambda item: (
                float(item['profile'].trust_score or 0.0),
                (item['user'].username or '').lower(),
            )
        )
    elif sort_by == 'username':
        users_data.sort(key=lambda item: (item['user'].username or '').lower())
    elif sort_by == 'recent':
        users_data.sort(
            key=lambda item: (
                item['profile'].updated_at.timestamp()
                if item['profile'].updated_at
                else 0.0
            ),
            reverse=True,
        )

    stats = _compute_directory_stats(all_profiles, len(users_data))

    return render_template(
        'i3/i3_users_directory.html',
        users_data=users_data,
        role_filter=role_filter,
        state_filter=state_filter,
        search_query=search_query,
        sort_by=sort_by,
        stats=stats,
    )


@i3_bp.route('/user/<int:user_id>')
@login_required
def i3_user_chain(user_id):
    """View individual user's i3 blockchain."""
    user = User.query.get_or_404(user_id)
    profile = user.i3_profile
    order = (request.args.get('order') or 'desc').strip().lower()
    if order not in ('asc', 'desc'):
        order = 'desc'

    chain_blocks = get_user_i3_chain(user_id, limit=100)
    event_counts = {}
    for block in chain_blocks:
        key = block.event_type or 'other'
        event_counts[key] = event_counts.get(key, 0) + 1

    if order == 'desc':
        chain_blocks = list(reversed(chain_blocks))

    return render_template(
        'i3/i3_user_chain.html',
        user=user,
        profile=profile,
        chain_blocks=chain_blocks,
        event_counts=event_counts,
        order=order,
    )


@i3_bp.route('/api/user/<int:user_id>/chain')
@login_required
def api_user_chain(user_id):
    """API endpoint to get user's i3 chain as JSON."""
    chain_blocks = get_user_i3_chain(user_id, limit=100)
    return jsonify([block.to_dict() for block in chain_blocks])


@i3_bp.route('/api/user/<int:user_id>/profile')
@login_required
def api_user_profile(user_id):
    """API endpoint to get user's i3 profile as JSON."""
    user = User.query.get_or_404(user_id)
    if user.i3_profile:
        return jsonify(user.i3_profile.to_dict())
    return jsonify({'error': 'Profile not found'}), 404
