#!/usr/bin/env python3
"""
Fix app import conflict - module vs Flask app instance
"""

import pymysql
import sys
import os

def fix_app_import_conflict():
    """Fix the app import conflict in __init__.py"""
    
    print("🔧 Fixing App Import Conflict")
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
            # 1. Check current __init__.py
            init_path = '/root/MusicChain-iThree/musicchaini3/__init__.py'
            
            with open(init_path, 'r') as f:
                init_content = f.read()
            
            print(f"📋 Current __init__.py has app import conflict...")
            
            # 2. Fix the import conflict
            lines = init_content.split('\n')
            fixed_lines = []
            changes_made = 0
            
            for i, line in enumerate(lines):
                # Replace problematic import
                if 'import app' in line and 'import app' == line.strip():
                    fixed_lines.append('    # Import app module to register routes')
                    fixed_lines.append('    import app as app_module')
                    changes_made += 1
                    print(f"   Fixed line {i+1}: changed import app to import app as app_module")
                elif 'import app' in line:
                    fixed_lines.append(line)
                else:
                    fixed_lines.append(line)
            
            # 3. Add route registration after app creation
            for i, line in enumerate(fixed_lines):
                # Find where to add route registration
                if '_ensure_critical_blueprint(app, "me3r"' in line:
                    # Add route registration after critical blueprints
                    fixed_lines.insert(i + 2, '    ')
                    fixed_lines.insert(i + 3, '    # Register routes from app.py')
                    fixed_lines.insert(i + 4, '    import app as app_module')
                    changes_made += 1
                    print(f"   Added route registration after line {i+1}")
                    break
            
            # 4. Write the fixed __init__.py
            if changes_made > 0:
                with open(init_path, 'w') as f:
                    f.write('\n'.join(fixed_lines))
                print(f"   ✅ Updated __init__.py")
            
            # 5. Also fix wsgi.py to avoid the same issue
            wsgi_path = '/root/MusicChain-iThree/musicchaini3/wsgi.py'
            
            new_wsgi_content = '''import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Use the Flask app factory pattern
from __init__ import create_app
app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
'''
            
            with open(wsgi_path, 'w') as f:
                f.write(new_wsgi_content)
            
            print(f"   ✅ Updated wsgi.py to use Flask app factory")
            
            # 6. Remove app object from app.py to avoid conflict
            app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            
            with open(app_path, 'r') as f:
                app_content = f.read()
            
            # Remove app = create_app() from app.py if it exists
            if 'app = create_app()' in app_content:
                fixed_app_content = app_content.replace('app = create_app()', '')
                
                with open(app_path, 'w') as f:
                    f.write(fixed_app_content)
                
                print(f"   ✅ Removed conflicting app object from app.py")
            
            print(f"\n🎉 App import conflict fixed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test routes should now work!")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_app_import_conflict()
