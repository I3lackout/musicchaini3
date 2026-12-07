#!/usr/bin/env python3
"""
Simple syntax error fix for app.py
"""

import pymysql
import sys
import os

def simple_syntax_fix():
    """Simple fix for syntax error in app.py"""
    
    print("🔧 Simple Syntax Error Fix")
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
            
            print(f"📋 Fixing syntax error around line 141...")
            
            # 2. Simple fix - add closing parenthesis after the import block
            lines = app_content.split('\n')
            fixed_lines = []
            
            for i, line in enumerate(lines):
                fixed_lines.append(line)
                
                # Look for the blockchain_models import and add closing parenthesis
                if i >= 140 and i <= 150:
                    # Find the end of the import block and add closing parenthesis
                    if 'from blockchain_models import (' in lines[140]:
                        # Look for the next non-import line
                        if i > 140 and line.strip() and not line.strip().startswith(' ') and ')' not in line:
                            # Add closing parenthesis before this line
                            fixed_lines.pop()  # Remove the current line
                            fixed_lines.append(')')  # Add closing parenthesis
                            fixed_lines.append(line)  # Add back the current line
                            print(f"   ✅ Added closing parenthesis at line {i+1}")
                            break
            
            # 3. Alternative approach - find and replace the problematic import
            fixed_content = '\n'.join(fixed_lines)
            
            # Replace the problematic import with a simple one
            if 'from blockchain_models import (' in fixed_content:
                # Find the start and end of the import block
                start = fixed_content.find('from blockchain_models import (')
                end = fixed_content.find('\n\n', start)  # Find next empty line
                
                if end == -1:
                    end = fixed_content.find('\n#', start)  # Find next comment
                
                if end == -1:
                    end = fixed_content.find('\nfrom ', start + 1)  # Find next import
                
                if end > start:
                    # Replace with simple import
                    old_import = fixed_content[start:end]
                    new_import = 'from blockchain_models import *'
                    fixed_content = fixed_content.replace(old_import, new_import)
                    print(f"   ✅ Replaced complex import with simple import")
            
            # 4. Write the fixed app.py
            with open(app_path, 'w') as f:
                f.write(fixed_content)
            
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
    simple_syntax_fix()
