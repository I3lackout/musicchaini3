#!/usr/bin/env python3
"""
Fix indentation error in app.py
"""

import pymysql
import sys
import os

def fix_indentation_error():
    """Fix indentation error in app.py"""
    
    print("🔧 Fixing Indentation Error")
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
            # 1. Read current app.py
            app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            
            with open(app_path, 'r') as f:
                app_content = f.read()
            
            print(f"📋 Fixing indentation error...")
            
            # 2. Fix indentation by removing orphaned lines
            lines = app_content.split('\n')
            fixed_lines = []
            
            for line in lines:
                # Skip orphaned return statement
                if 'return render_template(\'iX3.html\')' in line and line.strip().startswith('return'):
                    continue
                # Skip orphaned function definitions
                if line.strip().startswith('def ix3():') or line.strip().startswith('def on_chain():'):
                    continue
                # Skip lines that are just decorators without functions
                if '@login_required' in line and len(fixed_lines) > 0:
                    # Check if the previous line was a route we removed
                    if len(fixed_lines) > 0 and ('@app.route' in fixed_lines[-1] or 'ix3' in fixed_lines[-1] or 'on_chain' in fixed_lines[-1]):
                        continue
                
                fixed_lines.append(line)
            
            # 3. Write the fixed app.py
            with open(app_path, 'w') as f:
                f.write('\n'.join(fixed_lines))
            
            print(f"   ✅ Fixed indentation error")
            print(f"   ✅ Removed orphaned lines")
            
            print(f"\n🎉 Indentation error fixed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_indentation_error()
