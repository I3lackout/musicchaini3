#!/usr/bin/env python3
"""
Fix wsgi.py import error - update to use proper app import
"""

import pymysql
import sys
import os

def fix_wsgi_import():
    """Fix the wsgi.py import error by updating import statement"""
    
    print("🔧 Fixing WSGI Import Error")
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
            # 1. Check current wsgi.py
            wsgi_path = '/root/MusicChain-iThree/musicchaini3/wsgi.py'
            
            with open(wsgi_path, 'r') as f:
                content = f.read()
            
            print(f"📋 Current wsgi.py content:")
            print(f"   {content}")
            
            # 2. Update wsgi.py to use proper import
            new_wsgi_content = '''import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from __init__ import create_app
app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
'''
            
            print(f"\n🔧 Updating wsgi.py to use proper import...")
            
            with open(wsgi_path, 'w') as f:
                f.write(new_wsgi_content)
            
            print(f"   ✅ wsgi.py updated")
            print(f"   ✅ Now using create_app() from __init__.py")
            
            print(f"\n🎉 WSGI import error fixed!")
            print(f"🚀 Restart Flask app to apply fixes")
            print(f"   flask run --debug")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_wsgi_import()
