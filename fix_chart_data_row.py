#!/usr/bin/env python3
"""
Fix Row object issue in get_chart_data
"""

import pymysql
import sys
import os

def fix_chart_data_row():
    """Fix Row object issue in get_chart_data"""
    
    print("🔧 Fixing Row Object Issue in Chart Data")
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
            
            print(f"📋 Fixing Row object issue in get_chart_data...")
            
            # 2. Fix the round() issue with Row objects
            if 'round(playtime, 6)' in app_content:
                fixed_content = app_content.replace(
                    'round(playtime, 6)',
                    'round(playtime[0] if hasattr(playtime, \'__getitem__\') else playtime, 6)'
                )
                
                with open(app_path, 'w') as f:
                    f.write(fixed_content)
                
                print(f"   ✅ Fixed round() Row object issue")
            
            # 3. Look for other similar round() issues with potential Row objects
            lines = app_content.split('\n')
            fixed_lines = []
            
            for i, line in enumerate(lines):
                fixed_lines.append(line)
                
                # Look for other round() calls that might have Row objects
                if 'round(' in line and 'playtime' in line and 'round(playtime[0]' not in line:
                    # This might be another similar issue
                    if 'round(' in line and ')' in line:
                        # Simple fix - extract the variable name and fix it
                        import re
                        match = re.search(r'round\(([^,]+),', line)
                        if match:
                            var_name = match.group(1).strip()
                            if 'playtime' in var_name:
                                fixed_line = line.replace(
                                    f'round({var_name},',
                                    f'round({var_name}[0] if hasattr({var_name}, \'__getitem__\') else {var_name},'
                                )
                                fixed_lines[-1] = fixed_line
                                print(f"   ✅ Fixed additional round() issue at line {i+1}")
            
            # 4. Write the fixed app.py
            with open(app_path, 'w') as f:
                f.write('\n'.join(fixed_lines))
            
            print(f"   ✅ Fixed all Row object issues in chart data")
            
            print(f"\n🎉 Chart data Row object fix completed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_chart_data_row()
