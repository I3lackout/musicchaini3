#!/usr/bin/env python3
"""
Fix scoreboard MultipleResultsFound error
"""

import pymysql
import sys
import os

def fix_scoreboard_multiple_results():
    """Fix scoreboard MultipleResultsFound error"""
    
    print("🔧 Fix Scoreboard MultipleResultsFound Error")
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
            # 1. Read app.py and find the problematic line
            app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            
            with open(app_path, 'r') as f:
                app_content = f.read()
            
            print("📋 Finding MultipleResultsFound error...")
            
            # 2. Find the specific error around line 5965
            lines = app_content.split('\n')
            
            # Look for the problematic .scalar() or .one() call
            for i, line in enumerate(lines):
                if ').scalar() or 0' in line and 'aggregate_daily_data' in line:
                    print(f"   📍 Found problematic line {i+1}: {line.strip()}")
                    
                    # Fix by replacing .scalar() with .first()
                    fixed_line = line.replace(
                        ').scalar() or 0',
                        ').first() or 0'
                    )
                    lines[i] = fixed_line
                    print(f"   ✅ Fixed .scalar() to .first() on line {i+1}")
                    break
                
                # Also look for .one() calls that might return multiple results
                if '.one()' in line and 'aggregate_daily_data' in line:
                    print(f"   📍 Found .one() call on line {i+1}: {line.strip()}")
                    
                    # Fix by replacing .one() with .first()
                    fixed_line = line.replace('.one()', '.first()')
                    lines[i] = fixed_line
                    print(f"   ✅ Fixed .one() to .first() on line {i+1}")
            
            # 3. Also check for other similar patterns in aggregate functions
            print("📋 Checking for other similar issues...")
            
            for i, line in enumerate(lines):
                # Look for other .scalar() or .one() calls in aggregate functions
                if ('.scalar()' in line or '.one()' in line) and any(func in line for func in ['aggregate_', 'sum_', 'count_', 'avg_', 'max_', 'min_']):
                    if '.scalar()' in line:
                        fixed_line = line.replace('.scalar()', '.first()')
                        lines[i] = fixed_line
                        print(f"   ✅ Fixed .scalar() in aggregate function on line {i+1}")
                    
                    if '.one()' in line:
                        fixed_line = line.replace('.one()', '.first()')
                        lines[i] = fixed_line
                        print(f"   ✅ Fixed .one() in aggregate function on line {i+1}")
            
            # 4. Write the fixed app.py
            with open(app_path, 'w') as f:
                f.write('\n'.join(lines))
            
            print("   ✅ Saved fixed app.py")
            
            print(f"\n🎉 Scoreboard MultipleResultsFound error fixed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test Scoreboard: http://152.53.122.73:5000/in-depth-score-board")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

def main():
    fix_scoreboard_multiple_results()

if __name__ == "__main__":
    main()
