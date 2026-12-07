#!/usr/bin/env python3
"""
Final route fix - ensure app.py routes are properly registered
"""

import pymysql
import sys
import os

def final_route_fix():
    """Final fix to register app.py routes properly"""
    
    print("🔧 Final Route Registration Fix")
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
            # 1. Update __init__.py to properly import app.py routes
            init_path = '/root/MusicChain-iThree/musicchaini3/__init__.py'
            
            with open(init_path, 'r') as f:
                init_content = f.read()
            
            print(f"📋 Adding app.py route registration to __init__.py...")
            
            # 2. Add app.py import after all extensions are initialized
            lines = init_content.split('\n')
            fixed_lines = []
            
            for i, line in enumerate(lines):
                fixed_lines.append(line)
                
                # Add app.py import after talisman.init_app(app)
                if 'talisman.init_app(app)' in line:
                    fixed_lines.append('')
                    fixed_lines.append('    # Import app.py to register all routes')
                    fixed_lines.append('    import app')
                    fixed_lines.append('')
                    print(f"   Added app.py import after line {i+1}")
            
            # 3. Write the updated __init__.py
            with open(init_path, 'w') as f:
                f.write('\n'.join(fixed_lines))
            
            print(f"   ✅ Updated __init__.py")
            
            # 4. Check if app.py has routes
            app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            
            with open(app_path, 'r') as f:
                app_content = f.read()
            
            route_count = app_content.count('@app.route')
            print(f"📊 Found {route_count} routes in app.py")
            
            # 5. Check for key routes
            key_routes = ['/', '/frontpage', '/library', '/I3lockchain', '/musicchainiThree']
            
            for route in key_routes:
                if f"@app.route('{route}')" in app_content or f'@app.route("{route}")' in app_content:
                    print(f"   ✅ {route} route found")
                else:
                    print(f"   ❌ {route} route missing")
            
            # 6. Add missing index route if needed
            if '@app.route(\'/\')' not in app_content and '@app.route("/")' not in app_content:
                print(f"🔧 Adding missing index route...")
                
                # Find where to add the index route (after imports)
                app_lines = app_content.split('\n')
                updated_app_lines = []
                
                for line in app_lines:
                    updated_app_lines.append(line)
                    
                    # Add index route after the last import
                    if line.startswith('from ') and 'import' in line:
                        continue
                    elif line.startswith('import ') and not line.startswith('import app'):
                        continue
                    elif line.strip() == '' and updated_app_lines[-1].startswith('import'):
                        updated_app_lines.append('')
                        updated_app_lines.append('')
                        updated_app_lines.append('@app.route(\'/\')')
                        updated_app_lines.append('def index():')
                        updated_app_lines.append('    return redirect(\'/frontpage\')')
                        updated_app_lines.append('')
                        print(f"   ✅ Added index route")
                        break
                
                # Write updated app.py
                with open(app_path, 'w') as f:
                    f.write('\n'.join(updated_app_lines))
            
            print(f"\n🎉 Final route fix completed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test routes:")
            print(f"   http://152.53.122.73:5000/")
            print(f"   http://152.53.122.73:5000/frontpage")
            print(f"   http://152.53.122.73:5000/library")
            print(f"   http://152.53.122.73:5000/I3lockchain")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    final_route_fix()
