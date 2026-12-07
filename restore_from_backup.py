#!/usr/bin/env python3
"""
Restore app from backup to fix syntax errors
"""

import pymysql
import sys
import os

def restore_from_backup():
    """Restore app from backup to fix syntax errors"""
    
    print("🔧 Restoring App from Backup")
    print("=" * 50)
    
    try:
        # Connect to MySQL
        connection = pymysql.connect(
            host='localhost',
            user='MusicChainiThreeUser',
            password='TestZ123',
            database='MusicChainDatabase',
            charset='utf8mb4',
            cursorclass=pymysql.cursors.DictCursor
        )
        
        print("✅ Connected to MySQL database")
        
        with connection.cursor() as cursor:
            # 1. Use the original working backup
            backup_path = '/root/MusicChain-iThree/musicchaini3/backups/2025-10-31_11-58-28/app.py'
            
            if os.path.exists(backup_path):
                print(f"📋 Restoring from original backup...")
                
                # 2. Read the backup
                with open(backup_path, 'r') as f:
                    backup_content = f.read()
                
                # 3. Restore it
                current_app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
                
                with open(current_app_path, 'w') as f:
                    f.write(backup_content)
                
                print(f"   ✅ Restored app from backup")
                print(f"   📄 App lines: {len(backup_content.split())}")
                
            else:
                print(f"   ❌ Backup not found")
        
        connection.close()
        
        print(f"\n🎉 App restored from backup!")
        print(f"🚀 Restart Flask app to apply fixes:")
        print(f"   flask run --debug")
        print(f"🌐 Test: http://152.53.122.73:5000/")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    restore_from_backup()
