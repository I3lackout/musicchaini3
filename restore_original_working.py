#!/usr/bin/env python3
"""
Restore original working app from backup
"""

import pymysql
import sys
import os

def restore_original_working():
    """Restore original working app from backup"""
    
    print("🔧 Restoring Original Working App")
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
            # 1. Use the original working backup from 2025-10-31
            backup_path = '/root/MusicChain-iThree/musicchaini3/backups/2025-10-31_11-58-28/app.py'
            
            if os.path.exists(backup_path):
                print(f"📋 Found original working backup")
                
                # 2. Read the original working app
                with open(backup_path, 'r') as f:
                    backup_content = f.read()
                
                # 3. Restore it
                current_app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
                
                # Backup current app first
                if os.path.exists(current_app_path):
                    os.rename(current_app_path, current_app_path + '.current')
                    print(f"   📄 Backed up current app to app.py.current")
                
                # Restore the original working app
                with open(current_app_path, 'w') as f:
                    f.write(backup_content)
                
                print(f"   ✅ Restored original working app")
                print(f"   📄 App lines: {len(backup_content.split())}")
                
            else:
                print(f"   ❌ Original backup not found")
        
        connection.close()
        
        print(f"\n🎉 Restoration completed!")
        print(f"🚀 Restart Flask app to apply fixes:")
        print(f"   flask run --debug")
        print(f"🌐 Test: http://152.53.122.73:5000/")
        print(f"📋 Available routes should include:")
        print(f"   / - Main page (redirects to frontpage)")
        print(f"   /frontpage - Frontpage")
        print(f"   /I3lockchain - Blockchain view")
        print(f"   /musicchainiThree - MusicChain view")
        print(f"   /ix3 - IX3 page")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    restore_original_working()
