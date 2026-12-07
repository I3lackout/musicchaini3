@app.route('/scp/streaming/platforms', methods=['GET'])
@login_required
def scp_streaming_platforms():
    """Get list of supported streaming platforms"""
    return jsonify({
        'platforms': STREAMING_PLATFORMS,
        'config': {
            'max_file_size': SCP_STREAMING_CONFIG["max_file_size"],
            'allowed_extensions': list(SCP_STREAMING_CONFIG["allowed_extensions"]),
            'user_limit': get_scp_download_limit(current_user)
        }
    })


@app.route('/scp/file/<filename>', methods=['GET'])
@login_required
def serve_scp_file(filename):
    """Serve downloaded SCP files with authentication"""
    try:
        file_path = os.path.join(SCP_STREAMING_CONFIG["temp_directory"], filename)
        
        if not os.path.exists(file_path):
            return jsonify({'error': 'File not found'}), 404
        
        # Check file extension
        file_ext = os.path.splitext(filename)[1].lower()
        if file_ext not in SCP_STREAMING_CONFIG["allowed_extensions"]:
            return jsonify({'error': 'File type not allowed'}), 403
        
        # Determine MIME type
        mime_types = {
            '.mp4': 'video/mp4',
            '.webm': 'video/webm',
            '.mp3': 'audio/mpeg',
            '.wav': 'audio/wav',
            '.ogg': 'audio/ogg',
            '.m4a': 'audio/mp4',
            '.aac': 'audio/aac',
            '.flac': 'audio/flac'
        }
        mimetype = mime_types.get(file_ext, 'application/octet-stream')
        
        return send_file(file_path, mimetype=mimetype, as_attachment=True)
        
    except Exception as e:
        app.logger.error(f"Error serving SCP file {filename}: {str(e)}")
        return jsonify({'error': 'Failed to serve file'}), 500


@app.route('/scp/streaming/validate', methods=['POST'])
@login_required
def validate_scp_streaming_url():
    """Validate a streaming URL without downloading"""
    try:
        data = request.get_json()
        if not data or not data.get('url'):
            return jsonify({'error': 'URL is required'}), 400
        
        streaming_url = data['url'].strip()
        is_valid, platform_name, platform_config = validate_streaming_url(streaming_url)
        
        if not is_valid:
            return jsonify({
                'valid': False,
                'error': 'Invalid or unsupported streaming URL'
            })
        
        return jsonify({
            'valid': True,
            'platform': platform_name,
            'platform_info': platform_config,
            'supported_formats': platform_config['supported_formats'],
            'requires_auth': platform_config['requires_auth']
        })
        
    except Exception as e:
        app.logger.error(f"URL validation error: {str(e)}")
        return jsonify({'error': 'Failed to validate URL'}), 500
