#!/usr/bin/env python3
"""
Remove passive_generated template reference
"""

import pymysql
import sys
import os

def remove_passive_generated_ref():
    """Remove passive_generated template reference"""
    
    print("🔧 Removing passive_generated Template Reference")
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
            
            print(f"📋 Removing passive_generated reference...")
            
            # 2. Remove or comment out the problematic line
            if "passive_generated.itc" in template_content:
                # Comment out the line instead of removing it
                fixed_template = template_content.replace(
                    '<span class="passive-span">🏆 {{ \'%.9f\' | format(passive_generated.itc) }} ITC</span>',
                    '<!-- <span class="passive-span">🏆 {{ \'%.9f\' | format(passive_generated.itc) }} ITC</span> -->'
                )
                
                with open(template_path, 'w') as f:
                    f.write(fixed_template)
                
                print(f"   ✅ Commented out passive_generated reference")
            
            print(f"\n🎉 passive_generated reference removed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/musicchainiThree")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    remove_passive_generated_ref()
