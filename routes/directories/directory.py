@app.route('/static/js/<path:filename>')
def static_files(filename):
    return send_from_directory('static/js', filename)

@app.route('/list_audio_files')
def list_audio_files():
    files = os.listdir(app.config['UPLOAD_FOLDER'])
    return jsonify(files)

@app.route('/list_video_files')
def list_video_files():
    files = os.listdir(app.config['UPLOAD_FOLDER'])
    return jsonify(files)

# Ensure the upload folder exists
if not os.path.exists(app.config['UPLOAD_FOLDER']):
    os.makedirs(app.config['UPLOAD_FOLDER'])
