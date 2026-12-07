@app.route('/top_tracks', methods=['GET'])
def get_top_tracks():
    try:
        # Subquery to count actual listenings from UserListening table
        listenings_subquery = (
            db.session.query(
                UserListening.track_id,
                func.count(UserListening.id).label('listenings_count')
            )
            .group_by(UserListening.track_id)
            .subquery()
        )

        # Fetch the track data along with the original poster's username and calculated score
        tracks_data = (
            db.session.query(
                Track.id,
                Track.title,
                Track.artistname,
                User.username,
                Track.genre,
                Track.uploaded_at,
                Track.audio_filename,
                Track.track_image_filename,
                func.coalesce(listenings_subquery.c.listenings_count, 0).label('listenings'),
                Track.like_count,
                Track.boost_count,
                Track.track_followers_count,
                Track.downloads_count,
                Track.comment_count,
                # Calculate score for the track
                (
                    (func.coalesce(Track.playtime, 0) * Decimal("0.2")) +
                    (func.coalesce(listenings_subquery.c.listenings_count, 0) * 0.2) +
                    (func.coalesce(Track.like_count, 0) * Decimal("0.2")) +
                    (func.coalesce(Track.boost_count, 0) * Decimal("0.2")) +
                    (func.coalesce(Track.track_followers_count, 0) * Decimal("0.3")) +
                    (func.coalesce(Track.downloads_count, 0) * Decimal("0.25")) +
                    (func.coalesce(Track.comment_count, 0) * Decimal("0.25"))
                ).label('score')
            )
            .outerjoin(listenings_subquery, Track.id == listenings_subquery.c.track_id)
            .join(User, Track.user_id == User.id)  # Join Track with User based on user_id
            .order_by(desc('score'))
            .limit(103)
            .all()
        )
    except Exception as e:
        logger.error(f"Error retrieving track data: {e}")
        tracks_data = []

    # Process the tracks data into a list of dictionaries
    processed_tracks_data = [
        {
            'id': track.id,
            'title': track.title,
            'artistname': track.artistname,
            'username': track.username,  # This is the original poster's username
            'encoded_title': quote_plus(track.title),
            'genre': track.genre,
            'uploaded_at': track.uploaded_at,
            'audio_filename': track.audio_filename,
            'track_image_filename': track.track_image_filename,
            'listenings': track.listenings,
            'like_count': track.like_count,
            'boost_count': track.boost_count,
            'track_followers_count': track.track_followers_count,
            'downloads_count': track.downloads_count,
            'score': track.score  # Include the score
        }
        for track in tracks_data
    ]

    return jsonify(processed_tracks_data)

# Top tracks playtime route moved to routes/playtime/top_tracks.py

@app.route('/top_tracks_engagement', methods=['GET'])
def get_top_tracks_by_engagement():
    try:
        tracks_data = (
            db.session.query(
                Track.id,
                Track.title,
                Track.artistname,
                Track.genre,
                (
                    func.coalesce(Track.like_count, 0) +
                    func.coalesce(Track.boost_count, 0) +
                    func.coalesce(Track.comment_count, 0) +
                    func.coalesce(Track.downloads_count, 0) +
                    func.coalesce(Track.track_followers_count, 0)
                ).label('engagement_score')
            )
            .order_by(desc('engagement_score'))
            .limit(50)
            .all()
        )
    except Exception as e:
        logger.error(f"Error retrieving engagement data: {e}")
        tracks_data = []

    return jsonify([
        {
            'id': track.id,
            'title': track.title,
            'artistname': track.artistname,
            'genre': track.genre,
            'track_genre': track.genre,
            'engagement_score': track.engagement_score
        }
        for track in tracks_data
    ])


@app.route('/highest_valuable')
def highest_valuable_tracks():
    # Constants for MCCC calculations
    MCCC_PER_SEC_LISTENER = 0.0000003521316
    MCCC_PER_SEC_CREATOR = 0.00000000361
    MCCC_PER_SEC_CHAIN = 0.00000000301

    # Get tracks with owners
    tracks_data = db.session.query(Track, User).join(User, Track.user_id == User.id).all()

    processed_tracks_data = []

    for track, owner in tracks_data:
        playtime = track.playtime or 0
        listener_mccc = round(playtime * MCCC_PER_SEC_LISTENER, 10)
        creator_mccc = round(playtime * MCCC_PER_SEC_CREATOR, 10)
        chain_mccc = round(playtime * MCCC_PER_SEC_CHAIN, 10)
        likes_mccc = (track.like_count or 0) * 0.000466
        boosts_mccc = (track.boost_count or 0) * 0.000466
        followers_mccc = (track.track_followers_count or 0) * 0.025
        downloads_mccc = (track.downloads_count or 0) * 0.231
        comments_mccc = (track.comment_count or 0) * 0.000466
        total_mccc = round(listener_mccc + creator_mccc + chain_mccc + likes_mccc + boosts_mccc + followers_mccc + downloads_mccc + comments_mccc, 10)

        # Get actual listenings count from UserListening table
        track_listenings_count = db.session.query(func.count(UserListening.id))\
            .filter(UserListening.track_id == track.id)\
            .scalar() or 0

        processed_tracks_data.append({
            'id': track.id,
            'title': track.title,
            'trackname': track.trackname,
            'artistname': track.artistname,
            'username': owner.username,
            'encoded_title': quote_plus(track.title),
            'genre': track.genre,
            'uploaded_at': track.uploaded_at,
            'audio_filename': track.audio_filename,
            'track_image_filename': track.track_image_filename,
            'listenings': track_listenings_count,
            'playtime': playtime,
            'track_followers_count': track.track_followers_count,
            'downloads_count': track.downloads_count,
            'description': track.description,
            'total_mccc': total_mccc,
            'owner_gas_balance': owner.gas_balance or 0
        })

    # Sort by total_mccc descending
    top_valuable_tracks = sorted(processed_tracks_data, key=lambda x: x['total_mccc'], reverse=True)

    return render_template(
        'highest_valuable.html',
        title='Most Valuable',
        top_tracks=top_valuable_tracks[:103]  # show top 103
    )

@app.route('/top_tracks_mccc_value', methods=['GET'])
def top_tracks_mccc_value():
    # Constants for McCC calculations
    MCCC_PER_SEC_LISTENER = 0.0000003521316
    MCCC_PER_SEC_CREATOR = 0.00000000361
    MCCC_PER_SEC_CHAIN = 0.00000000301

    try:
        # Query tracks with user data
        tracks_data = (
            db.session.query(Track, User)
            .join(User, Track.user_id == User.id)
            .all()
        )

        track_chart_data = []

        for track, owner in tracks_data:
            playtime = track.playtime or 0
            listener_mccc = round(playtime * MCCC_PER_SEC_LISTENER, 10)
            creator_mccc = round(playtime * MCCC_PER_SEC_CREATOR, 10)
            chain_mccc = round(playtime * MCCC_PER_SEC_CHAIN, 10)
            likes_mccc = (track.like_count or 0) * 0.000466
            boosts_mccc = (track.boost_count or 0) * 0.000466
            followers_mccc = (track.track_followers_count or 0) * 0.025
            downloads_mccc = (track.downloads_count or 0) * 0.231
            comments_mccc = (track.comment_count or 0) * 0.000466
            total_mccc = round(listener_mccc + creator_mccc + chain_mccc + likes_mccc + boosts_mccc + followers_mccc + downloads_mccc + comments_mccc, 10)

            track_chart_data.append({
                'id': track.id,
                'title': track.title,
                'artistname': track.artistname,
                'genre': track.genre,
                'track_genre': track.genre,
                'mccc_value': total_mccc
            })

        # Sort by McCC value descending
        sorted_tracks = sorted(track_chart_data, key=lambda x: x['mccc_value'], reverse=True)

        return jsonify(sorted_tracks[:50])  # return top 50 for charting
    except Exception as e:
        logger.error(f"Error generating McCC chart data: {e}")
        return jsonify([]), 500

@app.route('/most_wanted')
def most_wanted():
    likes_subq = db.session.query(
        UserLike.track_id, func.count().label('like_count')
    ).group_by(UserLike.track_id).subquery()

    boosts_subq = db.session.query(
        UserBoost.track_id, func.count().label('boost_count')
    ).group_by(UserBoost.track_id).subquery()

    follows_subq = db.session.query(
        TrackFollower.track_id, func.count().label('follow_count')
    ).group_by(TrackFollower.track_id).subquery()

    downloads_subq = db.session.query(
        Downloadings.track_id, func.count().label('download_count')
    ).group_by(Downloadings.track_id).subquery()

    comments_subq = db.session.query(
        Commentings.track_id, func.count().label('comment_count')
    ).group_by(Commentings.track_id).subquery()

    listenings_subq = db.session.query(
        UserListening.track_id, func.count().label('listenings_count')
    ).group_by(UserListening.track_id).subquery()

    # Query tracks, join subqueries and User
    query = db.session.query(
        Track,
        User,
        func.coalesce(likes_subq.c.like_count, 0).label("likes"),
        func.coalesce(boosts_subq.c.boost_count, 0).label("boosts"),
        func.coalesce(follows_subq.c.follow_count, 0).label("follows"),
        func.coalesce(downloads_subq.c.download_count, 0).label("downloads"),
        func.coalesce(comments_subq.c.comment_count, 0).label("comments"),
        func.coalesce(listenings_subq.c.listenings_count, 0).label("listenings")
    ).select_from(Track)\
     .join(User, Track.user_id == User.id)\
     .outerjoin(likes_subq, likes_subq.c.track_id == Track.id)\
     .outerjoin(boosts_subq, boosts_subq.c.track_id == Track.id)\
     .outerjoin(follows_subq, follows_subq.c.track_id == Track.id)\
     .outerjoin(downloads_subq, downloads_subq.c.track_id == Track.id)\
     .outerjoin(comments_subq, comments_subq.c.track_id == Track.id)\
     .outerjoin(listenings_subq, listenings_subq.c.track_id == Track.id)\
     .order_by(Track.playtime.desc())\
     .limit(103)

    tracks_data = query.all()

    # Constants for MCCC calculations
    MCCC_PER_SEC_LISTENER = 0.0000003521316
    MCCC_PER_SEC_CREATOR = 0.00000000361
    MCCC_PER_SEC_CHAIN = 0.00000000301

    processed_tracks_data = []

    for track, owner, likes, boosts, follows, downloads, comments, listenings in tracks_data:
        playtime = track.playtime or 0
        listener_mccc = round(playtime * MCCC_PER_SEC_LISTENER, 10)
        creator_mccc = round(playtime * MCCC_PER_SEC_CREATOR, 10)
        chain_mccc = round(playtime * MCCC_PER_SEC_CHAIN, 10)
        likes_mccc = (track.like_count or 0) * 0.000466
        boosts_mccc = (track.boost_count or 0) * 0.000466
        followers_mccc = (track.track_followers_count or 0) * 0.025
        downloads_mccc = (track.downloads_count or 0) * 0.231
        comments_mccc = (track.comment_count or 0) * 0.000466
        total_mccc = round(listener_mccc + creator_mccc + chain_mccc + likes_mccc + boosts_mccc + followers_mccc + downloads_mccc + comments_mccc, 10)

        processed_tracks_data.append({
            'id': track.id,
            'title': track.title,
            'trackname': track.trackname,
            'artistname': track.artistname,
            'username': owner.username,
            'encoded_title': quote_plus(track.title),
            'genre': track.genre,
            'uploaded_at': track.uploaded_at,
            'audio_filename': track.audio_filename,
            'track_image_filename': track.track_image_filename,
            'listenings': listenings,
            'playtime': playtime,
            'track_followers_count': follows,
            'downloads_count': downloads,
            'description': track.description,
            'total_mccc': total_mccc,
            'owner_gas_balance': owner.gas_balance or 0
        })

    return render_template('most_wanted.html', tracks=processed_tracks_data, TIER_ORDER=TIER_ORDER,
                                               TIER_REQUIREMENTS=TIER_REQUIREMENTS, TIER_ICONS=TIER_ICONS)

@app.route('/top_chainers')
def top_chainers():
    # Subquery: Total listening time per user
    listening_subq = db.session.query(
        UserListening.user_id,
        func.coalesce(func.sum(UserListening.playtime), 0).label('total_listening_time')
    ).group_by(UserListening.user_id).subquery()

    # Subquery: Total playtime RECEIVED by each user's tracks
    received_subq = db.session.query(
        Track.user_id.label('user_id'),
        func.coalesce(func.sum(Track.playtime), 0).label('total_received_playtime')
    ).group_by(Track.user_id).subquery()

    # Subquery: Number of tracks uploaded per user
    tracks_count_subq = db.session.query(
        Track.user_id,
        func.count(Track.id).label('tracks_uploaded')
    ).group_by(Track.user_id).subquery()

    # Subquery: Personal interactions received per user
    personal_interactions_subq = db.session.query(
        PInteraction.user_id.label('user_id'),
        func.count(PInteraction.id).label('personal_interactions')
    ).group_by(PInteraction.user_id).subquery()

    # Subquery: Track interactions received per track uploader
    track_interactions_subq = (
        db.session.query(
            Track.user_id.label('user_id'),
            func.coalesce(func.count(TInteraction.id), 0).label('track_interactions'),
        )
        .select_from(Track)
        .outerjoin(TInteraction, TInteraction.track_id == Track.id)
        .group_by(Track.user_id)
        .subquery()
    )

    # Subquery: Personal interactions sent per user
    pinter_sent_subq = db.session.query(
        PInteraction.user_id.label('user_id'),
        func.count(PInteraction.id).label('pinter')
    ).group_by(PInteraction.user_id).subquery()

    # Subquery: Track interactions sent per user
    tinter_sent_subq = db.session.query(
        TInteraction.user_id.label('user_id'),
        func.count(TInteraction.id).label('tinter_sent')
    ).group_by(TInteraction.user_id).subquery()

    # Query all relevant user data
    users = db.session.query(
        User.id,
        User.username,
        User.badge,
        User.mccc_balance,
        User.fuel_balance,
        User.gas_balance,
        User.itc_balance,
        User.is_deleted,
        func.coalesce(listening_subq.c.total_listening_time, 0).label('total_listening_time'),
        func.coalesce(received_subq.c.total_received_playtime, 0).label('total_received_playtime'),
        func.coalesce(tracks_count_subq.c.tracks_uploaded, 0).label('tracks_uploaded'),
        func.coalesce(personal_interactions_subq.c.personal_interactions, 0).label('personal_interactions'),
        func.coalesce(track_interactions_subq.c.track_interactions, 0).label('track_interactions'),
        func.coalesce(pinter_sent_subq.c.pinter, 0).label('pinter'),
        func.coalesce(tinter_sent_subq.c.tinter_sent, 0).label('tinter_sent')
    ).select_from(User)\
    .filter(User.is_deleted == False) \
    .outerjoin(listening_subq, listening_subq.c.user_id == User.id) \
    .outerjoin(received_subq, received_subq.c.user_id == User.id) \
    .outerjoin(tracks_count_subq, tracks_count_subq.c.user_id == User.id) \
    .outerjoin(personal_interactions_subq, personal_interactions_subq.c.user_id == User.id) \
    .outerjoin(track_interactions_subq, track_interactions_subq.c.user_id == User.id) \
    .outerjoin(pinter_sent_subq, pinter_sent_subq.c.user_id == User.id) \
    .outerjoin(tinter_sent_subq, tinter_sent_subq.c.user_id == User.id) \
    .distinct() \
    .all()

    # Calculate max values for normalization (avoid division by zero)
    max_values = {
        'mccc': max([u.mccc_balance or 0 for u in users] or [1]),
        'playtime': max([u.total_listening_time or 0 for u in users] or [1]),
        'playtime2': max([u.total_received_playtime or 0 for u in users] or [1]),
        'fuel': max([u.fuel_balance or 0 for u in users] or [1]),
        'gas': max([u.gas_balance or 0 for u in users] or [1]),
        'itc': max([u.itc_balance or 0 for u in users] or [1]),
        'pinter': max([u.pinter or 0 for u in users] or [1]),
        'tinter': max([u.track_interactions or 0 for u in users] or [1]),
        'sent': max([(u.pinter or 0) + (u.tinter_sent or 0) for u in users] or [1])
    }
    
    # Ensure no zero values for division
    for key in ['mccc', 'playtime', 'playtime2', 'fuel', 'gas', 'itc', 'pinter', 'tinter', 'sent']:
        if max_values[key] == 0:
            max_values[key] = 1  # Set to 1 to avoid division by zero

    # Prepare user data with weighted scores
    weighted_users = []
    for u in users:
        total_sent = (u.pinter or 0) + (u.tinter_sent or 0)
        score = (
            (u.mccc_balance or 0) / max_values['mccc'] * 0.18 +
            (u.total_listening_time or 0) / max_values['playtime'] * 0.18 +
            (u.total_received_playtime or 0) / max_values['playtime2'] * 0.135 +
            (u.fuel_balance or 0) / max_values['fuel'] * 0.0675 +
            (u.gas_balance or 0) / max_values['gas'] * 0.0675 +
            (u.itc_balance or 0) / max_values['itc'] * 0.10 +
            (u.pinter or 0) / (max_values['pinter'] or 1) * 0.135 +
            (u.track_interactions or 0) / (max_values['tinter'] or 1) * 0.135
        )

        itc_val = float(u.itc_balance or 0)
        if itc_val == 0:
            formatted_itc = 0
        elif itc_val < 0.0001:
            formatted_itc = f"{itc_val:.8f}".rstrip('0')
        else:
            formatted_itc = round(itc_val, 6)

        weighted_users.append({
            'id': u.id,
            'username': u.username,
            'badge': u.badge,
            'mccc_balance': round(u.mccc_balance or 0, 6),
            'fuel_balance': round(u.fuel_balance or 0, 6),
            'gas_balance': round(u.gas_balance or 0, 6),
            'itc_balance': formatted_itc,
            'total_listening_time': u.total_listening_time or 0,
            'total_received_playtime': u.total_received_playtime or 0,
            'tracks_uploaded': u.tracks_uploaded or 0,
            'personal_interactions': u.personal_interactions or 0,
            'track_interactions': u.track_interactions or 0,
            'total_sent_interactions': total_sent,
            'score': round(score, 6)
        })

    # Sort by score descending
    weighted_users.sort(key=lambda x: x['score'], reverse=True)

    return render_template('top_chainers.html', users=weighted_users, TIER_ICONS=TIER_ICONS)


@app.route('/feed')
def feed():
    limit = 9
    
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

    # Subqueries for counts (same as you have)
    like_subq = db.session.query(
        UserLike.track_id,
        func.count(UserLike.id).label('like_count')
    ).group_by(UserLike.track_id).subquery()

    boost_subq = db.session.query(
        UserBoost.track_id,
        func.count(UserBoost.id).label('boost_count')
    ).group_by(UserBoost.track_id).subquery()

    follow_subq = db.session.query(
        TrackFollower.track_id,
        func.count(TrackFollower.id).label('follow_count')
    ).group_by(TrackFollower.track_id).subquery()

    download_subq = db.session.query(
        Downloadings.track_id,
        func.count(Downloadings.id).label('download_count')
    ).group_by(Downloadings.track_id).subquery()

    comment_subq = db.session.query(
        Commentings.track_id,
        func.count(Commentings.id).label('comment_count')
    ).group_by(Commentings.track_id).subquery()

    # Constants for MCCC calculation (from your /most_wanted)
    MCCC_PER_SEC_LISTENER = 0.0000003521316
    MCCC_PER_SEC_CREATOR = 0.00000000361
    MCCC_PER_SEC_CHAIN = 0.00000000301

    def get_top_tracks(metric_label):
        # Simple query without aliases to avoid SQL generation issues
        results = db.session.execute(text("""
            SELECT 
                t.id, t.user_id, t.artist_id, t.artistname, t.trackname, t.title,
                t.audio_filename, t.track_image_filename, t.waveform_image_filename,
                t.background_image_filename, t.video_filename, t.uploaded_at,
                t.file_hash, t.upload_count, t.genre, t.listenings,
                t.total_given_playtime, t.total_received_playtime,
                t.total_given_listenings, t.total_received_listenings, t.playtime,
                t.length, t.description, t.downloads_count, t.like_count,
                t.boost_count, t.track_followers_count, t.comment_count,
                t.start_time, t.current_playtime, t.last_saved_playtime,
                t.pending_playtimes, t.general_playtime, t.end_time,
                t.is_playing, t.time_difference, t.status, t.listened_by,
                t.user_given_total_listenings, t.timestamp, t.type,
                t.stored_mccc, t.track_coin_cap, t.last_coin_gen,
                t.last_generated, t.days_since_last_claim, t.mccc,
                t.fuel, t.gas, t.progression_json, t.attraction_score,
                t.roi, t.fuel_cost, t.gas_cost, t.track_type,
                t.is_deleted, t.deleted_at, t.deleted_by_user_id,
                t.original_artist, t.chain_head_id,
                u.username,
                COALESCE(like_counts.like_count, 0) as like_count,
                COALESCE(boost_counts.boost_count, 0) as boost_count,
                COALESCE(follow_counts.follow_count, 0) as follow_count,
                COALESCE(download_counts.download_count, 0) as download_count,
                COALESCE(comment_counts.comment_count, 0) as comment_count
            FROM track t
            JOIN user u ON t.user_id = u.id
            LEFT OUTER JOIN (
                SELECT track_id, COUNT(id) as like_count 
                FROM user_like 
                GROUP BY track_id
            ) like_counts ON t.id = like_counts.track_id
            LEFT OUTER JOIN (
                SELECT track_id, COUNT(id) as boost_count 
                FROM user_boost 
                GROUP BY track_id
            ) boost_counts ON t.id = boost_counts.track_id
            LEFT OUTER JOIN (
                SELECT track_id, COUNT(id) as follow_count 
                FROM track_follower 
                GROUP BY track_id
            ) follow_counts ON t.id = follow_counts.track_id
            LEFT OUTER JOIN (
                SELECT track_id, COUNT(id) as download_count 
                FROM downloadings 
                GROUP BY track_id
            ) download_counts ON t.id = download_counts.track_id
            LEFT OUTER JOIN (
                SELECT track_id, COUNT(id) as comment_count 
                FROM commentings 
                GROUP BY track_id
            ) comment_counts ON t.id = comment_counts.track_id
            ORDER BY {} DESC
            LIMIT :limit
        """.format(metric_label)), {'limit': limit}).fetchall()

        processed = []
        for row in results:
            # Create a Track object and populate it from the row
            track = Track()
            for column in Track.__table__.columns:
                try:
                    setattr(track, column.name, getattr(row, column.name))
                except AttributeError:
                    # Column doesn't exist in query result, use default value
                    setattr(track, column.name, None)
            
            username = row.username
            like_count = row.like_count
            boost_count = row.boost_count
            follow_count = row.follow_count
            download_count = row.download_count
            comment_count = row.comment_count
            
            playtime = track.playtime or 0
            listener_mccc = round(playtime * MCCC_PER_SEC_LISTENER, 10)
            creator_mccc = round(playtime * MCCC_PER_SEC_CREATOR, 10)
            chain_mccc = round(playtime * MCCC_PER_SEC_CHAIN, 10)
            likes_mccc = (track.like_count or 0) * 0.000466
            boosts_mccc = (track.boost_count or 0) * 0.000466
            followers_mccc = (track.track_followers_count or 0) * 0.025
            downloads_mccc = (track.downloads_count or 0) * 0.231
            comments_mccc = (track.comment_count or 0) * 0.000466
            total_mccc = round(listener_mccc + creator_mccc + chain_mccc + likes_mccc + boosts_mccc + followers_mccc + downloads_mccc + comments_mccc, 10)
            
            listenings = db.session.query(func.count(UserListening.id)).filter(UserListening.track_id == track.id).scalar() or 0
            
            processed.append({
                'id': track.id,
                'title': track.title,
                'trackname': track.trackname,
                'artistname': track.artistname,
                'username': username,
                'encoded_title': quote_plus(track.title),
                'genre': track.genre,
                'uploaded_at': track.uploaded_at,
                'audio_filename': track.audio_filename,
                'track_image_filename': track.track_image_filename,
                'listenings': listenings,
                'playtime': playtime,
                'download_count': download_count,
                'follow_count': follow_count,
                'like_count': like_count,
                'boost_count': boost_count,
                'comment_count': comment_count,
                'total_mccc': total_mccc,
            })

        return processed

    feed_data = {
        "❤️ Most Liked ❤️": get_top_tracks('like_count'),
        "🚀 Most Boosted 🚀": get_top_tracks('boost_count'),
        "🕵️‍♀️ Most Followed 🕵️‍♀️": get_top_tracks('follow_count'),
        "💾 Most Downloaded 💾": get_top_tracks('download_count'),
        "💬 Most Commented 💬": get_top_tracks('comment_count'),
    }

    return render_template('feed.html', feed_data=feed_data)

@app.route('/feed-temps')
def feed_temps():
    limit = 9

    # Subqueries for counts (same as you have)
    like_subq = db.session.query(
        UserLike.track_id,
        func.count(UserLike.id).label('like_count')
    ).group_by(UserLike.track_id).subquery()

    boost_subq = db.session.query(
        UserBoost.track_id,
        func.count(UserBoost.id).label('boost_count')
    ).group_by(UserBoost.track_id).subquery()

    follow_subq = db.session.query(
        TrackFollower.track_id,
        func.count(TrackFollower.id).label('follow_count')
    ).group_by(TrackFollower.track_id).subquery()

    download_subq = db.session.query(
        Downloadings.track_id,
        func.count(Downloadings.id).label('download_count')
    ).group_by(Downloadings.track_id).subquery()

    comment_subq = db.session.query(
        Commentings.track_id,
        func.count(Commentings.id).label('comment_count')
    ).group_by(Commentings.track_id).subquery()

    # Constants for MCCC calculation
    MCCC_PER_SEC_LISTENER = 0.0000003521316
    MCCC_PER_SEC_CREATOR = 0.00000000361
    MCCC_PER_SEC_CHAIN = 0.00000000301

    def get_trending_tracks(metric_label, time_filter=None):
        query = db.session.query(
            Track,
            User.username,
            func.coalesce(like_subq.c.like_count, 0).label('like_count'),
            func.coalesce(boost_subq.c.boost_count, 0).label('boost_count'),
            func.coalesce(follow_subq.c.follow_count, 0).label('follow_count'),
            func.coalesce(download_subq.c.download_count, 0).label('download_count'),
            func.coalesce(comment_subq.c.comment_count, 0).label('comment_count')
        ).select_from(Track)\
         .join(User, Track.user_id == User.id)\
         .outerjoin(like_subq, like_subq.c.track_id == Track.id)\
         .outerjoin(boost_subq, boost_subq.c.track_id == Track.id)\
         .outerjoin(follow_subq, follow_subq.c.track_id == Track.id)\
         .outerjoin(download_subq, download_subq.c.track_id == Track.id)\
         .outerjoin(comment_subq, comment_subq.c.track_id == Track.id)

        # Apply time filter if specified
        if time_filter:
            if time_filter == 'recent':
                query = query.filter(Track.uploaded_at >= datetime.utcnow() - timedelta(days=7))
            elif time_filter == 'hot':
                query = query.filter(Track.uploaded_at >= datetime.utcnow() - timedelta(days=3))
            elif time_filter == 'fresh':
                query = query.filter(Track.uploaded_at >= datetime.utcnow() - timedelta(days=1))

        results = query.order_by(db.desc(text(metric_label))).limit(limit).all()

        processed = []
        for track, username, like_count, boost_count, follow_count, download_count, comment_count in results:
            playtime = track.playtime or 0
            listener_mccc = round(playtime * MCCC_PER_SEC_LISTENER, 10)
            creator_mccc = round(playtime * MCCC_PER_SEC_CREATOR, 10)
            chain_mccc = round(playtime * MCCC_PER_SEC_CHAIN, 10)
            likes_mccc = (track.like_count or 0) * 0.000466
            boosts_mccc = (track.boost_count or 0) * 0.000466
            followers_mccc = (track.track_followers_count or 0) * 0.025
            downloads_mccc = (track.downloads_count or 0) * 0.231
            comments_mccc = (track.comment_count or 0) * 0.000466
            total_mccc = round(listener_mccc + creator_mccc + chain_mccc + likes_mccc + boosts_mccc + followers_mccc + downloads_mccc + comments_mccc, 10)

            listenings_count = db.session.query(func.count(UserListening.id)).filter(UserListening.track_id == track.id).scalar() or 0

            processed.append({
                'id': track.id,
                'title': track.title,
                'trackname': track.trackname,
                'artistname': track.artistname,
                'username': username,
                'encoded_title': quote_plus(track.title),
                'genre': track.genre,
                'uploaded_at': track.uploaded_at,
                'audio_filename': track.audio_filename,
                'track_image_filename': track.track_image_filename,
                'listenings': listenings_count,
                'playtime': playtime,
                'download_count': download_count,
                'follow_count': follow_count,
                'like_count': like_count,
                'boost_count': boost_count,
                'comment_count': comment_count,
                'total_mccc': total_mccc,
            })

        return processed

    feed_data = {
        "🔥 Hot This Week 🔥": get_trending_tracks('like_count', 'recent'),
        "⚡ Rising Fast ⚡": get_trending_tracks('boost_count', 'recent'),
        "🌟 New Discoveries 🌟": get_trending_tracks('follow_count', 'fresh'),
        "📈 Trending Up 📈": get_trending_tracks('download_count', 'recent'),
        "💭 Active Discussions 💭": get_trending_tracks('comment_count', 'hot'),
        "💎 Highest McCC Value 💎": get_trending_tracks('playtime', 'recent'),
    }

    return render_template('feed_temps.html', feed_data=feed_data)

@app.route('/recommendation')
@login_required
def recommendation():
    # Constants
    MCCC_PER_SEC_LISTENER = 0.0000003521316
    MCCC_PER_SEC_CREATOR = 0.00000000361
    MCCC_PER_SEC_CHAIN = 0.00000000301

    # Get genres listened to by current user
    listened_genres = (
        db.session.query(Track.genre)
        .join(UserListening, UserListening.track_id == Track.id)
        .filter(UserListening.user_id == current_user.id)
        .distinct()
        .all()
    )
    listened_genres = [g[0] for g in listened_genres if g[0]]

    if not listened_genres:
        flash("You haven't listened to enough tracks yet to get recommendations 💡", 'info')
        return render_template('recommendation.html', recommendations=[])

    # Subqueries for counts
    like_subq = db.session.query(UserLike.track_id, func.count(UserLike.id).label('like_count')).group_by(UserLike.track_id).subquery()
    boost_subq = db.session.query(UserBoost.track_id, func.count(UserBoost.id).label('boost_count')).group_by(UserBoost.track_id).subquery()
    follow_subq = db.session.query(TrackFollower.track_id, func.count(TrackFollower.id).label('follow_count')).group_by(TrackFollower.track_id).subquery()
    download_subq = db.session.query(Downloadings.track_id, func.count(Downloadings.id).label('download_count')).group_by(Downloadings.track_id).subquery()
    comment_subq = db.session.query(Commentings.track_id, func.count(Commentings.id).label('comment_count')).group_by(Commentings.track_id).subquery()

    # Fetch recommended tracks
    raw_tracks = db.session.query(
        Track,
        User,
        User.gas_balance,
        func.coalesce(like_subq.c.like_count, 0),
        func.coalesce(boost_subq.c.boost_count, 0),
        func.coalesce(follow_subq.c.follow_count, 0),
        func.coalesce(download_subq.c.download_count, 0),
        func.coalesce(comment_subq.c.comment_count, 0)
    ).select_from(Track)\
     .join(User, Track.user_id == User.id)\
     .outerjoin(like_subq, like_subq.c.track_id == Track.id)\
     .outerjoin(boost_subq, boost_subq.c.track_id == Track.id)\
     .outerjoin(follow_subq, follow_subq.c.track_id == Track.id)\
     .outerjoin(download_subq, download_subq.c.track_id == Track.id)\
     .outerjoin(comment_subq, comment_subq.c.track_id == Track.id)\
     .filter(Track.genre.in_(listened_genres), Track.user_id != current_user.id)\
     .all()

    # Process and calculate MCCC
    track_data = []
    for track, owner, gas_balance, like_count, boost_count, follow_count, download_count, comment_count in raw_tracks:
        playtime = track.playtime or 0
        listener_mccc = round(playtime * MCCC_PER_SEC_LISTENER, 10)
        creator_mccc = round(playtime * MCCC_PER_SEC_CREATOR, 10)
        chain_mccc = round(playtime * MCCC_PER_SEC_CHAIN, 10)
        likes_mccc = (track.like_count or 0) * 0.000466
        boosts_mccc = (track.boost_count or 0) * 0.000466
        followers_mccc = (track.track_followers_count or 0) * 0.025
        downloads_mccc = (track.downloads_count or 0) * 0.231
        comments_mccc = (track.comment_count or 0) * 0.000466
        total_mccc = round(listener_mccc + creator_mccc + chain_mccc + likes_mccc + boosts_mccc + followers_mccc + downloads_mccc + comments_mccc, 10)

        track_data.append({
            'track': track,
            'trackname': track.trackname,
            'encoded_title': track.title.replace(' ', '+'),  # <-- Add this
            'owner': owner,
            'total_mccc': total_mccc,
            'gas_balance': gas_balance,
            'like_count': like_count,
            'boost_count': boost_count,
            'follow_count': follow_count,
            'download_count': download_count,
            'comment_count': comment_count
        })

    sorted_tracks = sorted(track_data, key=lambda x: x['total_mccc'], reverse=True)[:30]
    return render_template('recommendation.html', recommendations=sorted_tracks)