#!/usr/bin/env python3
"""
Fix syntax error in app.py line 1
"""

import pymysql
import sys

def fix_app_syntax():
    """Fix the syntax error in app.py"""
    
    print("🔧 Fixing App Syntax Error")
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
            # 1. Read the problematic app.py
            with open('/root/MusicChain-iThree/musicchaini3/app.py', 'r') as f:
                content = f.read()
            
            print(f"📋 Current app.py first 5 lines:")
            lines = content.split('\n')
            for i, line in enumerate(lines[:5]):
                print(f"   Line {i+1}: {repr(line)}")
            
            # 2. Fix the syntax error - remove the problematic line 1
            if lines and lines[0].strip().startswith('"mccc"'):
                print(f"\n🔧 Removing problematic line 1...")
                fixed_lines = lines[1:]  # Remove first line
                fixed_content = '\n'.join(fixed_lines)
                
                # 3. Write the fixed file
                with open('/root/MusicChain-iThree/musicchaini3/app.py', 'w') as f:
                    f.write(fixed_content)
                
                print(f"   ✅ app.py fixed - removed problematic line 1")
                print(f"   ✅ New first line: {repr(fixed_lines[0])}")
                
            else:
                print(f"\n✅ No syntax error found in line 1")
                return
            
            print(f"\n🎉 App syntax error fixed!")
            print(f"🚀 Restart Flask app to apply fixes")
            print(f"   flask run --debug")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_app_syntax()
