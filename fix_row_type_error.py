#!/usr/bin/env python3
"""
Fix TypeError with Row objects
"""

import pymysql
import sys
import os

def fix_row_type_error():
    """Fix TypeError with Row objects"""
    
    print("🔧 Fixing Row Type Error")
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
            
            print(f"📋 Fixing Row type error in aggregate_daily_data...")
            
            # 2. Find and fix the problematic line
            lines = app_content.split('\n')
            fixed_lines = []
            
            for i, line in enumerate(lines):
                fixed_lines.append(line)
                
                # Look for the problematic float() conversion
                if 'playtime_total = float(track_playtime or 0.0) + float(ad_playtime or 0.0)' in line:
                    # Fix the line to handle Row objects
                    fixed_line = '''playtime_total = float(track_playtime[0] if track_playtime else 0.0) + float(ad_playtime[0] if ad_playtime else 0.0)'''
                    fixed_lines[-1] = fixed_line
                    print(f"   ✅ Fixed Row type error at line {i+1}")
                
                # Also look for similar patterns
                if 'float(' in line and 'or 0.0)' in line and 'track_playtime' in line:
                    # This might be another similar issue
                    if 'track_playtime or 0.0' in line:
                        fixed_line = line.replace('track_playtime or 0.0', 'track_playtime[0] if track_playtime else 0.0')
                        fixed_lines[-1] = fixed_line
                        print(f"   ✅ Fixed similar Row type error at line {i+1}")
                
                if 'float(' in line and 'or 0.0)' in line and 'ad_playtime' in line:
                    # This might be another similar issue
                    if 'ad_playtime or 0.0' in line:
                        fixed_line = line.replace('ad_playtime or 0.0', 'ad_playtime[0] if ad_playtime else 0.0')
                        fixed_lines[-1] = fixed_line
                        print(f"   ✅ Fixed similar Row type error at line {i+1}")
            
            # 3. Write the fixed app.py
            with open(app_path, 'w') as f:
                f.write('\n'.join(fixed_lines))
            
            print(f"   ✅ Fixed Row type error")
            
            print(f"\n🎉 Row type error fix completed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_row_type_error()
