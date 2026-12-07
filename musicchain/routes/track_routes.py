"""
Clean Track Routes
Refactored Flask routes that use the service layer instead of containing economic logic.
"""

from flask import render_template, request, login_required, current_user, flash, redirect, url_for
from urllib.parse import quote_plus, unquote_plus
from sqlalchemy import func

from musicchain.core.kernel import MusicChainKernel
from musicchain.services.profile_service import ProfileService


def create_track_routes(app, db):
    """
    Create and register track routes with the Flask app.
    
    Args:
        app: Flask application instance
        db: Database session
    """
    # Initialize kernel and services
    kernel = MusicChainKernel()
    profile_service = ProfileService(kernel, db)
    
    @app.route('/track/<int:track_id>/<track_title>')
    @login_required
    def track(track_id, track_title):
        """
        Clean track route - now just queries data and delegates to services.
        """
        user = current_user
        user_status = session.get('user_status', 'guest')
        
        # Get track data
        track = _get_track_by_id(track_id, db)
        if not track:
            flash("Track not found.", "warning")
            return redirect(url_for('start'))
        
        # Check if track is deleted
        if track.is_deleted:
            abort(410, description="This track is no longer available")
        
        # Validate track title in URL
        decoded_title = unquote_plus(track_title)
        if track.title != decoded_title:
            return redirect(url_for('track', track_id=track.id, track_title=quote_plus(track.title)))
        
        # Get track owner
        track_owner = _get_user_by_id(track.user_id, db)
        track.user = track_owner
        track.encoded_title = quote_plus(track.title)
        
        # Get user's interaction data with this track
        user_track_state = profile_service.compute_track_profile_rewards(track_id, user.id)
        
        # Get user's general interaction data
        user_profile_state = profile_service.compute_user_profile_state(user.id, track_id)
        
        # Enrich track data with economic calculations
        enriched_track = _enrich_track_with_economics(track, track_owner, kernel)
        
        # Get user's current interaction metadata
        current_user_metadata = _get_current_user_metadata(user.id, db)
        
        return render_template(
            'track.html',
            track=enriched_track,
            title=track.title,
            user=user,
            user_status=user_status,
            tracks_data=[enriched_track],  # Maintain compatibility with existing template
            current_user_likes=current_user_metadata.get('likes', {}),
            current_user_boosts=current_user_metadata.get('boosts', {}),
            current_user_comments=current_user_metadata.get('comments', {}),
            current_user_downloads=current_user_metadata.get('downloads', {}),
            current_user_track_followers=current_user_metadata.get('followers', {}),
            current_user_listens=current_user_metadata.get('listens', {}),
            current_user_playtime=current_user_metadata.get('playtime', {}),
            track_rewards=user_track_state.get('total_rewards', {}),
            user_rewards=user_profile_state.get('total_rewards', {}),
        )
    
    @app.route('/tracks/<track_genre>/<int:track_id>')
    @login_required
    def tracks_by_genre(track_genre, track_id):
        """
        Clean genre tracks route - simplified using service layer.
        """
        title = "MusicChain - Genre Tracks"
        user = current_user
        user_status = session.get('user_status', 'guest')
        
        # Decode genre
        decoded_genre = unquote(track_genre).replace('+', ' ')
        base_genre = decoded_genre.split()[0]
        
        # Get pagination parameters
        page = request.args.get('page', 1, type=int)
        per_page = 5
        sort_order = request.args.get('sort_order', 'newest')
        
        # Query tracks by genre
        tracks_data = _get_tracks_by_genre(base_genre, page, per_page, sort_order, db)
        
        # Get user's interaction metadata
        current_user_metadata = _get_current_user_metadata(user.id, db)
        
        # Enrich tracks with economics
        enriched_tracks = []
        for track, track_owner in tracks_data:
            enriched_track = _enrich_track_with_economics(track, track_owner, kernel)
            enriched_tracks.append(enriched_track)
        
        return render_template(
            'tracks_by_genre.html',
            title=title,
            user=user,
            user_status=user_status,
            tracks_data=enriched_tracks,
            current_user_likes=current_user_metadata.get('likes', {}),
            current_user_boosts=current_user_metadata.get('boosts', {}),
            current_user_comments=current_user_metadata.get('comments', {}),
            current_user_downloads=current_user_metadata.get('downloads', {}),
            current_user_track_followers=current_user_metadata.get('followers', {}),
            current_user_listens=current_user_metadata.get('listens', {}),
            current_user_playtime=current_user_metadata.get('playtime', {}),
            genre=base_genre,
            page=page,
            sort_order=sort_order
        )
    
    # Helper functions
    
    def _get_track_by_id(track_id, db):
        """Get track by ID."""
        Track = _get_model('Track')
        return Track.query.get(track_id)
    
    def _get_user_by_id(user_id, db):
        """Get user by ID."""
        User = _get_model('User')
        return User.query.get(user_id)
    
    def _enrich_track_with_economics(track, track_owner, kernel):
        """
        Enrich track data with economic calculations using kernel.
        """
        # Get playtime rewards from kernel
        playtime = track.playtime or 0
        playtime_delta = kernel.compute_delta('playtime', playtime)
        
        # Get interaction rewards from kernel
        interaction_rewards = {
            'likes_mccc': (track.like_count or 0) * 0.00023,
            'boosts_mccc': (track.boost_count or 0) * 0.00023,
            'followers_mccc': (track.track_followers_count or 0) * 0.025,
            'downloads_mccc': (track.downloads_count or 0) * 0.231,
            'comments_mccc': (track.comment_count or 0) * 0.00023,
        }
        
        # Calculate total MCCC
        total_mccc = (
            float(playtime_delta['viewer']['mccc']) +
            float(playtime_delta['creator']['mccc']) +
            float(playtime_delta['chain']['mccc']) +
            sum(interaction_rewards.values())
        )
        
        # Get actual listenings count
        track_listenings_count = _get_track_listenings_count(track.id, db)
        
        return {
            'id': track.id,
            'title': track.title,
            'artistname': track.artistname,
            'username': track_owner.username if track_owner else "Unknown",
            'encoded_title': quote_plus(track.title),
            'genre': track.genre,
            'uploaded_at': track.uploaded_at,
            'audio_filename': track.audio_filename,
            'track_image_filename': track.track_image_filename,
            'background_image_filename': track.background_image_filename,
            'video_filename': track.video_filename,
            'listenings': track_listenings_count,
            'playtime': playtime,
            'like_count': track.like_count,
            'boost_count': track.boost_count,
            'track_followers_count': track.track_followers_count,
            'downloads_count': track.downloads_count,
            'description': track.description,
            'type': track.type,
            'listener_mccc': float(playtime_delta['viewer']['mccc']),
            'creator_mccc': float(playtime_delta['creator']['mccc']),
            'chain_mccc': float(playtime_delta['chain']['mccc']),
            'total_mccc': round(total_mccc, 10),
            'available_owner_gas': getattr(track_owner, 'gas_balance', 0) or 0,
            'likes_mccc': interaction_rewards['likes_mccc'],
            'boosts_mccc': interaction_rewards['boosts_mccc'],
            'followers_mccc': interaction_rewards['followers_mccc'],
            'downloads_mccc': interaction_rewards['downloads_mccc'],
            'comments_mccc': interaction_rewards['comments_mccc'],
        }
    
    def _get_current_user_metadata(user_id, db):
        """Get current user's interaction metadata."""
        return {
            'likes': _get_user_like_counts(user_id, db),
            'boosts': _get_user_boost_counts(user_id, db),
            'comments': _get_user_comment_counts(user_id, db),
            'downloads': _get_user_download_counts(user_id, db),
            'followers': _get_user_follower_counts(user_id, db),
            'listens': _get_user_listen_counts(user_id, db),
            'playtime': _get_user_playtime(user_id, db),
        }
    
    def _get_track_listenings_count(track_id, db):
        """Get actual listenings count for track."""
        UserListening = _get_model('UserListening')
        return db.session.query(func.count(UserListening.id))\
            .filter(UserListening.track_id == track_id)\
            .scalar() or 0
    
    def _get_tracks_by_genre(base_genre, page, per_page, sort_order, db):
        """Get tracks by genre with pagination."""
        from sqlalchemy.orm import aliased
        
        Track = _get_model('Track')
        User = _get_model('User')
        
        TrackOwner = aliased(User, name='track_owner')
        query = db.session.query(Track, TrackOwner).join(TrackOwner, Track.user_id == TrackOwner.id)\
            .filter(Track.genre.ilike(f"%{base_genre}%"))
        
        if sort_order == 'oldest':
            query = query.order_by(Track.uploaded_at.asc())
        else:
            query = query.order_by(Track.uploaded_at.desc())
        
        pagination = query.paginate(page=page, per_page=per_page, error_out=False)
        return pagination.items
    
    def _get_user_like_counts(user_id, db):
        """Get user's like counts by track."""
        UserLike = _get_model('UserLike')
        user_likes = db.session.query(UserLike).filter_by(user_id=user_id).all()
        return {ul.track_id: ul.like_count for ul in user_likes}
    
    def _get_user_boost_counts(user_id, db):
        """Get user's boost counts by track."""
        UserBoost = _get_model('UserBoost')
        user_boosts = db.session.query(UserBoost).filter_by(user_id=user_id).all()
        return {ur.track_id: ur.boost_count for ur in user_boosts}
    
    def _get_user_comment_counts(user_id, db):
        """Get user's comment counts by track."""
        Commentings = _get_model('Commentings')
        user_comments = db.session.query(Commentings).filter_by(user_id=user_id).all()
        return {uc.track_id: uc.comment_count for uc in user_comments}
    
    def _get_user_download_counts(user_id, db):
        """Get user's download counts by track."""
        Downloadings = _get_model('Downloadings')
        user_downloads = db.session.query(Downloadings).filter_by(user_id=user_id).all()
        return {ud.track_id: ud.download_count for ud in user_downloads}
    
    def _get_user_follower_counts(user_id, db):
        """Get user's follower counts by track."""
        TrackFollower = _get_model('TrackFollower')
        user_track_followers = db.session.query(TrackFollower).filter_by(follower_id=user_id).all()
        return {f.track_id: 1 for f in user_track_followers}
    
    def _get_user_listen_counts(user_id, db):
        """Get user's listen counts by track."""
        UserListening = _get_model('UserListening')
        user_listens = db.session.query(UserListening).filter_by(user_id=user_id).all()
        return {ul.track_id: ul.listenings for ul in user_listens}
    
    def _get_user_playtime(user_id, db):
        """Get user's playtime by track."""
        UserListening = _get_model('UserListening')
        user_playtime = db.session.query(UserListening).filter_by(user_id=user_id).all()
        return {p.track_id: (p.playtime or 0) for p in user_playtime}
    
    def _get_model(model_name):
        """Get model class by name."""
        if model_name == 'Track':
            from models import Track
            return Track
        elif model_name == 'User':
            from models import User
            return User
        elif model_name == 'UserListening':
            from models import UserListening
            return UserListening
        elif model_name == 'UserLike':
            from models import UserLike
            return UserLike
        elif model_name == 'UserBoost':
            from models import UserBoost
            return UserBoost
        elif model_name == 'Commentings':
            from models import Commentings
            return Commentings
        elif model_name == 'Downloadings':
            from models import Downloadings
            return Downloadings
        elif model_name == 'TrackFollower':
            from models import TrackFollower
            return TrackFollower
        else:
            raise ValueError(f"Unknown model: {model_name}")
