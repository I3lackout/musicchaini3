#!/usr/bin/env python3
"""
Fix missing CSRF token function
"""

import pymysql
import sys
import os

def fix_csrf_token():
    """Fix missing CSRF token function"""
    
    print("🔧 Fixing Missing CSRF Token Function")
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
            
            print(f"📋 Adding CSRF token function...")
            
            # 2. Add CSRF token function to Flask app
            csrf_code = '''

# Add CSRF token function
from flask_wtf.csrf import generate_csrf

@app.context_processor
def inject_csrf_token():
    """Inject CSRF token into all templates"""
    return dict(csrf_token=generate_csrf())
'''
            
            # 3. Add CSRF function after Flask app creation
            if 'app = Flask(__name__)' in app_content:
                # Find where to insert the function
                lines = app_content.split('\n')
                fixed_lines = []
                
                for line in lines:
                    fixed_lines.append(line)
                    
                    # Add CSRF function after Flask app creation
                    if 'app = Flask(__name__)' in line:
                        fixed_lines.extend(csrf_code.split('\n'))
                        print(f"   ✅ Added CSRF token function")
                        break
                
                # Write the fixed app.py
                with open(app_path, 'w') as f:
                    f.write('\n'.join(fixed_lines))
            
            print(f"   ✅ Added CSRF token to app.py")
            
            print(f"\n🎉 CSRF token function fixed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_csrf_token()
