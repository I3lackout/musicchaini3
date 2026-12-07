def handle_boosts(track_id, user_id):
    try:
        track = db.session.get(Track, track_id)
        if not track:
            return {'status': 'error', 'message': 'Track not found'}

        existing_boost = db.session.query(UserBoost).filter_by(user_id=user_id, track_id=track_id).first()

        if existing_boost:
            # Check if the boost was made within the last 7 days
            if datetime.utcnow() - existing_boost.timestamp < timedelta(days=7):
                return {'status': 'error', 'message': 'You can only boost this track once every 7 days.'}

            # Update the boost timestamp if it has been more than 7 days
            existing_boost.timestamp = datetime.utcnow()
        else:
            # Create a new UserBoost record
            new_boost = UserBoost(user_id=user_id, track_id=track_id, timestamp=datetime.utcnow())
            db.session.add(new_boost)

        # Increment boost count
        track.boost_count = (track.boost_count or 0) + 1
        safe_commit(db.session)

        # Return updated boost count in the response
        return {'status': 'success', 'boost_count': track.boost_count}

    except Exception as e:
        db.session.rollback()
        logger.error(f'Error handling boost: {str(e)}')  # Log the error
        return {'status': 'error', 'message': f'An error occurred while boosting the track: {str(e)}'}

@app.route('/scp/streaming/download', methods=['POST'])
@login_required
@requires_min_resources(min_fuel=-0.05, min_gas=-0.05, min_mccc=-0.05)
def scp_streaming_download():
    """
    SCP (Secure Copy Protocol) endpoint for downloading content from streaming websites
    Supports YouTube, Twitch, SoundCloud, Spotify, Apple Music, Bandcamp, Vimeo, Mixcloud
    """
    try:
        data = request.get_json()
        if not data or not data.get('url'):
            return jsonify({'error': 'Streaming URL is required'}), 400
        
        streaming_url = data['url'].strip()
        format_preference = data.get('format', 'auto')  # auto, video, audio
        
        # Validate streaming URL
        is_valid, platform_name, platform_config = validate_streaming_url(streaming_url)
        if not is_valid:
            return jsonify({'error': 'Invalid or unsupported streaming URL'}), 400
        
        # Check user download limits
        today = datetime.utcnow().date()
        today_start = datetime.combine(today, datetime.min.time())
        
        # Check if user has exceeded download limit
        user_limit = get_scp_download_limit(current_user)
        today_downloads = 0  # TODO: Implement download tracking in database
        
        if today_downloads >= user_limit:
            return jsonify({
                'error': f'Daily download limit exceeded ({user_limit} downloads per day)',
                'limit': user_limit,
                'resets_at': (today_start + timedelta(days=1)).isoformat()
            }), 429
        
        # Check file size limits
        max_size = SCP_STREAMING_CONFIG["max_file_size"]
        
        # Create temp directory if it doesn't exist
        temp_dir = SCP_STREAMING_CONFIG["temp_directory"]
        os.makedirs(temp_dir, exist_ok=True)
        
        # Generate unique filename
        import uuid
        download_id = str(uuid.uuid4())
        temp_filename = f"{platform_name}_{download_id}.%(ext)s"
        temp_filepath = os.path.join(temp_dir, temp_filename)
        
        # Configure yt-dlp options based on platform and format preference
        ydl_opts = {
            'format': 'best[height<=720]' if format_preference == 'video' else 'bestaudio',
            'outtmpl': temp_filepath,
            'noplaylist': True,
            'quiet': False,
            'no_warnings': True,
            'max_filesize': max_size,
            'extract_flat': False,
            'postprocessors': [
                {
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': '192',
                }
            ] if format_preference == 'audio' else []
        }
        
        # Platform-specific options
        if platform_name == 'youtube':
            ydl_opts.update({
                'cookiefile': "/root/.config/yt-dlp/youtube-cookies.txt",
                'geo_bypass': True,
            })
        elif platform_name == 'twitch':
            ydl_opts.update({
                'extractor_args': {'twitch': {'skip_drm': True}},
            })
        
        # Download the content
        import yt_dlp
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(streaming_url, download=True)
                downloaded_file = ydl.prepare_filename(info)
        except Exception as e:
            if "Sign in to confirm" in str(e):
                return jsonify({'error': f'{platform_config["name"]} download requires authentication. Please check your account settings.'}), 403
            else:
                app.logger.error(f"SCP download error for {platform_name}: {str(e)}")
                return jsonify({'error': f'Failed to download from {platform_config["name"]}: {str(e)}'}), 500
        
        # Verify file exists and get file info
        if not os.path.exists(downloaded_file):
            return jsonify({'error': 'Download failed - file not found'}), 500
        
        file_size = os.path.getsize(downloaded_file)
        if file_size > max_size:
            os.remove(downloaded_file)
            return jsonify({'error': f'File too large ({file_size} bytes > {max_size} bytes limit)'}), 413
        
        # Create database record for download tracking
        # TODO: Implement StreamingDownload model if needed
        
        # Return file info and download URL
        download_url = url_for('serve_scp_file', filename=os.path.basename(downloaded_file), _external=True)
        
        return jsonify({
            'success': True,
            'platform': platform_name,
            'platform_info': {
                'name': platform_config['name'],
                'icon': platform_config['icon'],
                'color': platform_config['color']
            },
            'file_info': {
                'filename': os.path.basename(downloaded_file),
                'size': file_size,
                'format': format_preference,
                'download_url': download_url
            },
            'remaining_downloads': user_limit - today_downloads - 1
        })
        
    except Exception as e:
        app.logger.error(f"SCP streaming download error: {str(e)}")
        return jsonify({'error': 'An unexpected error occurred during download'}), 500
