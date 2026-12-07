#!/usr/bin/env python3
"""
Remove passive_generated line completely
"""

import pymysql
import sys
import os

def remove_passive_line():
    """Remove passive_generated line completely"""
    
    print("🔧 Removing passive_generated Line Completely")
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
            
            print(f"📋 Removing passive_generated line completely...")
            
            # 2. Remove the commented line completely
            if '<!-- <span class="passive-span">🏆' in template_content:
                # Remove the entire commented line
                lines = template_content.split('\n')
                fixed_lines = []
                
                for line in lines:
                    # Skip the problematic line
                    if '<!-- <span class="passive-span">🏆' in line:
                        print(f"   ✅ Removed passive_generated line")
                        continue
                    fixed_lines.append(line)
                
                # Write the fixed template
                with open(template_path, 'w') as f:
                    f.write('\n'.join(fixed_lines))
            
            print(f"\n🎉 passive_generated line removed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/musicchainiThree")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    remove_passive_line()
