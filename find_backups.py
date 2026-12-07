#!/usr/bin/env python3
"""
Find available backups
"""

import pymysql
import sys
import os

def find_backups():
    """Find available backups"""
    
    print("🔧 Finding Available Backups")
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
            # 1. Check backups directory
            backups_dir = '/root/MusicChain-iThree/musicchaini3/backups'
            
            if os.path.exists(backups_dir):
                print(f"📋 Checking backups directory: {backups_dir}")
                
                # 2. List all backup directories
                backup_dirs = []
                for item in os.listdir(backups_dir):
                    item_path = os.path.join(backups_dir, item)
                    if os.path.isdir(item_path):
                        backup_dirs.append(item)
                        print(f"   📁 Found backup: {item}")
                
                # 3. Check for the specific date
                target_backup = None
                for backup_dir in backup_dirs:
                    if '11-01-2026' in backup_dir or '2026-01-11' in backup_dir:
                        target_backup = backup_dir
                        print(f"   ✅ Found target backup: {backup_dir}")
                        break
                
                if target_backup:
                    print(f"📄 Target backup path: {os.path.join(backups_dir, target_backup)}")
                    
                    # Check for app.py in the target backup
                    app_backup_path = os.path.join(backups_dir, target_backup, 'app.py')
                    if os.path.exists(app_backup_path):
                        print(f"   ✅ Found app.py in target backup")
                        
                        # Read the backup app
                        with open(app_backup_path, 'r') as f:
                            backup_content = f.read()
                        
                        print(f"📄 First 10 lines of backup app.py:")
                        for i, line in enumerate(backup_content.split('\n')[:10]):
                            print(f"   {i+1}: {line}")
                    else:
                        print(f"   ❌ app.py not found in target backup")
                else:
                    print(f"   ❌ No backup found for 11.01.2026")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    find_backups()
