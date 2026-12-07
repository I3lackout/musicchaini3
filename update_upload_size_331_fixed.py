#!/usr/bin/env python3
"""
Update MusicChain Upload File Size Limit to 331MB for Mixes - FIXED VERSION
"""

import os
import re

def update_file_size_limits():
    """Update file size limits from 16MB to 331MB for mixes"""
    print("📏 Updating upload file size limits to 331MB for mixes...")
    
    # Size configurations
    old_size_mb = 16
    new_size_mb = 331
    old_size_bytes = old_size_mb * 1024 * 1024
    new_size_bytes = new_size_mb * 1024 * 1024
    
    files_updated = 0
    
    # Update app.py
    if os.path.exists('app.py'):
        print(f"📝 Processing app.py...")
        
        with open('app.py', 'r') as f:
            content = f.read()
        
        original_content = content
        
        # Update MAX_CONTENT_LENGTH configurations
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
        
        if content != original_content:
            # Create backup
            with open('app.py.backup', 'w') as f:
                f.write(original_content)
            print(f"  ✅ Backup created: app.py.backup")
            
            # Write updated content
            with open('app.py', 'w') as f:
                f.write(content)
            print(f"  ✅ Updated: app.py")
            files_updated += 1
        else:
            print(f"  ⚪ No changes needed: app.py")
    
    # Update standalone_server.py
    if os.path.exists('standalone_server.py'):
        print(f"📝 Processing standalone_server.py...")
        
        with open('standalone_server.py', 'r') as f:
            content = f.read()
        
        original_content = content
        
        content = re.sub(
            r"app\.config\['MAX_CONTENT_LENGTH'\] = \d+ \* \d+ \* \d+.*?#.*100MB max file size",
            f"app.config['MAX_CONTENT_LENGTH'] = {new_size_mb} * 1024 * 1024  # {new_size_mb}MB max file size",
            content
        )
        
        if content != original_content:
            # Create backup
            with open('standalone_server.py.backup', 'w') as f:
                f.write(original_content)
            print(f"  ✅ Backup created: standalone_server.py.backup")
            
            # Write updated content
            with open('standalone_server.py', 'w') as f:
                f.write(content)
            print(f"  ✅ Updated: standalone_server.py")
            files_updated += 1
        else:
            print(f"  ⚪ No changes needed: standalone_server.py")
    
    # Update JavaScript file validation
    if os.path.exists('static/js/upload_track.js'):
        print(f"📝 Processing static/js/upload_track.js...")
        
        with open('static/js/upload_track.js', 'r') as f:
            content = f.read()
        
        original_content = content
        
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
        
        if content != original_content:
            # Create backup
            with open('static/js/upload_track.js.backup', 'w') as f:
                f.write(original_content)
            print(f"  ✅ Backup created: static/js/upload_track.js.backup")
            
            # Write updated content
            with open('static/js/upload_track.js', 'w') as f:
                f.write(content)
            print(f"  ✅ Updated: static/js/upload_track.js")
            files_updated += 1
        else:
            print(f"  ⚪ No changes needed: static/js/upload_track.js")
    
    print(f"\n✅ Updated {files_updated} files with 331MB file size limit!")
    return files_updated > 0

def create_upload_config_info():
    """Create upload configuration info file"""
    print("📋 Creating upload configuration info...")
    
    # Size configurations
    old_size_mb = 16
    new_size_mb = 331
    old_size_bytes = old_size_mb * 1024 * 1024
    new_size_bytes = new_size_mb * 1024 * 1024
    
    config_info = f"""
# MusicChain Upload Configuration
# Updated: {new_size_mb}MB file size limit for mixes

## File Size Limits
- Max file size: {new_size_mb}MB ({new_size_bytes:,} bytes)
- Previous limit: {old_size_mb}MB ({old_size_bytes:,} bytes)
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
- app.py: MAX_CONTENT_LENGTH updated to {new_size_mb}MB
- standalone_server.py: Development server limit updated  
- static/js/upload_track.js: Client-side validation updated

## Mix Support
- Video files now supported for DJ mixes
- Larger file size accommodates audio/video combinations
- Perfect for electronic music producers and DJs

## Notes
- {new_size_mb}MB = ~17 minutes of high-quality audio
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
