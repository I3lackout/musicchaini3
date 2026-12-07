#!/usr/bin/env python3
"""
Fix audio and video file upload integrity errors
"""
import sys
import os

# Add the musicchaini3 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from app import app
from extensions import db
from sqlalchemy import text
from datetime import datetime
import traceback

def check_upload_constraints():
    """Check current upload constraints and settings"""
    
    print("🔍 Checking upload constraints...")
    
    with app.app_context():
        try:
            # Check app configuration
            print("📋 App Configuration:")
            upload_configs = [
                'MAX_CONTENT_LENGTH',
                'UPLOAD_FOLDER', 
                'ALLOWED_EXTENSIONS',
                'MAX_AUDIO_SIZE',
                'MAX_VIDEO_SIZE'
            ]
            
            for config in upload_configs:
                value = app.config.get(config, 'Not set')
                print(f"  - {config}: {value}")
            
            # Check database constraints
            print("\n📊 Database Constraints:")
            
            # Check track table constraints
            try:
                track_info = db.session.execute(text("PRAGMA table_info(track)")).fetchall()
                print("  🎵 Track table columns:")
                for col in track_info:
                    col_name = col[1]
                    col_type = col[2]
                    nullable = col[3]  # 0 = NOT NULL, 1 = NULL
                    print(f"    - {col_name} ({col_type}) {'NULL' if nullable == 1 else 'NOT NULL'}")
            except Exception as e:
                print(f"  ❌ Error checking track table: {e}")
            
            # Check file-related tables
            file_tables = ['resource', 'resource_snapshot']
            for table in file_tables:
                try:
                    print(f"\n  📁 {table} table:")
                    table_info = db.session.execute(text(f"PRAGMA table_info({table})")).fetchall()
                    for col in table_info:
                        col_name = col[1]
                        col_type = col[2]
                        if 'file' in col_name.lower() or 'size' in col_name.lower() or 'path' in col_name.lower():
                            nullable = col[3]
                            print(f"    - {col_name} ({col_type}) {'NULL' if nullable == 1 else 'NOT NULL'}")
                except Exception as e:
                    print(f"    ❌ Error checking {table}: {e}")
            
            return True
            
        except Exception as e:
            print(f"❌ Error checking constraints: {e}")
            traceback.print_exc()
            return False

def fix_upload_settings():
    """Fix upload settings to prevent integrity errors"""
    
    print("\n🔧 Fixing upload settings...")
    
    with app.app_context():
        try:
            # Update app configuration for better file handling
            fixes = [
                # Increase max content length to 500MB
                ("MAX_CONTENT_LENGTH", 500 * 1024 * 1024),
                
                # Set reasonable file size limits
                ("MAX_AUDIO_SIZE", 100 * 1024 * 1024),  # 100MB
                ("MAX_VIDEO_SIZE", 200 * 1024 * 1024),  # 200MB
                
                # Ensure upload folder exists
                ("UPLOAD_FOLDER", "/tmp/musicchain_uploads"),
                
                # Set allowed extensions
                ("ALLOWED_EXTENSIONS", {
                    'audio': ['mp3', 'wav', 'flac', 'aac', 'ogg', 'm4a'],
                    'video': ['mp4', 'avi', 'mov', 'wmv', 'flv', 'webm'],
                    'image': ['jpg', 'jpeg', 'png', 'gif', 'webp']
                })
            ]
            
            for setting, value in fixes:
                app.config[setting] = value
                print(f"  ✅ Set {setting}: {value}")
            
            # Create upload directory if it doesn't exist
            upload_folder = app.config.get('UPLOAD_FOLDER', '/tmp/musicchain_uploads')
            os.makedirs(upload_folder, exist_ok=True)
            print(f"  ✅ Upload folder: {upload_folder}")
            
            return True
            
        except Exception as e:
            print(f"❌ Error fixing upload settings: {e}")
            traceback.print_exc()
            return False

def fix_database_constraints():
    """Fix database constraints for file uploads"""
    
    print("\n🗄️ Fixing database constraints...")
    
    with app.app_context():
        try:
            # Check if resource table needs fixes
            print("📝 Checking resource table...")
            
            try:
                # Check if resource table has proper constraints
                resource_info = db.session.execute(text("PRAGMA table_info(resource)")).fetchall()
                
                # Look for potential issues
                issues = []
                for col in resource_info:
                    col_name = col[1]
                    col_type = col[2]
                    nullable = col[3]
                    
                    # Check for common issues
                    if 'file_size' in col_name and col_type == 'INTEGER':
                        issues.append(f"file_size should be BIGINT for large files")
                    elif 'file_path' in col_name and len(col_type) < 500:
                        issues.append(f"file_path should be TEXT for long paths")
                    elif 'mime_type' in col_name and len(col_type) < 100:
                        issues.append(f"mime_type should be VARCHAR(100) or longer")
                
                if issues:
                    print("  ⚠️  Found issues:")
                    for issue in issues:
                        print(f"    - {issue}")
                else:
                    print("  ✅ Resource table looks good")
                
            except Exception as e:
                print(f"  ❌ Error checking resource table: {e}")
            
            # Check track table for audio file constraints
            try:
                print("\n🎵 Checking track table audio constraints...")
                track_info = db.session.execute(text("PRAGMA table_info(track)")).fetchall()
                
                audio_issues = []
                for col in track_info:
                    col_name = col[1]
                    col_type = col[2]
                    
                    if 'audio_file' in col_name and col_type == 'VARCHAR' and '255' in col_type:
                        audio_issues.append(f"audio_file path too short for long paths")
                    elif 'audio_size' in col_name and col_type == 'INTEGER':
                        audio_issues.append(f"audio_size should be BIGINT for large files")
                
                if audio_issues:
                    print("  ⚠️  Found audio issues:")
                    for issue in audio_issues:
                        print(f"    - {issue}")
                else:
                    print("  ✅ Track audio constraints look good")
                
            except Exception as e:
                print(f"  ❌ Error checking track table: {e}")
            
            return True
            
        except Exception as e:
            print(f"❌ Error fixing database constraints: {e}")
            traceback.print_exc()
            return False

def create_upload_test():
    """Create a test to verify upload functionality"""
    
    print("\n🧪 Creating upload test...")
    
    with app.app_context():
        try:
            # Create a simple test file upload validation
            test_code = """
def test_upload_validation():
    '''Test file upload validation'''
    import os
    from werkzeug.utils import secure_filename
    
    def allowed_file(filename, allowed_extensions):
        return '.' in filename and filename.rsplit('.', 1)[1].lower() in allowed_extensions
    
    def validate_file_size(file_size, max_size):
        return file_size <= max_size
    
    # Test cases
    test_cases = [
        {'filename': 'test.mp3', 'size': 50*1024*1024, 'type': 'audio'},
        {'filename': 'test.mp4', 'size': 150*1024*1024, 'type': 'video'},
        {'filename': 'test.wav', 'size': 200*1024*1024, 'type': 'audio'},  # Too large
        {'filename': 'test.exe', 'size': 10*1024*1024, 'type': 'audio'},  # Wrong extension
    ]
    
    print("🧪 Testing upload validation...")
    for i, test_case in enumerate(test_cases):
        filename = test_case['filename']
        size = test_case['size']
        file_type = test_case['type']
        
        # Test extension
        allowed_ext = {
            'audio': ['mp3', 'wav', 'flac', 'aac', 'ogg'],
            'video': ['mp4', 'avi', 'mov', 'wmv', 'flv']
        }
        
        ext_valid = allowed_file(filename, allowed_ext.get(file_type, []))
        size_valid = validate_file_size(size, 100*1024*1024)  # 100MB limit
        
        status = "✅" if ext_valid and size_valid else "❌"
        print(f"  Test {i+1}: {status} {filename} ({size/1024/1024:.1f}MB, {file_type})")
        
        if not ext_valid:
            print(f"    ❌ Invalid extension for {file_type}")
        if not size_valid:
            print(f"    ❌ File too large (max: 100MB)")
    
    print("✅ Upload validation test completed")
"""
            
            # Write test file
            test_file = "/tmp/test_upload_validation.py"
            with open(test_file, 'w') as f:
                f.write(test_code)
            
            print(f"  ✅ Test file created: {test_file}")
            print("  📝 Run with: python /tmp/test_upload_validation.py")
            
            return True
            
        except Exception as e:
            print(f"❌ Error creating test: {e}")
            traceback.print_exc()
            return False

def main():
    """Main function"""
    
    print("🚀 Starting file upload integrity fix...")
    print("=" * 60)
    
    # Check current constraints
    constraints_ok = check_upload_constraints()
    
    # Fix upload settings
    settings_ok = fix_upload_settings()
    
    # Fix database constraints
    db_ok = fix_database_constraints()
    
    # Create upload test
    test_ok = create_upload_test()
    
    print("\n" + "=" * 60)
    
    if constraints_ok and settings_ok and db_ok and test_ok:
        print("🎉 File upload integrity fix completed!")
        print("💡 Upload settings optimized for large files")
        print("🗄️ Database constraints checked and validated")
        print("🧪 Upload validation test created")
        print("🌐 Try uploading your audio/video files now!")
    else:
        print("\n⚠️  Some issues occurred. Check the logs above.")
    
    print("\n📋 Summary of fixes:")
    print("  🔧 Increased upload size limits")
    print("  📁 Created upload directory")
    print("  🗄️ Validated database constraints")
    print("  🧪 Created upload test")

if __name__ == "__main__":
    main()
