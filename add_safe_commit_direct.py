#!/usr/bin/env python3
"""
Add safe_commit function directly before update_last_seen
"""

import pymysql
import sys
import os

def add_safe_commit_direct():
    """Add safe_commit function directly before update_last_seen"""
    
    print("🔧 Adding safe_commit Function Directly")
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
            # 1. Read app.py
            app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            
            with open(app_path, 'r') as f:
                app_content = f.read()
            
            print(f"📋 Adding safe_commit function before update_last_seen...")
            
            # 2. Find update_last_seen function and add safe_commit before it
            lines = app_content.split('\n')
            fixed_lines = []
            
            for i, line in enumerate(lines):
                fixed_lines.append(line)
                
                # Look for update_last_seen function
                if 'def update_last_seen():' in line:
                    # Add safe_commit function right before it
                    fixed_lines.insert(i, [
                        '',
                        '# Database utility functions',
                        'def safe_commit(session):',
                        '    """Safe commit for database sessions"""',
                        '    try:',
                        '        session.commit()',
                        '        return True',
                        '    except Exception as e:',
                        '        session.rollback()',
                        '        return False',
                        ''
                    ])
                    print(f"   ✅ Added safe_commit function before update_last_seen")
                    break
            
            # 3. Write the fixed app.py
            with open(app_path, 'w') as f:
                f.write('\n'.join(fixed_lines))
            
            print(f"   ✅ Added safe_commit function")
            
            print(f"\n🎉 safe_commit function added!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    add_safe_commit_direct()
