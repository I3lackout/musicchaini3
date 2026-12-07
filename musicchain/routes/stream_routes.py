"""
Clean Stream Routes
Refactored Flask routes that use the service layer instead of containing economic logic.
"""

from flask import render_template, request, login_required, current_user
from sqlalchemy import or_

from musicchain.core.kernel import MusicChainKernel
from musicchain.services.stream_service import StreamService
from musicchain.services.profile_service import ProfileService
from musicchain.services.ads_service import AdsService
from musicchain.services.sia_service import SIAService


def create_stream_routes(app, db):
    """
    Create and register stream routes with the Flask app.
    
    Args:
        app: Flask application instance
        db: Database session
    """
    # Initialize kernel and services
    kernel = MusicChainKernel()
    stream_service = StreamService(kernel, db)
    profile_service = ProfileService(kernel, db)
    ads_service = AdsService(kernel, db)
    sia_service = SIAService(kernel, db)
    
    @app.route("/stream", methods=["GET"])
    @app.route("/stream/<int:track_id>", methods=["GET"])
    @login_required
    def stream(track_id=None):
        """
        Clean stream route - now just queries data and delegates to services.
        """
        title = "MusicChain - Stream"
        user = current_user
        query = request.args.get("q", "").strip().lower()
        mode = request.args.get("mode", "track")  # 'track', 'profile', 'sia', or 'ads'
        
        # Handle KAI DOMINO #4 query parameters
        kai_search_query = _build_kai_search_query(request)
        if kai_search_query:
            query = kai_search_query.lower()
        
        # Get track data if track_id provided
        track_data = None
        if track_id:
            track_data = _get_track_data(track_id, db)
        
        # Route to appropriate service based on mode
        if mode == "profile":
            return _handle_profile_mode(stream_service, db, query, title, user)
        elif mode == "sia":
            return _handle_sia_mode(sia_service, db, title, user, track_data)
        elif mode == "ads":
            return _handle_ads_mode(ads_service, db, title, user)
        else:
            return _handle_track_mode(stream_service, db, title, user, track_data, query)
    
    def _handle_profile_mode(stream_service, db, query, title, user):
        """Handle profile mode using stream service."""
        # Get profile interaction data
        profile_interaction_query = _build_profile_interaction_query(db, query)
        profile_interactions = profile_interaction_query.order_by(
            _get_model('PInteraction').timestamp.desc()
        ).limit(1300).all()
        
        # Format interactions data for service
        interactions_data = []
        for p in profile_interactions:
            interactions_data.append({
                'type': p.interaction_type,
                'timestamp': p.timestamp,
                'interactor_username': _get_username_by_id(p.user_id, db),
                'owner_username': _get_username_by_id(p.target_user_id, db),
            })
        
        # Use service to compute state
        profile_state = stream_service.compute_profile_interactions_state(interactions_data)
        
        # Get burned resources data
        burned_resources = _get_burned_resources(db)
        
        return render_template(
            "stream.html",
            track=None,
            user=user,
            title=title,
            mode="profile",
            total_profile_rewards=profile_state['total_rewards'],
            profile_interactions=profile_state['formatted_interactions'],
            interaction_type_counts=profile_state['interaction_type_counts'],
            PINTERACTION_REWARDS=profile_state['pinteraction_rewards'],
            PINTERACTION_COSTS=profile_state['pinteraction_costs'],
            interactions_data=profile_state['formatted_interactions'],
            burned_resources=burned_resources,
            ad_interactions=[],
            ads_totals_formatted={},
            ads_totals_base_formatted={},
            ads_totals_delta_formatted={},
            ads_burn_totals_formatted={},
            ads_count=0,
            ads_aia_points_total=0.0,
            ads_aia_points_total_formatted=_format_signed(0, precision=2),
        )
    
    def _handle_sia_mode(sia_service, db, title, user, track_data):
        """Handle SIA mode using SIA service."""
        # Get SIA session data
        sia_blocks = _get_sia_session_data(db)
        
        # Use service to compute state
        sia_state = sia_service.compute_sia_global_state(limit=500)
        
        return render_template(
            "stream.html",
            interactions=[],
            track=track_data,
            user=user,
            title=title,
            mode="sia",
            sia_totals=sia_state['sia_totals'],
            sia_totals_formatted=sia_state['sia_totals_formatted'],
            sia_audience_totals=sia_state['sia_audience_totals'],
            sia_breakdown=sia_state['sia_breakdown'],
            sia_breakdown_formatted=sia_state['sia_breakdown_formatted'],
            sia_recent_interactions=sia_state['sia_recent_interactions'],
            sia_points_total=sia_state['sia_points_total'],
            sia_actions_catalog=_build_stream_action_catalog(),
            sia_multiplier_breakdown=sia_state['sia_multiplier_breakdown'],
            burned_resources={},
            ad_interactions=[],
            ads_totals_formatted={},
            ads_totals_base_formatted={},
            ads_totals_delta_formatted={},
            ads_burn_totals_formatted={},
            ads_count=0,
            ads_aia_points_total=0.0,
            ads_aia_points_total_formatted=_format_signed(0, precision=2),
        )
    
    def _handle_ads_mode(ads_service, db, title, user):
        """Handle ads mode using ads service."""
        # Get ad views data
        ad_views = _get_ad_views(db)
        
        # Use service to compute state
        ads_state = ads_service.compute_ad_view_rewards(ad_views, user)
        aia_state = ads_service.compute_aia_exchange_state(user)
        
        return render_template(
            "stream.html",
            interactions=[],
            track=None,
            user=user,
            title=title,
            mode="ads",
            track_interaction_costs={},
            track_interaction_costs_base={},
            ads_totals=ads_state['ads_totals'],
            ads_totals_formatted=ads_state['ads_totals_formatted'],
            ads_totals_base_formatted=ads_state['ads_totals_base_formatted'],
            ads_totals_delta_formatted=ads_state['ads_totals_delta_formatted'],
            ads_burn_totals_formatted=ads_state['ads_burn_totals_formatted'],
            ads_aia_points_total=ads_state['ads_aia_points_total'],
            ads_aia_points_total_formatted=ads_state['ads_aia_points_total_formatted'],
            aia_exchange_data=aia_state,
            burned_resources={},
            ad_interactions=[],
            ads_count=len(ad_views),
        )
    
    def _handle_track_mode(stream_service, db, title, user, track_data, query):
        """Handle track mode (default) using stream service."""
        # Get track interactions data
        interactions_data = _get_track_interactions_data(db, query)
        
        # Use service to compute state (simplified for track mode)
        track_state = {
            'total_rewards': {'mccc': 0, 'fuel': 0, 'gas': 0, 'itc': 0},
            'interaction_count': len(interactions_data)
        }
        
        return render_template(
            "stream.html",
            interactions=interactions_data,
            track=track_data,
            user=user,
            title=title,
            mode="track",
            total_profile_rewards=track_state['total_rewards'],
            profile_interactions=[],
            interaction_type_counts={},
            burned_resources={},
            ad_interactions=[],
            ads_totals_formatted={},
            ads_totals_base_formatted={},
            ads_totals_delta_formatted={},
            ads_burn_totals_formatted={},
            ads_count=0,
            ads_aia_points_total=0.0,
            ads_aia_points_total_formatted=_format_signed(0, precision=2),
        )
    
    # Helper functions (these would normally be in a utils module)
    
    def _build_kai_search_query(request):
        """Build search query from KAI DOMINO parameters."""
        user_param = request.args.get('user')
        tag_param = request.args.get('tag')
        slug_param = request.args.get('slug')
        q_param = request.args.get('q')
        
        if user_param:
            return user_param
        elif tag_param:
            return f"#{tag_param}"
        elif slug_param:
            return slug_param
        elif q_param:
            return q_param
        return None
    
    def _get_track_data(track_id, db):
        """Get track data by ID."""
        Track = _get_model('Track')
        track = Track.query.get(track_id)
        if track:
            return {
                'id': track.id,
                'genre': track.genre,
                'name': track.trackname,
            }
        return None
    
    def _build_profile_interaction_query(db, query):
        """Build profile interaction query."""
        PInteraction = _get_model('PInteraction')
        User = _get_model('User')
        
        valid_interactions = {
            'stalk', 'hugg', 'promote', 'favourite', 'inspire',
            'mentor', 'send_gift', 'propose_trade', 'collab_request', 'remix_request',
            'harmonie', 'peek', 'mindblown'
        }
        
        profile_interaction_query = PInteraction.query.filter(
            PInteraction.interaction_type.in_(valid_interactions)
        )
        
        if query:
            profile_interaction_query = profile_interaction_query.filter(
                or_(
                    User.username.ilike(f"%{query}%"),
                    User.username.ilike(f"%{query}%")
                )
            ).join(User, or_(
                PInteraction.user_id == User.id,
                PInteraction.target_user_id == User.id
            ))
        
        return profile_interaction_query
    
    def _get_burned_resources(db):
        """Get burned resources from MusicChain logs."""
        MusicChainLog = _get_model('MusicChainLog')
        from sqlalchemy import func, text
        
        musicchain_burned_resources = db.session.query(
            func.cast(func.sum(MusicChainLog.fuel_delta), text('NUMERIC(20, 10)')).label('burned_fuel'),
            func.cast(func.sum(MusicChainLog.gas_delta), text('NUMERIC(20, 10)')).label('burned_gas'),
            func.cast(func.sum(MusicChainLog.mccc_delta), text('NUMERIC(20, 10)')).label('burned_mccc'),
            func.cast(func.sum(MusicChainLog.itc_delta), text('NUMERIC(20, 10)')).label('burned_itc')
        ).filter(
            MusicChainLog.reason == 'burned_PInteraction_passive_resource'
        ).first()
        
        return {
            'fuel': round(float(musicchain_burned_resources.burned_fuel or 0.0), 10),
            'gas': round(float(musicchain_burned_resources.burned_gas or 0.0), 10),
            'mccc': round(float(musicchain_burned_resources.burned_mccc or 0.0), 10),
            'itc': round(float(musicchain_burned_resources.burned_itc or 0.0), 10),
            'total': round(
                float(musicchain_burned_resources.burned_fuel or 0.0)
                + float(musicchain_burned_resources.burned_gas or 0.0)
                + float(musicchain_burned_resources.burned_mccc or 0.0)
                + float(musicchain_burned_resources.burned_itc or 0.0),
                10,
            ),
        }
    
    def _get_sia_session_data(db):
        """Get SIA session data from database."""
        from sqlalchemy import text
        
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
            host.id as host_id_duplicate
        FROM live_session ls
        INNER JOIN user host ON host.id = ls.host_id
        LEFT JOIN live_session_view lsv ON lsv.session_id = ls.id
        ORDER BY ls.start_time DESC
        LIMIT 500
        """
        
        return db.session.execute(text(sql)).fetchall()
    
    def _get_ad_views(db):
        """Get advertising views data."""
        AdvertisingView = _get_model('AdvertisingView')
        return AdvertisingView.query.order_by(AdvertisingView.timestamp.desc()).limit(1300).all()
    
    def _get_track_interactions_data(db, query):
        """Get track interactions data (simplified)."""
        # This would normally query track interactions
        # For now, return empty list as placeholder
        return []
    
    def _build_stream_action_catalog():
        """Build stream action catalog."""
        # This would normally return the action catalog
        # For now, return empty dict as placeholder
        return {}
    
    def _get_username_by_id(user_id, db):
        """Get username by user ID."""
        User = _get_model('User')
        user = User.query.get(user_id)
        return user.username if user else "Unknown"
    
    def _get_model(model_name):
        """Get model class by name (import dynamically to avoid circular imports)."""
        if model_name == 'PInteraction':
            from models import PInteraction
            return PInteraction
        elif model_name == 'User':
            from models import User
            return User
        elif model_name == 'Track':
            from models import Track
            return Track
        elif model_name == 'MusicChainLog':
            from models import MusicChainLog
            return MusicChainLog
        elif model_name == 'AdvertisingView':
            from models import AdvertisingView
            return AdvertisingView
        else:
            raise ValueError(f"Unknown model: {model_name}")
    
    def _format_signed(value, precision=10):
        """Format signed number."""
        if value >= 0:
            return f"+{round(value, precision)}"
        else:
            return f"{round(value, precision)}"
