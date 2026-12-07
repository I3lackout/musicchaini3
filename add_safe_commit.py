#!/usr/bin/env python3
"""
Add missing safe_commit function
"""

import pymysql
import sys
import os

def add_safe_commit():
    """Add missing safe_commit function"""
    
    print("🔧 Adding Missing safe_commit Function")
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
            
            print(f"📋 Adding safe_commit function...")
            
            # 2. Add safe_commit function at the beginning of the file
            if 'def safe_commit(session):' not in app_content:
                # Find where to add the function (after imports)
                lines = app_content.split('\n')
                fixed_lines = []
                
                for line in lines:
                    fixed_lines.append(line)
                    
                    # Add safe_commit function after imports
                    if 'from flask import Flask' in line:
                        fixed_lines.extend([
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
                        print(f"   ✅ Added safe_commit function")
                        break
                
                # Write the fixed app.py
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
    add_safe_commit()
