#!/usr/bin/env python3

import os
import sys
sys.path.append('/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3')

# Test the UPLOAD_FOLDER configuration
from app import app

with app.app_context():
    upload_folder = app.config['UPLOAD_FOLDER']
    print(f"UPLOAD_FOLDER: {upload_folder}")
    print(f"Directory exists: {os.path.exists(upload_folder)}")
    
    if os.path.exists(upload_folder):
        files = os.listdir(upload_folder)
        print(f"Files in directory: {files}")
        
        # Test if we can access a specific file
        test_file = "1593907944.opus"
        if test_file in files:
            file_path = os.path.join(upload_folder, test_file)
            print(f"Test file exists: {os.path.exists(file_path)}")
            print(f"Test file path: {file_path}")
            print(f"Test file size: {os.path.getsize(file_path)} bytes")
        else:
            print(f"Test file {test_file} not found")
    else:
        print("Upload directory does not exist")
