# KI-IX API Routes
@app.route("/api/ki-index/advertising", methods=['GET'])
def ki_index_advertising():
    """KI-IX advertising index endpoint"""
    try:
        campaigns = AdvertisingCampaign.query.filter(
            AdvertisingCampaign.is_active == True,
            AdvertisingCampaign.start_date <= datetime.utcnow(),
            (AdvertisingCampaign.end_date.is_(None)) | (AdvertisingCampaign.end_date >= datetime.utcnow())
        ).order_by(AdvertisingCampaign.created_at.desc()).limit(50).all()

        items = []
        for campaign in campaigns:
            advertiser = Advertiser.query.get(campaign.advertiser_id)
            items.append({
                'uid': f'ad_{campaign.id}',
                'title': campaign.title,
                'subtitle': f'by {advertiser.brand_name if advertiser else "Unknown"}',
                'description': campaign.description or '',
                'source': 'advertising',
                'kind': 'ad',
                'route': f'/advertising-active/{campaign.id}',
                'timestamp': int(campaign.created_at.timestamp()) if campaign.created_at else None,
                'meta': {
                    'ad_type': campaign.ad_type,
                    'reward_mccc': float(campaign.reward_mccc or 0),
                    'total_views': campaign.total_views,
                    'is_active': campaign.is_active,
                    'advertiser': advertiser.brand_name if advertiser else "Unknown",
                    'company_name': advertiser.brand_name if advertiser else "Unknown"
                }
            })

        return jsonify({'items': items, 'cursor': len(items), 'deleted': []})
    except Exception as e:
        app.logger.error(f"Error in ki_index_advertising: {str(e)}")
        import traceback
        app.logger.error(traceback.format_exc())
        return jsonify({'items': [], 'cursor': 0, 'deleted': []})


@app.route("/api/ki-index/trading", methods=['GET'])
def ki_index_trading():
    """KI-IX trading market index endpoint"""
    try:
        # Get all trade offers (including closed ones for search)
        all_offers = TradeOffer.query.order_by(TradeOffer.created_at.desc()).limit(100).all()

        items = []
        for offer in all_offers:
            user_from = User.query.get(offer.user_from_id)
            if user_from and not user_from.is_deleted:
                # Create searchable title with amounts
                title = f'Trade {offer.amount_from} {offer.resource_from.upper()} for {offer.amount_to} {offer.resource_to.upper()}'
                status_label = f'({offer.status.upper()})' if offer.status != 'open' else ''
                subtitle = f'by {user_from.username} • {status_label}'

                items.append({
                    'uid': f'trade_offer_{offer.id}',
                    'title': title,
                    'subtitle': subtitle,
                    'description': f'P2P Trade Offer #{offer.id}',
                    'source': 'trading',
                    'kind': 'trade_offer',
                    'route': '/trading-market',
                    'timestamp': int(offer.created_at.timestamp()) if offer.created_at else None,
                    'meta': {
                        'resource_from': offer.resource_from,
                        'resource_to': offer.resource_to,
                        'amount_from': float(offer.amount_from or 0),
                        'amount_to': float(offer.amount_to or 0),
                        'status': offer.status,
                        'username': user_from.username,
                        'user_id': user_from.id
                    }
                })

        # Also include recent completed trades
        recent_trades = Trade.query.order_by(Trade.timestamp.desc()).limit(50).all()
        for trade in recent_trades:
            from_user = User.query.get(trade.from_user_id)
            to_user = User.query.get(trade.to_user_id)

            title = f'Completed Trade: {trade.amount} {trade.trade_type.upper()}'
            subtitle = f'From {from_user.username if from_user else "Unknown"} to {to_user.username if to_user else "Unknown"}'

            items.append({
                'uid': f'trade_executed_{trade.id}',
                'title': title,
                'subtitle': subtitle,
                'description': f'Blockchain Trade Execution #{trade.id}',
                'source': 'trading',
                'kind': 'trade_executed',
                'route': '/I3lockchain',
                'timestamp': int(trade.timestamp.timestamp()) if trade.timestamp else None,
                'meta': {
                    'trade_type': trade.trade_type,
                    'amount': float(trade.amount or 0),
                    'from_user_id': trade.from_user_id,
                    'to_user_id': trade.to_user_id,
                    'mined': trade.mined
                }
            })

        app.logger.info(f"KI-IX Trading: Found {len(items)} trade objects")
        return jsonify({'items': items, 'cursor': len(items), 'deleted': []})
    except Exception as e:
        app.logger.error(f"Error in ki_index_trading: {str(e)}")
        import traceback
        app.logger.error(traceback.format_exc())
        return jsonify({'items': [], 'cursor': 0, 'deleted': []})


@app.route("/api/ki-index/blockchain", methods=['GET'])
def ki_index_blockchain():
    """KI-IX blockchain index endpoint"""
    try:
        # Get recent blocks from multiple block types
        blocks = []
        
        # Get I3 blocks
        i3_blocks = I3Block.query.order_by(I3Block.created_at.desc()).limit(20).all()
        for block in i3_blocks:
            uid = f"i3block_{block.id}"
            blocks.append({
                'id': uid,
                'uid': uid,
                'title': f'I3 Block #{block.id}',
                'subtitle': f'Created at {block.created_at.strftime("%Y-%m-%d %H:%M") if block.created_at else "Unknown"}',
                'description': '',
                'type': 'blockchain',
                'kind': 'blockchain',
                'source': 'blockchain',
                'route': '/I3lockchain',
                'timestamp': int(block.created_at.timestamp()) if block.created_at else None,
                'meta': {
                    'block_type': 'i3',
                    'block_hash': block.block_hash[:16] if block.block_hash else None
                }
            })
        
        # Get track blocks
        track_blocks = TrackBlock.query.order_by(TrackBlock.timestamp.desc()).limit(20).all()
        for block in track_blocks:
            uid = f"trackblock_{block.id}"
            blocks.append({
                'id': uid,
                'uid': uid,
                'title': f'Track Block #{block.id}',
                'subtitle': f'{block.title or "Unknown"} by {block.artistname or "Unknown"}',
                'description': '',
                'type': 'blockchain',
                'kind': 'blockchain',
                'source': 'blockchain',
                'route': '/I3lockchain',
                'timestamp': int(block.timestamp.timestamp()) if block.timestamp else None,
                'meta': {
                    'block_type': 'track',
                    'track_id': block.track_id,
                    'listenings': block.listenings
                }
            })
        
        # Sort by timestamp and limit
        blocks.sort(key=lambda x: x['timestamp'] or 0, reverse=True)
        blocks = blocks[:50]
        
        return jsonify({'items': blocks, 'cursor': len(blocks), 'deleted': []})
    except Exception as e:
        app.logger.error(f"Error in ki_index_blockchain: {str(e)}")
        return jsonify({'items': [], 'cursor': 0, 'deleted': []})


@app.route("/api/ki-index/library", methods=['GET'])
def ki_index_library():
    """KI-IX library index endpoint"""
    try:
        tracks = Track.query.filter(
            Track.is_deleted == False
        ).order_by(Track.uploaded_at.desc()).limit(50).all()
        
        items = []
        for track in tracks:
            items.append({
                'uid': f'track_{track.id}',
                'title': track.trackname,
                'subtitle': f'by {track.artistname}',
                'description': track.description or '',
                'source': 'library',
                'kind': 'track',
                'route': f'/track/{track.id}',
                'timestamp': int(track.uploaded_at.timestamp()) if track.uploaded_at else None,
                'meta': {
                    'genre': track.genre,
                    'artist': track.artistname,
                    'listenings': track.listenings,
                    'like_count': track.like_count
                }
            })
        
        return jsonify({'items': items, 'cursor': len(items), 'deleted': []})
    except Exception as e:
        app.logger.error(f"Error in ki_index_library: {str(e)}")
        return jsonify({'items': [], 'cursor': 0, 'deleted': []})


@app.route("/api/ki-index/stream", methods=['GET'])
def ki_index_stream():
    """KI-IX stream index endpoint"""
    try:
        # Get recent listening events
        listenings = UserListening.query.order_by(UserListening.listened_at.desc()).limit(50).all()
        
        items = []
        for listening in listenings:
            track = Track.query.get(listening.track_id)
            user = User.query.get(listening.user_id)
            if track and user and not user.is_deleted:
                items.append({
                    'uid': f'listen_{listening.id}',
                    'title': track.trackname,
                    'subtitle': f'listened by {user.username}',
                    'description': f'Listening interaction on {track.trackname}',
                    'source': 'stream',
                    'kind': 'listening',
                    'route': f'/track/{track.id}',
                    'timestamp': int(listening.listened_at.timestamp()) if listening.listened_at else None,
                    'meta': {
                        'track_id': track.id,
                        'user_id': user.id,
                        'listener': user.username,
                        'artist': track.artistname,
                        'playtime': listening.playtime
                    }
                })
        
        return jsonify({'items': items, 'cursor': len(items), 'deleted': []})
    except Exception as e:
        app.logger.error(f"Error in ki_index_stream: {str(e)}")
        return jsonify({'items': [], 'cursor': 0, 'deleted': []})


@app.route("/api/ki-index/live", methods=['GET'])
def ki_index_live():
    """KI-IX live sessions index endpoint"""
    try:
        sessions = LiveSession.query.filter(
            LiveSession.is_active == True
        ).order_by(LiveSession.start_time.desc()).limit(50).all()

        items = []
        for session in sessions:
            host = User.query.get(session.host_id)
            if host and not host.is_deleted:
                items.append({
                    'uid': f'live_{session.id}',
                    'title': session.title or f'Live Session by {host.username}',
                    'subtitle': f'hosted by {host.username}',
                    'description': session.description or f'Join {host.username} live!',
                    'source': 'live',
                    'kind': 'live_session',
                    'route': f'/live_session/{session.id}/view',
                    'timestamp': int(session.start_time.timestamp()) if session.start_time else None,
                    'meta': {
                        'host_id': session.host_id,
                        'viewers_count': session.viewers_count,
                        'is_active': session.is_active,
                        'host_username': host.username
                    }
                })

        return jsonify({'items': items, 'cursor': len(items), 'deleted': []})
    except Exception as e:
        app.logger.error(f"Error in ki_index_live: {str(e)}")
        import traceback
        app.logger.error(traceback.format_exc())
        return jsonify({'items': [], 'cursor': 0, 'deleted': []})


@app.route("/api/ki-index/feed", methods=['GET'])
def ki_index_feed():
    """KI-IX general feed endpoint"""
    try:
        # Combine recent activity from multiple sources
        items = []
        
        # Get recent tracks
        tracks = Track.query.filter(Track.is_deleted == False).order_by(Track.uploaded_at.desc()).limit(10).all()
        for track in tracks:
            items.append({
                'id': f'track_{track.id}',
                'title': track.trackname,
                'subtitle': f'New upload by {track.artistname}',
                'type': 'library',
                'route': f'/track/{track.id}',
                'timestamp': track.uploaded_at.isoformat() if track.uploaded_at else None
            })
        
        # Get recent interactions
        interactions = TInteraction.query.order_by(TInteraction.timestamp.desc()).limit(10).all()
        for interaction in interactions:
            track = Track.query.get(interaction.track_id)
            user = User.query.get(interaction.user_id)
            if track and user and not user.is_deleted:
                items.append({
                    'id': f'interaction_{interaction.id}',
                    'title': f'{user.username} {interaction.interaction_type}d {track.trackname}',
                    'subtitle': f'{interaction.interaction_type} interaction',
                    'type': 'interaction',
                    'route': f'/track/{track.id}',
                    'timestamp': interaction.timestamp.isoformat() if interaction.timestamp else None
                })
        
        # Sort by timestamp and limit
        items.sort(key=lambda x: x['timestamp'] or '', reverse=True)
        items = items[:50]
        
        return jsonify({'items': items, 'cursor': len(items), 'deleted': []})
    except Exception as e:
        app.logger.error(f"Error in ki_index_feed: {str(e)}")
        return jsonify({'items': [], 'cursor': 0, 'deleted': []})