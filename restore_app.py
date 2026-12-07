#!/usr/bin/env python3
"""
Restore app.py from backup and apply proper fixes
"""

import pymysql
import sys
import os

def restore_app():
    """Restore app.py from backup and apply fixes"""
    
    print("🔧 Restoring App.py from Backup")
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
            current_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            
            if os.path.exists(backup_path):
                print(f"📋 Found backup: {backup_path}")
                
                # 2. Read backup file
                with open(backup_path, 'r') as f:
                    backup_content = f.read()
                
                print(f"📋 Backup file size: {len(backup_content)} characters")
                
                # 3. Restore app.py
                with open(current_path, 'w') as f:
                    f.write(backup_content)
                
                print(f"   ✅ app.py restored from backup")
                
                # 4. Apply the musicchainiThree route fix properly
                with open(current_path, 'r') as f:
                    content = f.read()
                
                lines = content.split('\n')
                fixed_lines = []
                changes_made = 0
                
                for i, line in enumerate(lines):
                    # Fix the musicchainiThree route lines
                    if 'passive_generated["mccc"] - passive_burned["mccc"]' in line:
                        fixed_line = line.replace(
                            'passive_generated["mccc"] - passive_burned["mccc"]',
                            'float(passive_generated.get("mccc", 0) or 0) - float(passive_burned.get("mccc", 0) or 0)'
                        )
                        fixed_lines.append(fixed_line)
                        changes_made += 1
                        print(f"   Fixed line {i+1}: mccc calculation")
                    elif 'passive_generated["fuel"] - passive_burned["fuel"]' in line:
                        fixed_line = line.replace(
                            'passive_generated["fuel"] - passive_burned["fuel"]',
                            'float(passive_generated.get("fuel", 0) or 0) - float(passive_burned.get("fuel", 0) or 0)'
                        )
                        fixed_lines.append(fixed_line)
                        changes_made += 1
                        print(f"   Fixed line {i+1}: fuel calculation")
                    elif 'passive_generated["gas"] - passive_burned["gas"]' in line:
                        fixed_line = line.replace(
                            'passive_generated["gas"] - passive_burned["gas"]',
                            'float(passive_generated.get("gas", 0) or 0) - float(passive_burned.get("gas", 0) or 0)'
                        )
                        fixed_lines.append(fixed_line)
                        changes_made += 1
                        print(f"   Fixed line {i+1}: gas calculation")
                    else:
                        fixed_lines.append(line)
                
                # 5. Write the fixed file
                if changes_made > 0:
                    with open(current_path, 'w') as f:
                        f.write('\n'.join(fixed_lines))
                    print(f"   ✅ Applied {changes_made} fixes to musicchainiThree route")
                
                print(f"\n🎉 App.py restored and fixed!")
                print(f"🚀 Restart Flask app to apply fixes")
                print(f"   flask run --debug")
                
            else:
                print(f"❌ Backup file not found: {backup_path}")
                print(f"📋 Available backups:")
                backup_dir = '/root/MusicChain-iThree/musicchaini3/backups'
                if os.path.exists(backup_dir):
                    for item in os.listdir(backup_dir):
                        if os.path.isdir(os.path.join(backup_dir, item)):
                            print(f"   📁 {item}")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    restore_app()
