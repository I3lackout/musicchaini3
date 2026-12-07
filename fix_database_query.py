#!/usr/bin/env python3
"""
Fix database query issue with MultipleResultsFound
"""

import pymysql
import sys
import os

def fix_database_query():
    """Fix database query issue with MultipleResultsFound"""
    
    print("🔧 Fixing Database Query Issue")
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
            
            print(f"📋 Fixing database query in aggregate_daily_data...")
            
            # 2. Find and fix the problematic query
            lines = app_content.split('\n')
            fixed_lines = []
            
            for i, line in enumerate(lines):
                fixed_lines.append(line)
                
                # Look for the problematic scalar() call
                if ').scalar() or 0' in line:
                    # Replace scalar() with first() to handle multiple results
                    fixed_lines[-1] = line.replace(').scalar() or 0', ').first() or 0')
                    print(f"   ✅ Fixed scalar() to first() at line {i+1}")
                
                # Also look for .one() calls that might have the same issue
                if ').one()' in line and 'scalar' not in line:
                    fixed_lines[-1] = line.replace(').one()', ').first()')
                    print(f"   ✅ Fixed one() to first() at line {i+1}")
            
            # 3. Write the fixed app.py
            with open(app_path, 'w') as f:
                f.write('\n'.join(fixed_lines))
            
            print(f"   ✅ Fixed database query")
            
            print(f"\n🎉 Database query fix completed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_database_query()
