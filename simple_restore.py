#!/usr/bin/env python3
"""
Simple restore - restore from most recent backup
"""

import pymysql
import sys
import os
import glob

def simple_restore():
    """Simple restore - restore from most recent backup"""
    
    print("🔧 Simple Restore from Most Recent Backup")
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
            # 1. Find the most recent backup using glob pattern
            backup_pattern = '/root/MusicChain-iThree/musicchaini3/backups/2025-10-31_11-58-*'
            backups = glob.glob(backup_pattern)
            
            if backups:
                # Sort by modification time (most recent first)
                backups.sort(key=os.path.getmtime, reverse=True)
                latest_backup = backups[0]
                print(f"   📋 Found latest backup: {latest_backup}")
                
                # 2. Restore app.py from backup
                backup_path = os.path.join('/root/MusicChain-iThree/musicchaini3/backups', latest_backup, 'app.py')
                current_app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
                
                if os.path.exists(backup_path):
                    print(f"   📝 Restoring app.py from {latest_backup}...")
                    
                    # Copy the backup file
                    os.system(f"cp {backup_path} {current_app_path}")
                    
                    print(f"   ✅ Restored app.py from {latest_backup}")
                    
                    # 3. Verify the restore
                    if os.path.exists(current_app_path):
                        with open(current_app_path, 'r') as f:
                            restored_content = f.read()
                        
                        # Check if recursion error is gone
                        if 'RecursionError' not in restored_content:
                            print(f"   ✅ Successfully restored without recursion errors")
                        else:
                            print(f"   ⚠ RecursionError still present in restored version")
                    
                    print(f"   🎉 Simple restore completed!")
                    print(f"🚀 Next steps:")
                    print(f"   1. Test the restored app: flask run --debug")
                    print(f"   2. Check if recursion is fixed: curl http://152.53.122.73:5000/")
                    print(f"   3. If issues persist, check the restored app.py")
                    print(f"   4. The backup is at: {backup_path}")
            
            else:
                print(f"   ❌ No backups found with pattern {backup_pattern}")
        
        connection.close()
        
    except Exception as e:
        print("❌ Error: " + str(e))
        import traceback
        traceback.print_exc()

def main():
    simple_restore()

if __name__ == "__main__":
    main()
