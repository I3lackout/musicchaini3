#!/usr/bin/env python3
"""
Standalone MusicChain upload server - completely independent
"""

from flask import Flask, request, jsonify, send_from_directory
import os
import sqlite3
from werkzeug.utils import secure_filename
import uuid
from datetime import datetime

app = Flask(__name__)
app.config['SECRET_KEY'] = 'test-secret-key'
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['MAX_CONTENT_LENGTH'] = 331 * 1024 * 1024  # 331MB max file size

# Ensure upload directory exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs('static/uploads/tracks', exist_ok=True)
os.makedirs('static/uploads/images', exist_ok=True)

def init_database():
    """Initialize database with correct track table schema"""
    conn = sqlite3.connect('musicchain.db')
    cursor = conn.cursor()
    
    # Drop and recreate track table with proper autoincrement
    cursor.execute("DROP TABLE IF EXISTS track")
    
    cursor.execute("""
    CREATE TABLE track (
        id INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
        user_id INTEGER NOT NULL DEFAULT 1,
        artistname VARCHAR(100) NOT NULL,
        trackname VARCHAR(100) NOT NULL,
        title VARCHAR(100) NOT NULL,
        audio_filename VARCHAR(255) NOT NULL,
        genre VARCHAR(100) DEFAULT 'Electronic',
        description TEXT,
        uploaded_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    """)
    
    conn.commit()
    conn.close()
    print("✅ Database initialized with correct track table schema")

def get_db():
    conn = sqlite3.connect('musicchain.db')
    conn.row_factory = sqlite3.Row
    return conn

@app.route('/')
def index():
    return '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>MusicChain Upload Server</title>
        <style>
            body { font-family: Arial, sans-serif; margin: 40px; text-align: center; }
            .container { max-width: 800px; margin: 0 auto; }
            .status { background: #d4edda; padding: 20px; border-radius: 8px; margin: 20px 0; }
            .upload-link { 
                background-color: #007bff; color: white; padding: 15px 30px; 
                text-decoration: none; border-radius: 5px; display: inline-block;
            }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>🎵 MusicChain Upload Server</h1>
            <div class="status">
                ✅ Server is running<br>
                ✅ Database is ready<br>
                ✅ Track autoincrement is fixed
            </div>
            <a href="/upload" class="upload-link">🚀 Upload a Track</a>
        </div>
    </body>
    </html>
    '''

@app.route('/upload', methods=['GET', 'POST'])
def upload_track():
    if request.method == 'POST':
        try:
            # Get form data
            artistname = request.form.get('artistname', 'Unknown Artist')
            trackname = request.form.get('trackname', 'Unknown Track')
            title = request.form.get('title', f"{artistname} - {trackname}")
            genre = request.form.get('genre', 'Electronic')
            description = request.form.get('description', 'Uploaded via MusicChain')
            
            # Handle file upload
            if 'audio_file' not in request.files:
                return jsonify({'success': False, 'error': 'No audio file provided'}), 400
            
            audio_file = request.files['audio_file']
            if audio_file.filename == '':
                return jsonify({'success': False, 'error': 'No file selected'}), 400
            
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
                1, artistname, trackname, title,
                unique_filename, genre, description,
                datetime.now(), datetime.now()
            ))
            
            track_id = cursor.lastrowid
            conn.commit()
            conn.close()
            
            return jsonify({
                'success': True,
                'track_id': track_id,
                'message': 'Track uploaded successfully!',
                'filename': unique_filename
            })
            
        except Exception as e:
            print(f"Upload error: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500
    
    # Return upload form
    return '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Upload Track - MusicChain</title>
        <style>
            body { font-family: Arial, sans-serif; margin: 40px; background: #f8f9fa; }
            .upload-container { 
                max-width: 600px; margin: 0 auto; 
                background: white; padding: 30px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1);
            }
            h1 { color: #007bff; text-align: center; margin-bottom: 30px; }
            .form-group { margin-bottom: 20px; }
            label { display: block; margin-bottom: 8px; font-weight: bold; color: #333; }
            input[type="text"], input[type="file"], textarea, select { 
                width: 100%; padding: 12px; border: 2px solid #ddd; border-radius: 6px; 
                font-size: 14px; box-sizing: border-box;
            }
            input[type="text"]:focus, textarea:focus, select:focus {
                border-color: #007bff; outline: none;
            }
            button { 
                background-color: #007bff; color: white; padding: 12px 30px; 
                border: none; border-radius: 6px; cursor: pointer; font-size: 16px;
                width: 100%; font-weight: bold;
            }
            button:hover { background-color: #0056b3; }
            button:disabled { background-color: #6c757d; cursor: not-allowed; }
            .result { margin-top: 20px; padding: 15px; border-radius: 6px; }
            .success { background-color: #d4edda; color: #155724; border: 1px solid #c3e6cb; }
            .error { background-color: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; }
            .uploading { background-color: #d1ecf1; color: #0c5460; border: 1px solid #bee5eb; }
            .back-link { text-align: center; margin-top: 20px; }
            .back-link a { color: #007bff; text-decoration: none; }
            .file-info { font-size: 12px; color: #6c757d; margin-top: 5px; }
        </style>
    </head>
    <body>
        <div class="upload-container">
            <h1>🎵 Upload Track to MusicChain</h1>
            <form method="POST" enctype="multipart/form-data" id="uploadForm">
                <div class="form-group">
                    <label for="artistname">Artist Name *</label>
                    <input type="text" id="artistname" name="artistname" required placeholder="Enter artist name">
                </div>
                <div class="form-group">
                    <label for="trackname">Track Name *</label>
                    <input type="text" id="trackname" name="trackname" required placeholder="Enter track name">
                </div>
                <div class="form-group">
                    <label for="title">Title *</label>
                    <input type="text" id="title" name="title" required placeholder="Full title (e.g., Artist - Track)">
                </div>
                <div class="form-group">
                    <label for="genre">Genre</label>
                    <select id="genre" name="genre">
                        <option value="Electronic">Electronic</option>
                        <option value="House">House</option>
                        <option value="Techno">Techno</option>
                        <option value="Trance">Trance</option>
                        <option value="Drum & Bass">Drum & Bass</option>
                        <option value="Dubstep">Dubstep</option>
                        <option value="Hip Hop">Hip Hop</option>
                        <option value="Rock">Rock</option>
                        <option value="Pop">Pop</option>
                        <option value="Jazz">Jazz</option>
                        <option value="Classical">Classical</option>
                        <option value="Other">Other</option>
                    </select>
                </div>
                <div class="form-group">
                    <label for="description">Description</label>
                    <textarea id="description" name="description" rows="3" placeholder="Describe your track..."></textarea>
                </div>
                <div class="form-group">
                    <label for="audio_file">Audio File *</label>
                    <input type="file" id="audio_file" name="audio_file" accept="audio/*" required>
                    <div class="file-info">Supported formats: MP3, WAV, FLAC, OGG (Max 100MB)</div>
                </div>
                <button type="submit" id="submitBtn">🚀 Upload Track</button>
            </form>
            <div id="result"></div>
            <div class="back-link">
                <a href="/">← Back to Home</a>
            </div>
        </div>
        
        <script>
            document.getElementById('uploadForm').addEventListener('submit', async function(e) {
                e.preventDefault();
                const formData = new FormData(this);
                const resultDiv = document.getElementById('result');
                const submitBtn = document.getElementById('submitBtn');
                
                // Show uploading state
                submitBtn.disabled = true;
                submitBtn.textContent = '⏳ Uploading...';
                resultDiv.innerHTML = '<div class="result uploading">📤 Uploading your track, please wait...</div>';
                
                try {
                    const response = await fetch('/upload', {
                        method: 'POST',
                        body: formData
                    });
                    const data = await response.json();
                    
                    if (data.success) {
                        resultDiv.innerHTML = `
                            <div class="result success">
                                ✅ ${data.message}<br>
                                🎵 Track ID: ${data.track_id}<br>
                                📁 Filename: ${data.filename}
                            </div>
                        `;
                        document.getElementById('uploadForm').reset();
                    } else {
                        resultDiv.innerHTML = `<div class="result error">❌ ${data.error}</div>`;
                    }
                } catch (error) {
                    resultDiv.innerHTML = `<div class="result error">❌ Upload failed: ${error.message}</div>`;
                } finally {
                    submitBtn.disabled = false;
                    submitBtn.textContent = '🚀 Upload Track';
                }
            });
            
            // Auto-generate title from artist and track name
            function updateTitle() {
                const artist = document.getElementById('artistname').value;
                const track = document.getElementById('trackname').value;
                const title = document.getElementById('title');
                if (artist && track && !title.value) {
                    title.value = `${artist} - ${track}`;
                }
            }
            document.getElementById('artistname').addEventListener('input', updateTitle);
            document.getElementById('trackname').addEventListener('input', updateTitle);
        </script>
    </body>
    </html>
    '''

@app.route('/static/uploads/<path:filename>')
def serve_upload(filename):
    return send_from_directory('static/uploads', filename)

if __name__ == '__main__':
    print("🚀 Starting Standalone MusicChain Upload Server...")
    init_database()
    print("📁 Upload interface: http://0.0.0.0:5000/upload")
    print("🏠 Home page: http://0.0.0.0:5000")
    print("✅ Track database table with autoincrement is ready")
    app.run(host='0.0.0.0', port=5000, debug=False)
