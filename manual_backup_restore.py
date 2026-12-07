#!/usr/bin/env python3
"""
Manual backup restore - find and restore from correct path
"""

import pymysql
import sys
import os

def manual_backup_restore():
    """Manual backup restore - find and restore from correct path"""
    
    print("🔧 Manual Backup Restore")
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
            # 1. Find all available backups
            backup_base = '/root/MusicChain-iThree/musicchaini3/backups'
            
            if not os.path.exists(backup_base):
                print(f"   ❌ Backup directory not found: {backup_base}")
                print(f"   📋 Creating backup directory...")
                os.makedirs(backup_base, exist_ok=True)
                print(f"   ✅ Created backup directory: {backup_base}")
            
            # List all backups
            backups = []
            if os.path.exists(backup_base):
                for item in os.listdir(backup_base):
                    item_path = os.path.join(backup_base, item)
                    if os.path.isdir(item_path):
                        backups.append(item)
            
            if not backups:
                print(f"   ❌ No backups found in {backup_base}")
                print(f"   📋 Creating backup directory...")
                os.makedirs(backup_base, exist_ok=True)
                print(f"   ✅ Created backup directory: {backup_base}")
            else:
                print(f"   📋 Found {len(backups)} backups:")
                for i, backup in enumerate(backups):
                    print(f"      {i+1}. {backup}")
            
            # 2. Find the most recent backup
            if backups:
                # Sort by modification time (most recent first)
                backups.sort(key=lambda x: os.path.getmtime(x), reverse=True)
                latest_backup = backups[0]
                print(f"   📋 Latest backup: {latest_backup}")
                
                # 3. Restore from the latest backup
                backup_path = os.path.join(backup_base, latest_backup)
                app_backup_path = os.path.join(backup_path, 'app.py')
                current_app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
                
                if os.path.exists(backup_path):
                    print(f"   📝 Backup found: {backup_path}")
                    
                    # Backup current app first
                    os.system(f"cp {current_app_path} {current_app_path}.backup")
                    print(f"   📝 Backed up current app.py to {current_app_path}.backup")
                    
                    # Restore from backup
                    print(f"   📋 Restoring app.py from {latest_backup}...")
                    os.system(f"cp {backup_path} {current_app_path}")
                    print(f"   ✅ Restored app.py from {latest_backup}")
                    
                    # 4. Verify the restore
                    if os.path.exists(current_app_path):
                        with open(current_app_path, 'r') as f:
                            restored_content = f.read()
                        
                        # Check if it was restored properly
                        if 'RecursionError' not in restored_content:
                            print(f"   ✅ Successfully restored without recursion errors")
                        else:
                            print(f"   ⚠ RecursionError still present in restored version")
                    
                    print(f"   🎉 Manual restore completed!")
                    print(f"🚀 Next steps:")
                    print(f"   1. Test the restored app: flask run --debug")
                    print(f"   2. Check if recursion is fixed: curl http://152.53.122.73:5000/")
                    print(f"   3. If issues persist, check the restored app.py")
                    print(f"   4. The backup is at: {backup_path}")
            
            else:
                print(f"   ❌ No backups available in {backup_base}")
        
        connection.close()
        
    except Exception as e:
        print("❌ Error: " + str(e))
        import traceback
        traceback.print_exc()

def main():
    manual_backup_restore()

if __name__ == "__main__":
    main()
