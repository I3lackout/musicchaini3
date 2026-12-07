#!/usr/bin/env python3
"""
Remove all passive_generated references
"""

import pymysql
import sys
import os

def remove_all_passive_refs():
    """Remove all passive_generated references"""
    
    print("🔧 Removing All passive_generated References")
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
            
            print(f"📋 Removing all passive_generated references...")
            
            # 2. Remove all lines with passive_generated
            lines = template_content.split('\n')
            fixed_lines = []
            
            for line in lines:
                # Skip any line with passive_generated
                if 'passive_generated.' in line:
                    print(f"   ✅ Removed line: {line.strip()}")
                    continue
                fixed_lines.append(line)
            
            # Write the fixed template
            with open(template_path, 'w') as f:
                f.write('\n'.join(fixed_lines))
            
            print(f"   ✅ Removed all passive_generated references")
            
            print(f"\n🎉 All passive_generated references removed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/musicchainiThree")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    remove_all_passive_refs()
