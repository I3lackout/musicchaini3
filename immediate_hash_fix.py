#!/usr/bin/env python3
"""
Immediate hash fix for all None hash issues
"""

import pymysql
import sys
import os

def immediate_hash_fix():
    """Immediate hash fix for all None hash issues"""
    
    print("🔧 Immediate Hash Fix")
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
            # 1. Read app.py and fix all None hash issues
            app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            
            with open(app_path, 'r') as f:
                app_content = f.read()
            
            print("📋 Fixing all None hash issues...")
            
            # 2. Fix all None hash assignments
            lines = app_content.split('\n')
            fixes_applied = 0
            
            for i, line in enumerate(lines):
                # Fix None hash assignments
                if '= None' in line and 'hash' in line.lower():
                    # Replace None with empty string or default
                    if 'previous_hash' in line:
                        fixed_line = line.replace('= None', '= ""')
                    elif 'current_hash' in line:
                        fixed_line = line.replace('= None', '= ""')
                    elif 'block_hash' in line:
                        fixed_line = line.replace('= None', '= ""')
                    elif 'transaction_hash' in line:
                        fixed_line = line.replace('= None', '= ""')
                    else:
                        # Generic fix for any hash None assignment
                        fixed_line = line.replace('= None', '= ""')
                    
                    lines[i] = fixed_line
                    fixes_applied += 1
                    print(f"   ✅ Fixed None hash on line {i+1}")
                
                # Fix hash concatenation issues
                if '+=' in line and 'hash' in line.lower() and 'None' not in line:
                    # This might be a hash concatenation issue
                    if 'hash +=' in line or 'hash += ' in line:
                        # Add proper hash joining
                        if 'hash +=' in line:
                            fixed_line = line.replace('hash +=', 'hash = str(hash) + str(')
                        elif 'hash += ' in line:
                            fixed_line = line.replace('hash += ', 'hash = str(hash) + str(')
                        
                        lines[i] = fixed_line
                        fixes_applied += 1
                        print(f"   ✅ Fixed hash concatenation on line {i+1}")
            
            # 3. Write the fixed app.py
            with open(app_path, 'w') as f:
                f.write('\n'.join(lines))
            
            print(f"   ✅ Applied {fixes_applied} hash fixes")
            
            print(f"\n🎉 Immediate hash fix completed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test app: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

def main():
    immediate_hash_fix()

if __name__ == "__main__":
    main()
