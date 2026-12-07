#!/usr/bin/env python3
"""
Fix route registration - ensure app.py routes are loaded
"""

import pymysql
import sys
import os

def fix_route_registration():
    """Fix route registration by importing app.py routes"""
    
    print("🔧 Fixing Route Registration")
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
            # 1. Check __init__.py create_app function
            init_path = '/root/MusicChain-iThree/musicchaini3/__init__.py'
            
            with open(init_path, 'r') as f:
                init_content = f.read()
            
            print(f"📋 Checking __init__.py create_app function...")
            
            # 2. Check if app.py is imported in create_app
            if 'import app' in init_content or 'from app import' in init_content:
                print("✅ app.py imported in __init__.py")
            else:
                print("❌ app.py not imported in __init__.py")
                
                # 3. Add app.py import to create_app function
                lines = init_content.split('\n')
                fixed_lines = []
                changes_made = 0
                
                for i, line in enumerate(lines):
                    fixed_lines.append(line)
                    
                    # Add app.py import after db.init_app
                    if 'db.init_app(app)' in line:
                        fixed_lines.append('    # Import app.py to register routes')
                        fixed_lines.append('    import app')
                        changes_made += 1
                        print(f"   Added app.py import after line {i+1}")
                
                # 4. Write the fixed __init__.py
                if changes_made > 0:
                    with open(init_path, 'w') as f:
                        f.write('\n'.join(fixed_lines))
                    print(f"   ✅ Updated __init__.py with app.py import")
            
            # 5. Alternative: Update wsgi.py to use app.py directly
            wsgi_path = '/root/MusicChain-iThree/musicchaini3/wsgi.py'
            
            print(f"\n🔧 Updating wsgi.py to use app.py directly...")
            
            new_wsgi_content = '''import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Import app directly to get all routes
import app
from app import app as flask_app

if __name__ == "__main__":
    flask_app.run(host="0.0.0.0", port=5000)
'''
            
            with open(wsgi_path, 'w') as f:
                f.write(new_wsgi_content)
            
            print(f"   ✅ Updated wsgi.py to use app.py directly")
            
            # 6. Create a simple test to verify routes are loaded
            app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            
            with open(app_path, 'r') as f:
                app_content = f.read()
            
            route_count = app_content.count('@app.route')
            print(f"\n📊 Found {route_count} routes in app.py")
            
            # 7. Check for specific routes
            if '@app.route(\'/library\')' in app_content:
                print("✅ /library route found")
            else:
                print("❌ /library route missing")
            
            if '@app.route(\'/\')' in app_content or '@app.route("/")' in app_content:
                print("✅ Index route found")
            else:
                print("❌ Index route missing")
            
            print(f"\n🎉 Route registration fix applied!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test routes:")
            print(f"   http://152.53.122.73:5000/")
            print(f"   http://152.53.122.73:5000/library")
            print(f"   http://152.53.122.73:5000/frontpage")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_route_registration()
