#!/usr/bin/env python3
"""
Fix musicchainiThree route TypeError with NoneType handling
"""

import pymysql
import sys
import re

def fix_musicchainiThree_route():
    """Fix the NoneType error in musicchainiThree route"""
    
    print("🔧 Fixing MusicChainiThree Route TypeError")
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
            # 1. Read the problematic lines in app.py
            with open('/root/MusicChain-iThree/musicchaini3/app.py', 'r') as f:
                content = f.read()
            
            # 2. Find and fix the problematic lines
            lines = content.split('\n')
            fixed_lines = []
            changes_made = 0
            
            for i, line in enumerate(lines):
                # Fix line 27963: passive_generated["mccc"] - passive_burned["mccc"]
                if 'passive_generated["mccc"] - passive_burned["mccc"]' in line:
                    # Add None checks for getattr results
                    fixed_line = re.sub(
                        r'passive_generated\["mccc"\] - passive_burned\["mccc"\]',
                        'float(passive_generated.get("mccc", 0) or 0) - float(passive_burned.get("mccc", 0) or 0)',
                        line
                    )
                    fixed_lines.append(fixed_line)
                    changes_made += 1
                    print(f"   Fixed line {i+1}: mccc calculation")
                
                # Fix line 27964: passive_generated["fuel"] - passive_burned["fuel"]
                elif 'passive_generated["fuel"] - passive_burned["fuel"]' in line:
                    fixed_line = re.sub(
                        r'passive_generated\["fuel"\] - passive_burned\["fuel"\]',
                        'float(passive_generated.get("fuel", 0) or 0) - float(passive_burned.get("fuel", 0) or 0)',
                        line
                    )
                    fixed_lines.append(fixed_line)
                    changes_made += 1
                    print(f"   Fixed line {i+1}: fuel calculation")
                
                # Fix line 27965: passive_generated["gas"] - passive_burned["gas"]
                elif 'passive_generated["gas"] - passive_burned["gas"]' in line:
                    fixed_line = re.sub(
                        r'passive_generated\["gas"\] - passive_burned\["gas"\]',
                        'float(passive_generated.get("gas", 0) or 0) - float(passive_burned.get("gas", 0) or 0)',
                        line
                    )
                    fixed_lines.append(fixed_line)
                    changes_made += 1
                    print(f"   Fixed line {i+1}: gas calculation")
            
            # 3. Write the fixed file
            if changes_made > 0:
                print(f"\n🔧 Writing {changes_made} fixes to app.py...")
                with open('/root/MusicChain-iThree/musicchaini3/app.py', 'w') as f:
                    f.write('\n'.join(fixed_lines))
                print("   ✅ app.py updated")
                
                print(f"\n🎉 MusicChainiThree route error fixed!")
                print(f"📊 Changes made: {changes_made}")
                print(f"🚀 Restart Flask app to apply fixes")
                print(f"   flask run --debug")
                
            else:
                print("\n✅ No MusicChainiThree route type errors found")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_musicchainiThree_route()
