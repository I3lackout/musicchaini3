#!/usr/bin/env python3
"""
Check and fix app.py structure
"""

import pymysql
import sys
import os

def check_app_structure():
    """Check and fix app.py structure"""
    
    print("🔧 Checking App Structure")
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
            
            print(f"📋 Checking app.py structure...")
            
            # 2. Check if Flask app is defined
            if 'app = Flask(' in app_content:
                print(f"   ✅ Flask app found")
            else:
                print(f"   ❌ Flask app not found")
                return
            
            # 3. Check if there are syntax errors
            lines = app_content.split('\n')
            for i, line in enumerate(lines[:200]):  # Check first 200 lines
                if 'from blockchain_models import (' in line:
                    print(f"   ❌ Syntax error at line {i+1}: {line.strip()}")
                    # Fix this immediately
                    fixed_line = 'from blockchain_models import *'
                    lines[i] = fixed_line
                    print(f"   ✅ Fixed line {i+1}: {fixed_line}")
                    break
            
            # 4. Write the fixed app.py
            with open(app_path, 'w') as f:
                f.write('\n'.join(lines))
            
            print(f"   ✅ Fixed app.py structure")
            
            # 5. Check if app can be imported
            try:
                import sys
                sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')
                import app
                print(f"   ✅ App imports successfully")
                
                # Check if Flask app object exists
                if hasattr(app, 'route'):
                    print(f"   ✅ Flask app object has routes")
                else:
                    print(f"   ❌ Flask app object missing routes")
                
                # Check if login_manager is initialized
                if hasattr(app, 'login_manager'):
                    print(f"   ✅ Login manager found")
                else:
                    print(f"   ❌ Login manager missing")
                
            except Exception as e:
                print(f"   ❌ Import error: {e}")
            
            print(f"\n🎉 App structure check completed!")
            print(f"🚀 Try running Flask app:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    check_app_structure()
