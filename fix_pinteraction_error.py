#!/usr/bin/env python3
"""
Fix pinteraction error - musicchain_interaction type mismatch
"""

import pymysql
import sys
import re

def fix_pinteraction_error():
    """Fix the musicchain_interaction type error in pinteraction routes"""
    
    print("🔧 Fixing PInteraction Type Error")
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
            # 1. Check current musicchain_interaction column type
            cursor.execute("DESCRIBE musicchain")
            columns = cursor.fetchall()
            interaction_col = None
            for col in columns:
                if col['Field'] == 'musicchain_interaction':
                    interaction_col = col
                    break
            
            if interaction_col:
                print(f"📋 musicchain_interaction column:")
                print(f"   Type: {interaction_col['Type']}")
                print(f"   Default: {interaction_col['Default']}")
            
            # 2. Read the problematic lines in app.py
            with open('/root/MusicChain-iThree/musicchaini3/app.py', 'r') as f:
                content = f.read()
            
            # 3. Find and fix the problematic lines
            lines = content.split('\n')
            fixed_lines = []
            changes_made = 0
            
            for i, line in enumerate(lines):
                # Fix line 16676: musicchain.musicchain_interaction += float(INTERACTION_VALUE)
                if 'musicchain.musicchain_interaction +=' in line and 'INTERACTION_VALUE' in line:
                    # Convert to string addition
                    fixed_line = re.sub(
                        r'musicchain\.musicchain_interaction \+= float\(INTERACTION_VALUE\)',
                        'musicchain.musicchain_interaction = str(float(musicchain.musicchain_interaction or 0) + float(INTERACTION_VALUE))',
                        line
                    )
                    fixed_lines.append(fixed_line)
                    changes_made += 1
                    print(f"   Fixed line {i+1}: {fixed_line}")
                
                # Fix line 16964: musicchain.musicchain_interaction += float(INTERACTION_FUEL_COST)
                elif 'musicchain.musicchain_interaction +=' in line and 'INTERACTION_FUEL_COST' in line:
                    # Convert to string addition
                    fixed_line = re.sub(
                        r'musicchain\.musicchain_interaction \+= float\(INTERACTION_FUEL_COST\)',
                        'musicchain.musicchain_interaction = str(float(musicchain.musicchain_interaction or 0) + float(INTERACTION_FUEL_COST))',
                        line
                    )
                    fixed_lines.append(fixed_line)
                    changes_made += 1
                    print(f"   Fixed line {i+1}: {fixed_line}")
                
                # Fix initialization line 16669: musicchain_interaction=INTERACTION_VALUE
                elif 'musicchain_interaction=INTERACTION_VALUE' in line:
                    # Convert to string initialization
                    fixed_line = re.sub(
                        r'musicchain_interaction=INTERACTION_VALUE',
                        'musicchain_interaction=str(INTERACTION_VALUE)',
                        line
                    )
                    fixed_lines.append(fixed_line)
                    changes_made += 1
                    print(f"   Fixed line {i+1}: {fixed_line}")
                
                else:
                    fixed_lines.append(line)
            
            # 4. Write the fixed file
            if changes_made > 0:
                print(f"\n🔧 Writing {changes_made} fixes to app.py...")
                with open('/root/MusicChain-iThree/musicchaini3/app.py', 'w') as f:
                    f.write('\n'.join(fixed_lines))
                print("   ✅ app.py updated")
                
                # 5. Also fix the column type if needed
                if interaction_col and 'varchar' not in interaction_col['Type'].lower():
                    print(f"\n🔧 Fixing musicchain_interaction column type...")
                    cursor.execute("""
                        ALTER TABLE musicchain 
                        MODIFY COLUMN musicchain_interaction VARCHAR(50) DEFAULT '0.0'
                    """)
                    connection.commit()
                    print("   ✅ Column type fixed to VARCHAR(50)")
                
                print(f"\n🎉 PInteraction error fixed!")
                print(f"📊 Changes made: {changes_made}")
                print(f"🚀 Restart Flask app to apply fixes")
                print(f"   flask run --debug")
                
            else:
                print("\n✅ No PInteraction type errors found")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_pinteraction_error()
