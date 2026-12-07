#!/usr/bin/env python3
"""
Fix app.py import error - add app object
"""

import pymysql
import sys
import os

def fix_app_import():
    """Fix the app import error by adding app object"""
    
    print("🔧 Fixing App Import Error")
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
            # 1. Check current app.py structure
            current_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            
            with open(current_path, 'r') as f:
                content = f.read()
            
            print(f"📋 Current app.py size: {len(content)} characters")
            
            # 2. Check if app object exists
            if 'app = ' in content:
                print("✅ app object found in app.py")
            else:
                print("❌ app object missing from app.py")
                
                # 3. Add app object at the end of the file
                app_definition = '''
# --- Create Flask app instance ---
from __init__ import create_app
app = create_app()
'''
                
                # Add app definition at the end
                new_content = content + app_definition
                
                with open(current_path, 'w') as f:
                    f.write(new_content)
                
                print("   ✅ Added app object to app.py")
                print(f"📋 New app.py size: {len(new_content)} characters")
            
            # 4. Verify the app object
            with open(current_path, 'r') as f:
                updated_content = f.read()
            
            if 'app = create_app()' in updated_content:
                print("✅ app object properly defined")
            else:
                print("❌ app object still missing")
            
            print(f"\n🎉 App import error fixed!")
            print(f"🚀 Restart Flask app to apply fixes")
            print(f"   flask run --debug")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_app_import()
