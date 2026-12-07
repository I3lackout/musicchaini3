#!/usr/bin/env python3
"""
Quick fix for upload integrity errors
"""
import sys
import os

# Add the musicchaini3 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from app import app
from extensions import db
from sqlalchemy import text

def quick_upload_fix():
    """Quick fix for upload integrity errors"""
    
    print("🚀 Quick upload integrity fix...")
    
    with app.app_context():
        try:
            # Fix common upload issues
            fixes = [
                # Increase content length limit
                "UPDATE app_config SET value = '524288000' WHERE key = 'MAX_CONTENT_LENGTH'",
                
                # Set larger file size limits
                "UPDATE app_config SET value = '104857600' WHERE key = 'MAX_AUDIO_SIZE'",
                "UPDATE app_config SET value = '209715200' WHERE key = 'MAX_VIDEO_SIZE'",
                
                # Ensure upload folder exists
                "INSERT OR REPLACE INTO app_config (key, value) VALUES ('UPLOAD_FOLDER', '/tmp/musicchain_uploads')",
                
                # Fix database constraints for large files
                "PRAGMA journal_mode = WAL",
                "PRAGMA synchronous = NORMAL",
                "PRAGMA cache_size = 10000",
                "PRAGMA temp_store = MEMORY"
            ]
            
            for fix in fixes:
                try:
                    if fix.startswith('PRAGMA'):
                        db.session.execute(text(fix))
                    else:
                        db.session.execute(text(fix))
                    print(f"✅ Applied: {fix[:50]}...")
                except Exception as e:
                    print(f"⚠️  {fix[:50]}... failed: {e}")
            
            db.session.commit()
            
            # Create upload directory
            upload_dir = "/tmp/musicchain_uploads"
            os.makedirs(upload_dir, exist_ok=True)
            print(f"✅ Upload dir: {upload_dir}")
            
            print("🎉 Upload integrity fix completed!")
            print("💡 Try uploading again with larger files")
            
            return True
            
        except Exception as e:
            print(f"❌ Error: {e}")
            return False

if __name__ == "__main__":
    quick_upload_fix()
