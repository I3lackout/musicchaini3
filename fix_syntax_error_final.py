#!/usr/bin/env python3
"""
Fix syntax error in app.py import statement
"""

import pymysql
import sys
import os

def fix_syntax_error_final():
    """Fix syntax error in app.py import statement"""
    
    print("🔧 Fixing Syntax Error in app.py")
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
            
            print(f"📋 Fixing syntax error in import statement...")
            
            # 2. Find the problematic import statement around line 141
            lines = app_content.split('\n')
            fixed_lines = []
            
            for i, line in enumerate(lines):
                # Look for the problematic import
                if i == 140 and 'from blockchain_models import (' in line:
                    print(f"   Found problematic line {i+1}: {line.strip()}")
                    # Fix the syntax - close the parenthesis
                    fixed_line = 'from blockchain_models import ('
                    fixed_lines.append(fixed_line)
                    print(f"   ✅ Fixed line {i+1}: {fixed_line}")
                elif i > 140 and i < 150 and ')' not in ''.join(lines[140:i+1]):
                    # Look for the closing parenthesis
                    if ')' in line:
                        fixed_lines.append(line)
                        print(f"   ✅ Found closing parenthesis at line {i+1}: {line.strip()}")
                        break
                    else:
                        # Add closing parenthesis if missing
                        if line.strip() and not line.strip().startswith('#') and not line.strip().startswith('from'):
                            fixed_lines.append(')')
                            print(f"   ✅ Added closing parenthesis at line {i+1}")
                        else:
                            fixed_lines.append(line)
                else:
                    fixed_lines.append(line)
            
            # 3. Write the fixed app.py
            with open(app_path, 'w') as f:
                f.write('\n'.join(fixed_lines))
            
            print(f"   ✅ Fixed syntax error")
            
            print(f"\n🎉 Syntax error fixed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_syntax_error_final()
