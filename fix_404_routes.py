#!/usr/bin/env python3
"""
Fix 404 errors - ensure routes are properly registered
"""

import pymysql
import sys
import os

def fix_404_routes():
    """Fix 404 errors by ensuring routes are properly registered"""
    
    print("🔧 Fixing 404 Route Errors")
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
            # 1. Check if app.py has route definitions
            app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            
            with open(app_path, 'r') as f:
                content = f.read()
            
            print(f"📋 Checking app.py for routes...")
            
            # 2. Check for main routes
            route_count = content.count('@app.route')
            print(f"📊 Found {route_count} @app.route decorators")
            
            # 3. Check for index route specifically
            if '@app.route(\'/\')' in content or '@app.route("/")' in content:
                print("✅ Index route found")
            else:
                print("❌ Index route missing")
                
                # 4. Add basic index route if missing
                index_route = '''
@app.route('/')
def index():
    return redirect('/frontpage')
'''
                
                # Add index route before the app object definition
                if 'app = create_app()' in content:
                    new_content = content.replace('app = create_app()', index_route + '\n\napp = create_app()')
                    
                    with open(app_path, 'w') as f:
                        f.write(new_content)
                    
                    print("   ✅ Added index route")
            
            # 5. Check wsgi.py is properly configured
            wsgi_path = '/root/MusicChain-iThree/musicchaini3/wsgi.py'
            
            with open(wsgi_path, 'r') as f:
                wsgi_content = f.read()
            
            if 'from __init__ import create_app' in wsgi_content:
                print("✅ wsgi.py properly configured")
            else:
                print("❌ wsgi.py needs updating")
                
                new_wsgi = '''import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from __init__ import create_app
app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
'''
                
                with open(wsgi_path, 'w') as f:
                    f.write(new_wsgi)
                
                print("   ✅ Updated wsgi.py")
            
            # 6. Check blueprint_files/__init__.py has bp object
            bp_path = '/root/MusicChain-iThree/musicchaini3/blueprint_files/__init__.py'
            
            with open(bp_path, 'r') as f:
                bp_content = f.read()
            
            if 'bp = Blueprint(' in bp_content:
                print("✅ Blueprint bp object exists")
            else:
                print("❌ Blueprint bp object missing")
                
                new_bp = '''# blueprint_files/__init__.py

from flask import Blueprint

# Create a main blueprint for aggregated routes
bp = Blueprint('main', __name__)

# You can include any initialization code here if needed
# This file can be empty if no initialization is required
'''
                
                with open(bp_path, 'w') as f:
                    f.write(new_bp)
                
                print("   ✅ Created Blueprint bp object")
            
            # 7. Create a simple test route to verify app is working
            test_route = '''
@app.route('/test')
def test():
    return "MusicChain-iThree is working!"
'''
            
            with open(app_path, 'r') as f:
                current_content = f.read()
            
            if '/test' not in current_content:
                if 'app = create_app()' in current_content:
                    updated_content = current_content.replace('app = create_app()', test_route + '\n\napp = create_app()')
                    
                    with open(app_path, 'w') as f:
                        f.write(updated_content)
                    
                    print("   ✅ Added test route")
            
            print(f"\n🎉 Route fixes applied!")
            print(f"🚀 Restart Flask app and test:")
            print(f"   flask run --debug")
            print(f"   🌐 Test: http://152.53.122.73:5000/test")
            print(f"   🌐 Frontpage: http://152.53.122.73:5000/frontpage")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_404_routes()
