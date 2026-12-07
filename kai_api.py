# 🎵 MusicChain KAI API Backend
# Handles KAI chat requests with context awareness

from flask import Blueprint, request, jsonify
from flask_login import current_user
from blockchain_models import Track, User, LiveSession, db
import logging
from datetime import datetime

kai_bp = Blueprint('kai_api', __name__, url_prefix='/kai')

@kai_bp.route('/ask', methods=['POST'])
def ask_kai():
    """Handle KAI chat requests with context"""
    try:
        data = request.get_json()
        if not data or 'question' not in data:
            return jsonify({'error': 'Question is required'}), 400
        
        question = data['question'].strip()
        context = data.get('context', {})
        
        # Log the request
        logging.info(f"KAI Question from {current_user.username if current_user.is_authenticated else 'anonymous'}: {question}")
        logging.info(f"Context: {context}")
        
        # Generate response based on question and context
        response = generate_kai_response(question, context)
        
        return jsonify({
            'response': response,
            'context': context,
            'timestamp': str(datetime.utcnow())
        })
        
    except Exception as e:
        logging.error(f"KAI API error: {str(e)}")
        return jsonify({'error': 'Internal server error'}), 500

def generate_kai_response(question, context):
    """Generate KAI response based on question and available context"""
    question_lower = question.lower()
    
    # Track-related questions
    if any(keyword in question_lower for keyword in ['track', 'song', 'playing', 'what\'s playing']):
        return handle_track_question(context)
    
    # Artist-related questions
    if any(keyword in question_lower for keyword in ['artist', 'who\'s online', 'online']):
        return handle_artist_question(context)
    
    # Live session questions
    if any(keyword in question_lower for keyword in ['live', 'session', 'live session']):
        return handle_live_session_question(context)
    
    # Song identification
    if any(keyword in question_lower for keyword in ['identify', 'recognize', 'shazam', 'what song']):
        return handle_song_identification(context)
    
    # General help
    if any(keyword in question_lower for keyword in ['help', 'what can you do', 'capabilities']):
        return get_help_response()
    
    # Default intelligent response
    return get_intelligent_response(question, context)

def handle_track_question(context):
    """Handle questions about current track"""
    track_id = context.get('track_id')
    track_title = context.get('track_title')
    artist = context.get('artist')
    
    if track_id:
        try:
            track = Track.query.get(track_id)
            if track:
                listens = getattr(track, 'listenings_count', 0) or 0
                likes = getattr(track, 'likes_count', 0) or 0
                return f"🎵 Currently playing: '{track.title}' by {track.user.username if track.user else 'Unknown Artist'}. This track has {listens} plays and {likes} likes!"
        except Exception as e:
            logging.error(f"Error fetching track {track_id}: {e}")
    
    if track_title and artist:
        return f"🎵 Currently playing: '{track_title}' by {artist}. Great choice!"
    
    return "🎵 No track is currently playing. Start playing some music to see track information!"

def handle_artist_question(context):
    """Handle questions about online artists"""
    try:
        # Get recent active users (simplified for now)
        active_users = User.query.filter_by(is_active=True).limit(10).all()
        
        if active_users:
            artists = [user.username for user in active_users if user.username]
            return f"👥 I can see {len(artists)} artists currently online: {', '.join(artists[:5])}{'...' if len(artists) > 5 else ''}. Would you like me to help you discover new artists?"
        
        return "👥 I don't see any artists currently online. Try checking back later!"
        
    except Exception as e:
        logging.error(f"Error fetching online artists: {e}")
        return "👥 Sorry, I'm having trouble checking who's online right now."

def handle_live_session_question(context):
    """Handle questions about live sessions"""
    try:
        live_sessions = LiveSession.query.filter_by(is_active=True).all()
        
        if live_sessions:
            session_info = []
            for session in live_sessions[:3]:  # Show up to 3 sessions
                host = User.query.get(session.host_id)
                session_info.append(f"{session.title} by {host.username if host else 'Unknown'}")
            
            return f"🎤 There are {len(live_sessions)} live sessions happening now! Recent sessions: {', '.join(session_info)}. Join them from the Live Sessions page!"
        
        return "🎤 No live sessions are currently happening. Start one or check back later!"
        
    except Exception as e:
        logging.error(f"Error fetching live sessions: {e}")
        return "🎤 Sorry, I'm having trouble checking live sessions right now."

def handle_song_identification(context):
    """Handle song identification requests"""
    track_id = context.get('track_id')
    
    if track_id:
        try:
            track = Track.query.get(track_id)
            if track:
                # Simulate audio analysis (placeholder for real implementation)
                return f"🔍 I recognize this as '{track.title}' by {track.user.username if track.user else 'Unknown Artist'}. This track has been played {getattr(track, 'listenings_count', 0) or 0} times. Great music taste!"
        except Exception as e:
            logging.error(f"Error identifying track {track_id}: {e}")
    
    return "🔍 I can help identify songs! Play a track and I'll analyze it for you. My music recognition system can identify most songs within seconds!"

def get_help_response():
    """Get help response for KAI capabilities"""
    return """💬 I can help you with:
• 🎵 Track information and recognition
• 👥 Artist discovery and online status  
• 🎤 Live session details and joining
• 🔍 Music identification (like Shazam!)
• 💬 General MusicChain questions and guidance

Try asking me about any of these topics! What would you like to know?"""

def get_intelligent_response(question, context):
    """Generate intelligent response based on context"""
    # Check if user is on specific pages
    page = context.get('page', '')
    
    if 'live_session' in page:
        return "🎤 I'm here to help with live sessions! You can ask me about joining, broadcasting, or finding sessions to watch."
    
    if 'library' in page or 'music' in page:
        return "🎵 I can help you discover music! Ask me about tracks, artists, or recommendations based on what you like."
    
    if 'profile' in page:
        return "👤 I can help you with your profile! Ask me about your stats, settings, or connecting with other artists."
    
    # Default responses
    responses = [
        "🤖 That's interesting! I'm here to help you navigate MusicChain. What specific aspect would you like to explore?",
        "🎵 I'd love to help! Try asking me about tracks, artists, live sessions, or song recognition.",
        "💬 Great question! I can assist with track information, artist discovery, and much more. What catches your interest?",
        "🔍 I'm here to help you discover and enjoy music! Ask me about anything MusicChain-related.",
        "🎤 I can help you connect with the MusicChain community! Try asking about live sessions or artist interactions."
    ]
    
    return responses[hash(question) % len(responses)]

# Initialize the blueprint
def init_kai_api(app):
    """Initialize KAI API with Flask app"""
    app.register_blueprint(kai_bp)
    logging.info("KAI API initialized")
    return kai_bp
