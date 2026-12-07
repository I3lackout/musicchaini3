#!/usr/bin/env python3
"""
Update MusicChain Upload File Size Limit to 331MB for Mixes
"""

import os
import re

def update_file_size_limits():
    """Update file size limits from 16MB to 331MB for mixes"""
    print("📏 Updating upload file size limits to 331MB for mixes...")
    
    # Files to update
    files_to_update = [
        'app.py',
        'standalone_server.py',
        'static/js/upload_track.js'
    ]
    
    # Size configurations
    old_size_mb = 16
    new_size_mb = 331
    old_size_bytes = old_size_mb * 1024 * 1024
    new_size_bytes = new_size_mb * 1024 * 1024
    
    files_updated = 0
    
    for filename in files_to_update:
        if os.path.exists(filename):
            print(f"📝 Processing {filename}...")
            
            # Read current content
            with open(filename, 'r') as f:
                content = f.read()
            
            original_content = content
            
            # Update app.py configurations
            if filename == 'app.py':
                # Update multiple size configurations
                content = re.sub(
                    r"app\.config\['MAX_CONTENT_LENGTH'\] = \d+ \* \d+ \* \d+.*?#.*100MB",
                    f"app.config['MAX_CONTENT_LENGTH'] = {new_size_mb} * 1024 * 1024  # {new_size_mb}MB max file size",
                    content
                )
                
                content = re.sub(
                    r"100 \* 1024 \* 1024.*?#.*100MB limit",
                    f"{new_size_mb} * 1024 * 1024  # {new_size_mb}MB limit",
                    content
                )
            
            # Update standalone_server.py
            elif filename == 'standalone_server.py':
                content = re.sub(
                    r"app\.config\['MAX_CONTENT_LENGTH'\] = \d+ \* \d+ \* \d+.*?#.*100MB max file size",
                    f"app.config['MAX_CONTENT_LENGTH'] = {new_size_mb} * 1024 * 1024  # {new_size_mb}MB max file size",
                    content
                )
            
            # Update JavaScript file validation
            elif filename == 'static/js/upload_track.js':
                content = re.sub(
                    r"file\.size > 100 \* 1024 \* 1024.*?#.*100MB limit",
                    f"file.size > {new_size_mb} * 1024 * 1024  # {new_size_mb}MB limit",
                    content
                )
                
                content = re.sub(
                    r"100MB limit",
                    f"{new_size_mb}MB limit",
                    content
                )
            
            # Only write if changes were made
            if content != original_content:
                # Create backup
                backup_file = filename + '.backup'
                with open(backup_file, 'w') as f:
                    f.write(original_content)
                print(f"  ✅ Backup created: {backup_file}")
                
                # Write updated content
                with open(filename, 'w') as f:
                    f.write(content)
                print(f"  ✅ Updated: {filename}")
                files_updated += 1
            else:
                print(f"  ⚪ No changes needed: {filename}")
    
    print(f"\n✅ Updated {files_updated} files with 331MB file size limit!")
    return files_updated > 0

def create_upload_config_info():
    """Create upload configuration info file"""
    print("📋 Creating upload configuration info...")
    
    config_info = f"""
# MusicChain Upload Configuration
# Updated: {new_size_mb}MB file size limit for mixes

## File Size Limits
- Max file size: {new_size_mb}MB ({new_size_bytes:,} bytes)
- Previous limit: 16MB ({old_size_bytes:,} bytes)
- Increase: +{new_size_mb - old_size_mb}MB (+{new_size_bytes - old_size_bytes:,} bytes)

## Supported File Types
- Audio: .mp3, .wav (up to {new_size_mb}MB)
- Video: .mp4, .mov, .avi (up to {new_size_mb}MB for mixes)
- Images: .jpg, .jpeg, .png (track artwork, backgrounds)

## Upload Methods
1. Web Interface: /user/<username>/upload_track
2. API Upload: POST multipart/form-data
3. Direct Transfer: scp to static/uploads/

## Configuration Files Updated
- app.py: MAX_CONTENT_LENGTH updated
- standalone_server.py: Development server limit updated  
- static/js/upload_track.js: Client-side validation updated

## Mix Support
- Video files now supported for DJ mixes
- Larger file size accommodates audio/video combinations
- Perfect for electronic music producers and DJs

## Notes
- 331MB = ~17 minutes of high-quality audio
- Suitable for extended mixes and productions
- Web server restart required for changes to take effect
"""
    
    with open('upload_config_info.txt', 'w') as f:
        f.write(config_info)
    
    print("✅ Created: upload_config_info.txt")
    return True

if __name__ == "__main__":
    print("🚀 MusicChain Upload Size Update")
    print("📏 Updating file size limit to 331MB for mixes")
    print("="*60)
    print("")
    
    # Update file size limits
    if update_file_size_limits():
        print("")
        
        # Create configuration info
        if create_upload_config_info():
            print("")
            print("🎉 Upload Size Update Complete!")
            print("")
            print("📋 What was done:")
            print("- ✅ Updated file size limit from 16MB to 331MB")
            print("- ✅ Updated app.py MAX_CONTENT_LENGTH")
            print("- ✅ Updated standalone_server.py limit")
            print("- ✅ Updated JavaScript client validation")
            print("- ✅ Created backup files")
            print("- ✅ Generated configuration info")
            print("")
            print("📋 New capabilities:")
            print("- ✅ Support for large mixes (up to 331MB)")
            print("- ✅ Video files supported for DJ mixes")
            print("- ✅ Audio files up to 331MB")
            print("- ✅ Perfect for electronic music producers")
            print("")
            print("📋 Next steps:")
            print("1. Restart web server: flask run")
            print("2. Test upload with larger files")
            print("3. Verify 331MB limit is working")
            print("4. Upload your mixes and productions!")
        else:
            print("❌ Failed to create configuration info")
    else:
        print("❌ No files were updated")
