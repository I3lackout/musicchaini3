#!/usr/bin/env python3
"""
Fix download route issues
1. Create missing _handle_download_logic function
2. Fix file path issues
"""
import sys
import os

# Add to musicchaini3 path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

def create_download_helper_function():
    """Create the missing _handle_download_logic function"""
    
    print("🔧 Creating missing _handle_download_logic function...")
    
    app_file = 'app.py'
    
    with open(app_file, 'r') as f:
        content = f.read()
    
    # Check if function already exists
    if 'def _handle_download_logic(' in content:
        print("✅ _handle_download_logic function already exists")
        return True
    
    # Create the helper function
    helper_function = '''

def _handle_download_logic(track, user):
    """Handle download logic for both filename and ID-based routes"""
    try:
        one_week_ago = datetime.utcnow() - timedelta(days=7)
        recent_download = db.session.query(Downloadings).filter(
            Downloadings.track_id == track.id,
            Downloadings.user_id == user.id,
            Downloadings.timestamp >= one_week_ago
        ).first()

        if recent_download:
            return {
                'success': False,
                'error': 'You can only download this track once per week.',
                'message': 'You can only download once per week.'
            }

        # Check user resources
        if user.tinteraction_balance <= 0:
            return {'success': False, 'error': 'Not enough Tias available to perform this interaction.'}
        if user.fuel_balance <= 0.001:
            return {'success': False, 'error': 'Not enough FUEL available to perform this interaction.'}
        if user.gas_balance <= 0.013:
            return {'success': False, 'error': 'Not enough GAS available to perform this interaction.'}
        if track.user.gas_balance <= 0.0030:
            return {'success': False, 'error': 'Creator has not enough GAS available to perform this interaction.'}

        with db.session.no_autoflush:
            downloading = db.session.query(Downloadings).filter_by(
                user_id=user.id,
                track_id=track.id
            ).first()

        if downloading:
            downloading.download_count = (downloading.download_count or 0) + 1
            downloading.last_downloaded = datetime.utcnow()
            downloading.timestamp = datetime.utcnow()
            downloading.action = 'download'
        else:
            downloading = Downloadings(
                user_id=user.id,
                track_id=track.id,
                download_count=1,
                last_downloaded=datetime.utcnow(),
                timestamp=datetime.utcnow(),
                action='download'
            )
            db.session.add(downloading)

        track.downloads_count = (track.downloads_count or 0) + 1
        user.tinteraction_balance = (user.tinteraction_balance or 0) - 1

        creator = track.user

        musicchain = db.session.query(MusicChain).first()
        if not musicchain:
            musicchain = MusicChain(
                musicchain_balance_mccc=0.0,
                musicchain_balance_fuel=0.0,
                musicchain_balance_gas=0.0,
                musicchain_interaction=0.0
            )
            db.session.add(musicchain)
            db.session.flush()

        download_rewards = calculate_resource_gain(
            action_type="Download",
            play_seconds=1,
            listener=user,
            creator=creator
        )
        apply_rewards(download_rewards, user, creator, musicchain)

        listener_rewards = {k: float(v) for k, v in download_rewards["listener"].items()}
        creator_rewards = {k: float(v) for k, v in download_rewards["creator"].items()}
        chain_rewards = {k: float(v) for k, v in download_rewards["chain"].items()}

        listener_mccc_total = listener_rewards["mccc"]
        listener_fuel_total = listener_rewards["fuel"]
        listener_gas_total = listener_rewards["gas"]

        creator_mccc_total = creator_rewards["mccc"]
        creator_fuel_total = creator_rewards["fuel"]
        creator_gas_total = creator_rewards["gas"]

        chain_mccc_total = chain_rewards["mccc"]
        chain_fuel_total = chain_rewards["fuel"]
        chain_gas_total = chain_rewards["gas"]

        reward_totals = {
            "mccc": listener_mccc_total + creator_mccc_total,
            "fuel": listener_fuel_total + creator_fuel_total,
            "gas": listener_gas_total + creator_gas_total
        }

        musicchain_log = MusicChainLog(
            user_id=user.id,
            track_id=track.id,
            fuel_delta=chain_fuel_total,
            gas_delta=chain_gas_total,
            mccc_delta=chain_mccc_total,
            itc_delta=0.0,
            reason='burned_TInteraction_passive_resource',
            timestamp=datetime.now(timezone.utc)
        )
        db.session.add(musicchain_log)
        safe_commit(db.session)

        return {
            'success': True,
            'track': track,
            'rewards': reward_totals
        }
        
    except Exception as e:
        app.logger.error(f"Error in download logic: {e}")
        db.session.rollback()
        return {
            'success': False,
            'error': 'An error occurred while downloading track'
        }
'''
    
    # Insert the function before the first @app.route
    first_route = content.find('@app.route')
    if first_route != -1:
        content = content[:first_route] + helper_function + content[first_route:]
        print("✅ Helper function added to app.py")
    else:
        print("❌ Could not find insertion point for helper function")
        return False
    
    # Write back to file
    with open(app_file, 'w') as f:
        f.write(content)
    
    return True

def fix_download_route():
    """Fix the download route to use the helper function"""
    
    print("🔧 Fixing download route to use helper function...")
    
    app_file = 'app.py'
    
    with open(app_file, 'r') as f:
        content = f.read()
    
    # Find the new download route and replace its body
    download_route_start = content.find('def download_track_by_id(track_id):')
    if download_route_start == -1:
        print("❌ New download route not found")
        return False
    
    # Find end of this function
    next_route = content.find('\n@app.route', download_route_start + 5000)
    if next_route == -1:
        next_route = len(content)
    
    # Replace function body with call to helper
    new_function_body = '''def download_track_by_id(track_id):
    """Download track by ID (alternative to filename-based)"""
    try:
        track = Track.query.get(track_id)
        if not track:
            return jsonify({'error': 'Track not found'}), 404
        
        log_track_event("download.request", track_id=track_id, user_id=current_user.id, filename=track.audio_filename or track.video_filename)
        
        # Use helper function for download logic
        result = _handle_download_logic(track, current_user)
        
        if not result['success']:
            return jsonify({'error': result['error']}), 400
        
        # Handle file download
        filename = track.audio_filename or track.video_filename
        if not filename:
            return jsonify({'error': 'No file available for download'}), 404
            
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        if not os.path.exists(file_path):
            return jsonify({'error': 'File not found on server'}), 404
        
        return send_file(file_path, as_attachment=True, download_name=filename)
        
    except Exception as e:
        app.logger.error(f"Error in download by ID: {e}")
        return jsonify({'error': 'An error occurred while downloading track'}), 500'''
    
    # Replace the function
    content = content[:download_route_start] + new_function_body + content[next_route:]
    
    # Write back to file
    with open(app_file, 'w') as f:
        f.write(content)
    
    print("✅ Download route fixed to use helper function")
    return True

def main():
    """Main fix function"""
    
    print("🚀 Fixing download route issues...")
    
    success = True
    
    if not create_download_helper_function():
        success = False
    
    if not fix_download_route():
        success = False
    
    if success:
        print("\n🎯 Download route fixes applied!")
        print("  ✅ Created _handle_download_logic helper function")
        print("  ✅ Fixed download route to use helper")
        print("  ✅ Added proper error handling")
        print("\n🔄 Restart server to apply fixes")
    else:
        print("\n❌ Some fixes failed")

if __name__ == "__main__":
    main()
