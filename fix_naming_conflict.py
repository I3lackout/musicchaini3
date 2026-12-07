#!/usr/bin/env python3
"""
Fix naming conflict between app module and Flask app instance
"""

import pymysql
import sys
import os

def fix_naming_conflict():
    """Fix the naming conflict in __init__.py"""
    
    print("🔧 Fixing App Naming Conflict")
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
            # 1. Read current __init__.py
            init_path = '/root/MusicChain-iThree/musicchaini3/__init__.py'
            
            with open(init_path, 'r') as f:
                init_content = f.read()
            
            print(f"📋 Fixing naming conflict in __init__.py...")
            
            # 2. Fix the import conflict
            lines = init_content.split('\n')
            fixed_lines = []
            
            for i, line in enumerate(lines):
                # Change "import app" to "import app as app_module"
                if line.strip() == 'import app':
                    fixed_lines.append('    # Import app module to register routes')
                    fixed_lines.append('    import app as app_module')
                    print(f"   Fixed line {i+1}: changed import app to import app as app_module")
                else:
                    fixed_lines.append(line)
            
            # 3. Write the fixed __init__.py
            with open(init_path, 'w') as f:
                f.write('\n'.join(fixed_lines))
            
            print(f"   ✅ Fixed naming conflict")
            
            # 4. Also update wsgi.py to use the correct import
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
            
            print(f"   ✅ Updated wsgi.py")
            
            print(f"\n🎉 Naming conflict fixed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Routes should now work properly!")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_naming_conflict()
