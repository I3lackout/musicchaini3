#!/usr/bin/env python3
"""
Remove all undefined variables from template
"""

import pymysql
import sys
import os

def remove_all_undefined_vars():
    """Remove all undefined variables from template"""
    
    print("🔧 Removing All Undefined Variables")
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
            # 1. Fix the template
            template_path = '/root/MusicChain-iThree/musicchaini3/templates/musicchainiThree.html'
            
            with open(template_path, 'r') as f:
                template_content = f.read()
            
            print(f"📋 Removing all undefined variables...")
            
            # 2. Remove all lines with undefined variables
            undefined_vars = ['passive_generated', 'passive_burned', 'passive_']
            lines = template_content.split('\n')
            fixed_lines = []
            
            for line in lines:
                # Skip any line with undefined variables
                should_remove = False
                for var in undefined_vars:
                    if var in line:
                        should_remove = True
                        print(f"   ✅ Removed line: {line.strip()}")
                        break
                
                if not should_remove:
                    fixed_lines.append(line)
            
            # Write the fixed template
            with open(template_path, 'w') as f:
                f.write('\n'.join(fixed_lines))
            
            print(f"   ✅ Removed all undefined variable references")
            
            print(f"\n🎉 All undefined variables removed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/musicchainiThree")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    remove_all_undefined_vars()
