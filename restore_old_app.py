#!/usr/bin/env python3
"""
Restore old app.py from backup
"""

import pymysql
import sys
import os

def restore_old_app():
    """Restore old app.py from backup"""
    
    print("🔧 Restoring Old App from Backup")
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
            # 1. Check if backup exists
            backup_path = '/root/MusicChain-iThree/musicchaini3/app.py.broken'
            
            if os.path.exists(backup_path):
                print(f"📋 Found backup app.py")
                
                # 2. Restore the backup
                current_app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
                
                with open(backup_path, 'r') as f:
                    backup_content = f.read()
                
                # Restore the backup
                with open(current_app_path, 'w') as f:
                    f.write(backup_content)
                
                print(f"   ✅ Restored old app from backup")
                
            else:
                print(f"   ❌ Backup app.py not found")
        
        connection.close()
        
        print(f"\n🎉 App restoration completed!")
        print(f"🚀 Restart Flask app to apply fixes:")
        print(f"   flask run --debug")
        print(f"🌐 Test: http://152.53.122.73:5000/")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    restore_old_app()
