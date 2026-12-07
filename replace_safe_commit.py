#!/usr/bin/env python3
"""
Replace safe_commit call with direct commit
"""

import pymysql
import sys
import os

def replace_safe_commit():
    """Replace safe_commit call with direct commit"""
    
    print("🔧 Replacing safe_commit Call")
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
            
            print(f"📋 Replacing safe_commit with direct commit...")
            
            # 2. Replace safe_commit calls with direct commit
            if 'safe_commit(db.session)' in app_content:
                fixed_content = app_content.replace(
                    'safe_commit(db.session)',
                    'db.session.commit()'
                )
                
                with open(app_path, 'w') as f:
                    f.write(fixed_content)
                
                print(f"   ✅ Replaced safe_commit with direct commit")
            
            print(f"\n🎉 safe_commit replacement completed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    replace_safe_commit()
