#!/usr/bin/env python3
"""
Check and fix Flask app structure
"""

import pymysql
import sys
import os

def check_and_fix_app():
    """Check and fix Flask app structure"""
    
    print("🔧 Checking and Fixing Flask App Structure")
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
            app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            
            with open(app_path, 'r') as f:
                app_content = f.read()
            
            print(f"📋 Checking Flask app structure...")
            
            # 2. Check if Flask app is properly defined
            if 'app = Flask(__name__)' not in app_content:
                print(f"   ❌ Flask app not found!")
                
                # Look for any Flask app creation
                if 'Flask(' in app_content:
                    print(f"   📍 Found Flask creation but not as 'app'")
                
                # Fix the Flask app definition
                lines = app_content.split('\n')
                fixed_lines = []
                
                for line in lines:
                    fixed_lines.append(line)
                    
                    # Add proper Flask app creation after imports
                    if 'from flask import Flask' in line:
                        fixed_lines.extend([
                            '',
                            '# Create Flask app',
                            'app = Flask(__name__)',
                            ''
                        ])
                        print(f"   ✅ Added Flask app creation")
                        break
                
                app_content = '\n'.join(fixed_lines)
                
                # Write the fixed app.py
                with open(app_path, 'w') as f:
                    f.write(app_content)
            
            # 3. Check if app is at module level
            lines = app_content.split('\n')
            app_found = False
            indent_level = 0
            
            for line in lines:
                if 'app = Flask(__name__)' in line:
                    app_found = True
                    # Check indentation
                    indent_level = len(line) - len(line.lstrip())
                    if indent_level > 0:
                        print(f"   ❌ Flask app is indented (level: {indent_level})")
                        # Fix indentation
                        fixed_line = line.lstrip()
                        app_content = app_content.replace(line, fixed_line)
                        print(f"   ✅ Fixed Flask app indentation")
                    break
            
            if not app_found:
                print(f"   ❌ Flask app still not found!")
            
            # 4. Add __all__ to expose app
            if '__all__' not in app_content:
                lines = app_content.split('\n')
                fixed_lines = []
                
                for line in lines:
                    fixed_lines.append(line)
                    
                    # Add __all__ after Flask app creation
                    if 'app = Flask(__name__)' in line:
                        fixed_lines.extend([
                            '__all__ = [\'app\']',
                            ''
                        ])
                        print(f"   ✅ Added __all__ to expose app")
                        break
                
                app_content = '\n'.join(fixed_lines)
            
            # Write the final fixed app.py
            with open(app_path, 'w') as f:
                f.write(app_content)
            
            print(f"\n🎉 Flask app structure fixed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    check_and_fix_app()
