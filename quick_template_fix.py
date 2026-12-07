#!/usr/bin/env python3
"""
Quick template syntax fix - simple and working
"""

import pymysql
import sys
import os

def quick_template_fix():
    """Quick template syntax fix - simple and working"""
    
    print("🔧 Quick Template Syntax Fix")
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
            # 1. Fix index.html specific error
            template_path = '/root/MusicChain-iThree/musicchaini3/templates/index.html'
            
            if os.path.exists(template_path):
                with open(template_path, 'r') as f:
                    template_content = f.read()
                
                print("📋 Fixing index.html syntax error...")
                
                original_content = template_content
                
                # Fix the specific line 58 error - simple string replacement
                error_pattern = "link_item(counter, '/highest_valuable' if track else 'musicchain'))"
                fixed_pattern = "link_item(counter, '/highest_valuable' if track else 'musicchain')"
                
                if error_pattern in template_content:
                    template_content = template_content.replace(error_pattern, fixed_pattern)
                    print("   ✅ Fixed extra parenthesis in index.html")
                
                # Also fix any other double closing parentheses
                if ")), " in template_content:
                    template_content = template_content.replace(")), ", "), ")
                    print("   ✅ Fixed other double parentheses")
                
                # Write fixed template
                if template_content != original_content:
                    with open(template_path, 'w') as f:
                        f.write(template_content)
                    print("   ✅ Saved fixed index.html")
                else:
                    print("   📍 No changes needed")
            else:
                print("   ❌ index.html not found")
            
            print(f"\n🎉 Quick template fix completed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test app: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print("❌ Error: " + str(e))
        import traceback
        traceback.print_exc()

def main():
    quick_template_fix()

if __name__ == "__main__":
    main()
