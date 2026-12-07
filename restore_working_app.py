#!/usr/bin/env python3
"""
Restore working app from backup
"""

import pymysql
import sys
import os
import shutil

def restore_working_app():
    """Restore working app from backup"""
    
    print("🔧 Restoring Working App from Backup")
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
            backup_path = '/root/MusicChain-iThree/musicchaini3/backups/2025-10-31_11-58-28/app.py'
            
            if os.path.exists(backup_path):
                print(f"📋 Found backup app.py")
                
                # 2. Read the backup app
                with open(backup_path, 'r') as f:
                    backup_content = f.read()
                
                # 3. Restore the backup to current app.py
                current_app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
                
                # Create a backup of current broken app
                shutil.copy2(current_app_path, current_app_path + '.broken')
                print(f"   📄 Backed up current app to app.py.broken")
                
                # Restore the working backup
                with open(current_app_path, 'w') as f:
                    f.write(backup_content)
                
                print(f"   ✅ Restored working app from backup")
                
                # 4. Add the missing fixes to the restored app
                # Add format_time filter
                filter_code = '''

# Add format_time filter
@app.template_filter('format_time')
def format_time(seconds):
    """Format seconds as time display"""
    if not seconds:
        return "0:00"
    
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"
'''
                
                # Add the filter to the restored app
                with open(current_app_path, 'a') as f:
                    f.write(filter_code)
                
                print(f"   ✅ Added format_time filter")
                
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
    restore_working_app()
