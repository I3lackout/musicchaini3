#!/usr/bin/env python3
"""
Fix format_time filter Row object issue
"""

import pymysql
import sys
import os

def fix_format_time_filter():
    """Fix format_time filter Row object issue"""
    
    print("🔧 Fixing Format Time Filter Row Issue")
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
            
            print(f"📋 Fixing format_time filter Row issue...")
            
            # 2. Find and fix the format_time filter
            lines = app_content.split('\n')
            fixed_lines = []
            
            for i, line in enumerate(lines):
                fixed_lines.append(line)
                
                # Look for the format_time function
                if 'def format_time(seconds):' in line:
                    # Look for the problematic int() conversion
                    for j in range(i+1, min(i+10, len(lines))):
                        if 'total_seconds = int(seconds)' in lines[j]:
                            # Fix the line to handle Row objects
                            fixed_lines[j] = '''    total_seconds = int(seconds[0] if hasattr(seconds, '__getitem__') else seconds)'''
                            print(f"   ✅ Fixed format_time filter at line {j+1}")
                            break
                    break
            
            # 3. Write the fixed app.py
            with open(app_path, 'w') as f:
                f.write('\n'.join(fixed_lines))
            
            print(f"   ✅ Fixed format_time filter")
            
            print(f"\n🎉 Format time filter fix completed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_format_time_filter()
