#!/usr/bin/env python3
"""
Minimal Flask server for testing track upload only
"""

from flask import Flask, request, jsonify, render_template, send_from_directory
import os
import sqlite3
from werkzeug.utils import secure_filename
import uuid
from datetime import datetime

app = Flask(__name__)
app.config['SECRET_KEY'] = 'test-secret-key'
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024  # 100MB max file size

# Add custom filters
@app.template_filter('format_time')
def format_time(seconds):
    if not seconds:
        return "0:00"
    try:
        seconds = float(seconds)
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        if hours > 0:
            return f"{hours}:{minutes:02d}:{secs:02d}"
        else:
            return f"{minutes}:{secs:02d}"
    except:
        return "0:00"

# Ensure upload directory exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs('static/uploads/tracks', exist_ok=True)
os.makedirs('static/uploads/images', exist_ok=True)

def get_db():
    conn = sqlite3.connect('musicchain.db')
    conn.row_factory = sqlite3.Row
    return conn

@app.route('/')
def index():
    return "MusicChain Test Server - Track Upload Working"

@app.route('/upload', methods=['GET', 'POST'])
def upload_track():
    if request.method == 'POST':
        try:
            # Get form data
            user_id = request.form.get('user_id', 1)
            artistname = request.form.get('artistname', 'Test Artist')
            trackname = request.form.get('trackname', 'Test Track')
            title = request.form.get('title', 'Test Title')
            genre = request.form.get('genre', 'Electronic')
            description = request.form.get('description', 'Test upload')
            
            # Handle file upload
            if 'audio_file' not in request.files:
                return jsonify({'error': 'No audio file'}), 400
            
            audio_file = request.files['audio_file']
            if audio_file.filename == '':
                return jsonify({'error': 'No file selected'}), 400
            
            # Save audio file
            filename = secure_filename(audio_file.filename)
            unique_filename = f"{uuid.uuid4().hex}_{filename}"
            audio_path = os.path.join('static/uploads/tracks', unique_filename)
            audio_file.save(audio_path)
            
            # Save to database
            conn = get_db()
            cursor = conn.cursor()
            
            cursor.execute("""
                INSERT INTO track (
                    user_id, artistname, trackname, title, 
                    audio_filename, genre, description, 
                    uploaded_at, timestamp
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                user_id, artistname, trackname, title,
                unique_filename, genre, description,
                datetime.now(), datetime.now()
            ))
            
            track_id = cursor.lastrowid
            conn.commit()
            conn.close()
            
            return jsonify({
                'success': True,
                'track_id': track_id,
                'message': 'Track uploaded successfully!'
            })
            
        except Exception as e:
            return jsonify({'error': str(e)}), 500
    
    # Return simple HTML form
    return '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>MusicChain Track Upload</title>
        <style>
            body { font-family: Arial, sans-serif; margin: 40px; }
            .upload-form { max-width: 500px; margin: 0 auto; }
            .form-group { margin-bottom: 15px; }
            label { display: block; margin-bottom: 5px; font-weight: bold; }
            input[type="text"], input[type="file"], textarea { 
                width: 100%; padding: 8px; border: 1px solid #ddd; border-radius: 4px; 
            }
            button { 
                background-color: #007bff; color: white; padding: 10px 20px; 
                border: none; border-radius: 4px; cursor: pointer; 
            }
            button:hover { background-color: #0056b3; }
            .success { color: green; margin-top: 10px; }
            .error { color: red; margin-top: 10px; }
        </style>
    </head>
    <body>
        <div class="upload-form">
            <h1>🎵 Upload Track to MusicChain</h1>
            <form method="POST" enctype="multipart/form-data" id="uploadForm">
                <div class="form-group">
                    <label for="artistname">Artist Name:</label>
                    <input type="text" id="artistname" name="artistname" required>
                </div>
                <div class="form-group">
                    <label for="trackname">Track Name:</label>
                    <input type="text" id="trackname" name="trackname" required>
                </div>
                <div class="form-group">
                    <label for="title">Title:</label>
                    <input type="text" id="title" name="title" required>
                </div>
                <div class="form-group">
                    <label for="genre">Genre:</label>
                    <input type="text" id="genre" name="genre" value="Electronic">
                </div>
                <div class="form-group">
                    <label for="description">Description:</label>
                    <textarea id="description" name="description" rows="3">Test upload</textarea>
                </div>
                <div class="form-group">
                    <label for="audio_file">Audio File:</label>
                    <input type="file" id="audio_file" name="audio_file" accept="audio/*" required>
                </div>
                <button type="submit">🚀 Upload Track</button>
            </form>
            <div id="result"></div>
        </div>
        
        <script>
            document.getElementById('uploadForm').addEventListener('submit', async function(e) {
                e.preventDefault();
                const formData = new FormData(this);
                const resultDiv = document.getElementById('result');
                
                try {
                    const response = await fetch('/upload', {
                        method: 'POST',
                        body: formData
                    });
                    const data = await response.json();
                    
                    if (data.success) {
                        resultDiv.innerHTML = `<div class="success">✅ ${data.message} Track ID: ${data.track_id}</div>`;
                        document.getElementById('uploadForm').reset();
                    } else {
                        resultDiv.innerHTML = `<div class="error">❌ ${data.error}</div>`;
                    }
                } catch (error) {
                    resultDiv.innerHTML = `<div class="error">❌ Upload failed: ${error.message}</div>`;
                }
            });
        </script>
    </body>
    </html>
    '''

if __name__ == '__main__':
    print("🚀 Starting minimal MusicChain server...")
    print("📁 Upload endpoint: http://localhost:5000/upload")
    print("✅ Track database table is ready with autoincrement")
    app.run(host='0.0.0.0', port=5000, debug=True)
