"""
Refactored Stream Route using Resource Calculation Kernel
This replaces the duplicated logic in the original stream() function
"""

from flask import render_template, request, login_required
from flask_login import current_user
from resource_kernel import get_resource_kernel
from sqlalchemy import or_

@login_required
def stream_refactored(track_id=None):
    """Refactored stream route using centralized resource kernel"""
    title = "MusicChain - Stream"
    user = current_user
    query = request.args.get("q", "").strip().lower()
    mode = request.args.get("mode", "track")  # 'track', 'profile', 'sia', 'ads'
    track_data = None
    
    # Handle KAI DOMINO #4 query parameters
    user_param = request.args.get('user')
    tag_param = request.args.get('tag')
    slug_param = request.args.get('slug')
    q_param = request.args.get('q')
    
    # Build search query based on KAI DOMINO #4 parameters
    kai_search_query = ''
    if user_param:
        kai_search_query = user_param
    elif tag_param:
        kai_search_query = f"#{tag_param}"
    elif slug_param:
        kai_search_query = slug_param
    elif q_param:
        kai_search_query = q_param
    
    # Use KAI search query if available, otherwise use original query
    if kai_search_query:
        query = kai_search_query.lower()

    if track_id:
        from app import Track
        track = Track.query.get(track_id)
        if track:
            track_data = {
                'id': track.id,
                'genre': track.genre,
                'name': track.trackname,
            }

    # Initialize resource kernel
    kernel = get_resource_kernel(db.session)
    
    # Default empty values for all modes
    default_values = {
        'total_profile_rewards': {},
        'profile_interactions': [],
        'interaction_type_counts': {},
        'burned_resources': {},
        'ad_interactions': [],
        'ads_totals_formatted': {},
        'ads_totals_base_formatted': {},
        'ads_totals_delta_formatted': {},
        'ads_burn_totals_formatted': {},
        'ads_count': 0,
        'ads_aia_points_total': 0.0,
        'ads_aia_points_total_formatted': kernel.format_signed(0, precision=2),
    }

    if mode == "profile":
        # Use kernel for profile interactions
        interactions_data, total_profile_rewards, interaction_type_counts = kernel.get_profile_interaction_data(query)
        burned_resources = kernel.calculate_burned_resources('burned_PInteraction_passive_resource')
        
        # Generate costs from rewards
        PINTERACTION_COSTS = {
            interaction: {k: -v for k, v in values.items()}
            for interaction, values in kernel.PINTERACTION_REWARDS.items()
        }
        
        return render_template(
            "stream.html",
            track=None,
            user=user,
            title=title,
            total_profile_rewards=total_profile_rewards,
            profile_interactions=interactions_data,
            interaction_type_counts=interaction_type_counts,
            mode="profile",
            PINTERACTION_REWARDS=kernel.PINTERACTION_REWARDS,
            PINTERACTION_COSTS=PINTERACTION_COSTS,
            interactions_data=interactions_data,
            burned_resources=burned_resources,
            **default_values
        )

    elif mode == "sia":
        # Live Session Interactions mode
        return handle_sia_mode(kernel, user, query, title, track_data, default_values)

    elif mode == "ads":
        # Advertising mode
        return handle_ads_mode(kernel, user, title, default_values)

    # === Track Interactions Mode (default) ===
    # Use kernel for track interactions
    interactions_data = kernel.get_track_interaction_data(query)
    
    # Calculate all costs using kernel
    track_interaction_costs, track_interaction_costs_base, track_interaction_costs_diff = \
        kernel.calculate_track_interaction_costs(interactions_data)
    
    # Finalize and format costs
    kernel.finalize_costs(track_interaction_costs)
    kernel.finalize_costs(track_interaction_costs_base)
    kernel.finalize_costs(track_interaction_costs_diff)
    
    # Calculate totals
    total_rewards = kernel.accumulate_totals(track_interaction_costs)
    total_rewards_base = kernel.accumulate_totals(track_interaction_costs_base)
    total_rewards_diff = kernel.accumulate_totals(track_interaction_costs_diff)
    
    # Format totals
    total_rewards_formatted = kernel.format_totals(total_rewards)
    total_rewards_base_formatted = kernel.format_totals(total_rewards_base)
    total_rewards_diff_formatted = kernel.format_totals(total_rewards_diff)
    
    # Calculate burned resources
    burned_resources = kernel.calculate_burned_resources('burned_TInteraction_passive_resource')
    
    # Calculate global totals
    global_totals = kernel.get_global_totals(total_rewards)

    return render_template(
        "stream.html",
        interactions=interactions_data,
        track=track_data,
        user=user,
        title=title,
        track_interaction_costs=track_interaction_costs,
        track_interaction_costs_base=track_interaction_costs_base,
        track_interaction_costs_diff=track_interaction_costs_diff,
        total_rewards=total_rewards,
        total_rewards_formatted=total_rewards_formatted,
        total_rewards_base=total_rewards_base,
        total_rewards_base_formatted=total_rewards_base_formatted,
        total_rewards_diff=total_rewards_diff,
        total_rewards_diff_formatted=total_rewards_diff_formatted,
        global_totals=global_totals,
        mode="track",
        burned_resources=burned_resources,
        **default_values
    )


def handle_sia_mode(kernel, user, query, title, track_data, default_values):
    """Handle SIA (Live Session Interactions) mode"""
    from app import live_session, User, text
    from sqlalchemy import text as sql_text
    
    # Query live sessions
    sql = """
    SELECT
        ls.id as session_id,
        ls.title as session_title,
        ls.is_active as session_active,
        ls.viewers_count as session_viewers,
        ls.start_time as session_start,
        ls.ended_at as session_end,
        ls.created_at as session_created,
        ls.host_id,
        lsv.user_id as viewer_id,
        host.username as host_username,
        host.id as host_id
    FROM live_session ls
    INNER JOIN user host ON host.id = ls.host_id
    LEFT JOIN live_session_view lsv ON lsv.session_id = ls.id
    ORDER BY ls.start_time DESC
    LIMIT 500
    """
    
    sia_blocks = db.session.execute(sql_text(sql)).fetchall()
    
    tokens = ['mccc', 'fuel', 'gas']  # STREAM_INTERACTION_TOKENS equivalent
    roles = ("viewer", "host", "chain")
    
    sia_totals = {role: {token: 0.0 for token in tokens} for role in roles}
    sia_breakdown = {}
    sia_recent = []
    sia_points_total = 0.0
    
    # Process live sessions (simplified version)
    for row in sia_blocks:
        (session_id, session_title, session_active, session_viewers,
         session_start, session_end, session_created,
         viewer_id, host_id, host_username, host_id_duplicate) = row
        
        # Get viewer username
        viewer_username = None
        if viewer_id:
            viewer_user = User.query.get(viewer_id)
            if viewer_user:
                viewer_username = viewer_user.username
        
        # Calculate session duration
        session_duration = 0.0
        if session_start and session_end:
            session_duration = float((session_end - session_start).total_seconds())
        elif session_start:
            from datetime import datetime
            session_duration = float((datetime.utcnow() - session_start).total_seconds())
        
        # Estimate interactions (placeholder logic)
        estimated_interactions = int(session_viewers or 0) * int(session_duration / 60) if session_duration > 0 else 0
        
        # Distribute interactions
        love_count = int(estimated_interactions * 0.6)
        boost_count = int(estimated_interactions * 0.3)
        tip_count = int(estimated_interactions * 0.1)
        
        # Process each action type
        for action, count in [('love', love_count), ('boost', boost_count), ('tip', tip_count)]:
            if count == 0:
                continue
            
            # Use simplified reward calculation
            viewer_rewards = {'mccc': 0.0001 * count, 'fuel': -0.0001 * count, 'gas': 0.0001 * count}
            host_rewards = {'mccc': 0.0002 * count, 'fuel': 0.0001 * count, 'gas': -0.0001 * count}
            chain_rewards = {'mccc': 0.00005 * count, 'fuel': 0.00005 * count, 'gas': 0.00005 * count}
            
            points = kernel.SIA_POINTS.get(action, 1.0) * count
            
            # Update totals
            for token in tokens:
                sia_totals["viewer"][token] += viewer_rewards.get(token, 0)
                sia_totals["host"][token] += host_rewards.get(token, 0)
                sia_totals["chain"][token] += chain_rewards.get(token, 0)
            
            # Update breakdown
            action_bucket = sia_breakdown.setdefault(action, {
                "count": 0,
                "viewer": {token: 0.0 for token in tokens},
                "host": {token: 0.0 for token in tokens},
                "chain": {token: 0.0 for token in tokens},
            })
            action_bucket["count"] += count
            for token in tokens:
                action_bucket["viewer"][token] += viewer_rewards.get(token, 0)
                action_bucket["host"][token] += host_rewards.get(token, 0)
                action_bucket["chain"][token] += chain_rewards.get(token, 0)
            
            sia_points_total += points
            
            sia_recent.append({
                "session_title": session_title or 'Unknown',
                "icon": kernel.SIA_ACTION_ICONS.get(action, '💥'),
                "label": f"{action.title()}",
                "viewer_username": viewer_username,
                "timestamp": session_created or session_start,
                "host_username": host_username,
                "viewer_rewards": {token: kernel.format_signed(viewer_rewards.get(token, 0), precision=10) for token in tokens},
                "host_rewards": {token: kernel.format_signed(host_rewards.get(token, 0), precision=10) for token in tokens},
                "points": points,
            })
    
    # Calculate audience totals
    sia_audience_totals = {
        token: sia_totals["viewer"][token] + sia_totals["host"][token]
        for token in tokens
    }
    
    # Format totals
    sia_totals_formatted = {
        role: {token: kernel.format_signed(amount, precision=10) for token, amount in sia_totals[role].items()}
        for role in roles
    }
    sia_totals_formatted["audience"] = {
        token: kernel.format_signed(sia_audience_totals[token], precision=10)
        for token in tokens
    }
    
    # Format breakdown
    sia_breakdown_formatted = {
        action: {
            "count": data["count"],
            "viewer_host": {
                token: kernel.format_signed(data["viewer"].get(token, 0.0) + data["host"].get(token, 0.0), precision=10)
                for token in tokens
            },
            "viewer": {token: kernel.format_signed(value, precision=10) for token, value in data["viewer"].items()},
            "host": {token: kernel.format_signed(value, precision=10) for token, value in data["host"].items()},
        }
        for action, data in sia_breakdown.items()
    }
    
    # Multiplier breakdown (simplified)
    sia_multiplier_breakdown = {1: len(sia_blocks), 3: 0, 5: 0, 8: 0, 13: 0}
    
    return render_template(
        "stream.html",
        interactions=[],
        track=track_data,
        user=user,
        title=title,
        mode="sia",
        sia_totals=sia_totals,
        sia_totals_formatted=sia_totals_formatted,
        sia_audience_totals=sia_audience_totals,
        sia_breakdown=sia_breakdown,
        sia_breakdown_formatted=sia_breakdown_formatted,
        sia_recent_interactions=sia_recent[:150],
        sia_points_total=sia_points_total,
        sia_actions_catalog=[],  # Placeholder for build_stream_action_catalog()
        sia_multiplier_breakdown=sia_multiplier_breakdown,
        burned_resources={},
        **default_values
    )


def handle_ads_mode(kernel, user, title, default_values):
    """Handle Advertising mode"""
    from app import AdvertisingView, AdvertisingCampaign, AIAExchange, split_mults, IRON_TIER_STUB, apply_mult, AIA_SECONDS, AIA_PER_EXCHANGE, compute_aia_exchange_breakdown
    
    burn_rate = 0.18
    ads_query = AdvertisingView.query.order_by(AdvertisingView.timestamp.desc())
    ad_views = ads_query.limit(1300).all()
    
    tokens = ("mccc", "fuel", "gas")
    ads_totals = {token: 0.0 for token in tokens}
    ads_totals_base = {token: 0.0 for token in tokens}
    ads_totals_delta = {token: 0.0 for token in tokens}
    ads_burn_totals = {token: 0.0 for token in tokens}
    ads_aia_points_total = 0.0
    
    iron_mults = split_mults(IRON_TIER_STUB)
    
    def apply_tier_value(value, token, mults):
        if token == "mccc":
            return value * mults["mccc_gain"]
        if token == "fuel":
            return apply_mult(value, mults["fuel_gain"], mults["fuel_cost"])
        return apply_mult(value, mults["gas_gain"], mults["gas_cost"])
    
    for view in ad_views:
        from app import User
        viewer = User.query.get(view.user_id)
        campaign = AdvertisingCampaign.query.get(view.campaign_id) if view.campaign_id else None
        
        seconds_viewed = float(view.seconds_viewed or 0.0)
        reward_mccc_rate = float(getattr(campaign, "reward_mccc", 0.0) or 0.0)
        reward_fuel_rate = float(getattr(campaign, "reward_fuel", 0.0) or 0.0)
        reward_gas_rate = float(getattr(campaign, "reward_gas", 0.0) or 0.0)
        
        base_rates = {
            "mccc": reward_mccc_rate * seconds_viewed,
            "fuel": reward_fuel_rate * seconds_viewed,
            "gas": reward_gas_rate * seconds_viewed,
            "itc": 0.0,
        }
        
        viewer_mults = split_mults(viewer) if viewer else split_mults(IRON_TIER_STUB)
        
        tiered_gross = {
            token: apply_tier_value(base_rates[token], token, viewer_mults)
            for token in tokens
        }
        base_gross = {
            token: apply_tier_value(base_rates[token], token, iron_mults)
            for token in tokens
        }
        
        actual_burn = {token: tiered_gross[token] * burn_rate for token in tokens}
        base_burn = {token: base_gross[token] * burn_rate for token in tokens}
        
        stored_net = {
            "mccc": float(getattr(view, "reward_mccc", 0.0) or 0.0),
            "fuel": float(getattr(view, "reward_fuel", 0.0) or 0.0),
            "gas":  float(getattr(view, "reward_gas", 0.0) or 0.0),
            "itc":  float(getattr(view, "reward_itc", 0.0) or 0.0),
        }
        
        actual_net = {}
        for token in tokens:
            actual_net[token] = stored_net[token]
            actual_burn[token] = tiered_gross[token] - actual_net[token]
        
        base_net = {token: base_gross[token] - base_burn[token] for token in tokens}
        net_delta = {token: actual_net[token] - base_net[token] for token in tokens}
        burn_delta = {token: actual_burn[token] - base_burn[token] for token in tokens}
        
        for token in tokens:
            ads_totals[token] += actual_net[token]
            ads_totals_base[token] += base_net[token]
            ads_totals_delta[token] += net_delta[token]
            ads_burn_totals[token] += actual_burn[token]
        
        ads_aia_points_total += float(view.aia_points or 0.0)
    
    def format_totals_map(values):
        formatted = {}
        for token, value in values.items():
            formatted[token] = kernel.format_signed(round(value, 10), precision=10)
        return formatted
    
    ads_totals_formatted = format_totals_map(ads_totals)
    ads_totals_base_formatted = format_totals_map(ads_totals_base)
    ads_totals_delta_formatted = format_totals_map(ads_totals_delta)
    ads_burn_totals_formatted = format_totals_map(ads_burn_totals)
    ads_aia_points_total_formatted = kernel.format_signed(round(ads_aia_points_total, 6), precision=6)
    
    # AIA Exchange Data
    viewer_aia = float(user.ad_interaction_points or 0.0)
    creator_aia = float(user.ad_creator_interaction_points or 0.0)
    MIN_REQUIRED = 1000.0
    viewer_progress = min((viewer_aia / MIN_REQUIRED) * 100, 100)
    creator_progress = min((creator_aia / MIN_REQUIRED) * 100, 100)
    
    # Fetch exchanges
    all_exchanges = AIAExchange.query.order_by(AIAExchange.timestamp.desc()).limit(50).all()
    
    # Pre-fetch user info
    exchange_users = {}
    for e in all_exchanges:
        if e.user_id not in exchange_users:
            exchange_users[e.user_id] = User.query.get(e.user_id)
    
    def build_preview(role, exchange_count):
        if exchange_count <= 0:
            return None
        total_seconds_preview = exchange_count * AIA_SECONDS
        breakdown = compute_aia_exchange_breakdown(user, role, total_seconds_preview)
        net = {k: round(v, 12) for k, v in breakdown["net"].items()}
        base = {k: round(v, 12) for k, v in breakdown["net_base"].items()}
        delta = {k: round(v, 12) for k, v in breakdown["net_delta"].items()}
        return {
            "count": exchange_count,
            "used_aia": exchange_count * AIA_PER_EXCHANGE,
            "net": net,
            "base": base,
            "delta": delta,
            "formatted": {
                "net": {k: kernel.format_signed(v, precision=10) for k, v in net.items()},
                "base": {k: kernel.format_signed(v, precision=10) for k, v in base.items()},
                "delta": {k: kernel.format_signed(v, precision=10) for k, v in delta.items()},
            },
        }
    
    viewer_exchange_count = int(viewer_aia // MIN_REQUIRED)
    creator_exchange_count = int(creator_aia // MIN_REQUIRED)
    
    viewer_preview_per_exchange = build_preview("viewer", 1)
    creator_preview_per_exchange = build_preview("creator", 1)
    viewer_preview_total = build_preview("viewer", viewer_exchange_count) if viewer_exchange_count > 0 else None
    creator_preview_total = build_preview("creator", creator_exchange_count) if creator_exchange_count > 0 else None
    
    return render_template(
        "stream.html",
        interactions=[],
        track=None,
        user=user,
        title=title,
        track_interaction_costs={},
        track_interaction_costs_base={},
        track_interaction_costs_diff={},
        total_rewards={},
        total_rewards_formatted={},
        total_rewards_base={},
        total_rewards_base_formatted={},
        total_rewards_diff={},
        total_rewards_diff_formatted={},
        mode="ads",
        burned_resources={'fuel': 0.0, 'gas': 0.0, 'mccc': 0.0, 'total': 0.0},
        ads_totals_formatted=ads_totals_formatted,
        ads_totals_base_formatted=ads_totals_base_formatted,
        ads_totals_delta_formatted=ads_totals_delta_formatted,
        ads_burn_totals_formatted=ads_burn_totals_formatted,
        ads_count=len(ad_views),
        ads_aia_points_total=ads_aia_points_total,
        ads_aia_points_total_formatted=ads_aia_points_total_formatted,
        viewer_aia=viewer_aia,
        creator_aia=creator_aia,
        viewer_progress=viewer_progress,
        creator_progress=creator_progress,
        all_exchanges=all_exchanges,
        exchange_users=exchange_users,
        min_required=MIN_REQUIRED,
        viewer_exchange_count=viewer_exchange_count,
        creator_exchange_count=creator_exchange_count,
        viewer_preview_per_exchange=viewer_preview_per_exchange,
        creator_preview_per_exchange=creator_preview_per_exchange,
        viewer_preview_total=viewer_preview_total,
        creator_preview_total=creator_preview_total,
    )


# Import db at the end to avoid circular imports
from app import db
