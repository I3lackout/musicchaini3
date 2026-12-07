#from flask import Blueprint, render_template, Response, stream_with_context
#from flask_login import current_user
#from datetime import datetime
#import os

#live_performance_bp = Blueprint('live_performance', __name__)

# This route will handle live performance streaming (audio or video)
#@live_performance_bp.route("/live_performance/<int:performance_id>")
#def live_performance(performance_id):
    # Check if the user is logged in or a guest
#    user = current_user if current_user.is_authenticated else None
#    guest = None if user else "Guest User"

    # Fetch the live performance details
#    performance = get_performance_by_id(performance_id)
    
    # Check if the performance exists
#    if not performance:
#        return "Performance not found", 404
    
    # Handle streaming based on performance type (audio or video)
#    if performance.performance_type == 'audio':
#        file_path = performance.audio_file_path
#        content_type = "audio/mpeg"  # For MP3 audio files
#    elif performance.performance_type == 'video':
#        file_path = performance.video_file_path
#        content_type = "video/mp4"  # For MP4 video files
#    else:
#        return "Unsupported performance type", 400

#    if not os.path.exists(file_path):
#        return f"{performance.performance_type.capitalize()} file not found", 404

    # Function to generate audio/video stream
#    def generate_stream(file_path):
#        """ Generates a live stream of the audio/video file """
#        with open(file_path, 'rb') as media_file:
#            while chunk := media_file.read(1024 * 8):  # 8KB chunks for smooth streaming
#                yield chunk
    
    # Return a Response with the live stream of the audio/video
#    return Response(
#        generate_stream(file_path),
#        content_type=content_type,
#        status=200
#    )

#def get_performance_by_id(performance_id):
#    """ 
#    Mock function to fetch performance details. In real use, this would query the database 
#    and return the performance data.
#    """
#    # Fetch live performance data from the database based on the performance_id
#    performance = LivePerformance.query.get(performance_id)
#    return performance
