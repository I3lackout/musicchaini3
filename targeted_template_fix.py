#!/usr/bin/env python3
"""
Targeted template fix - fix specific library.html error
"""

import pymysql
import sys
import os

def targeted_template_fix():
    """Targeted template fix - fix specific library.html error"""
    
    print("🔧 Targeted Template Fix")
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
            # 1. Fix library.html specific error
            template_path = '/root/MusicChain-iThree/musicchaini3/templates/library.html'
            
            if os.path.exists(template_path):
                with open(template_path, 'r') as f:
                    template_content = f.read()
                
                print("📋 Fixing library.html syntax error...")
                
                original_content = template_content
                
                # Fix the specific line 37 error
                error_line = '<a href="{{ \'/highest_valuable\'|replace(\' \', \'+\')) }}" id="Biography">'
                fixed_line = '<a href="/highest_valuable" id="Biography">'
                
                if error_line in template_content:
                    template_content = template_content.replace(error_line, fixed_line)
                    print("   ✅ Fixed library.html line 37 syntax error")
                
                # Also fix any similar patterns
                if "\') }}" in template_content:
                    template_content = template_content.replace("\') }}", "'}}")
                    print("   ✅ Fixed other malformed patterns in library.html")
                
                # Write fixed template
                if template_content != original_content:
                    with open(template_path, 'w') as f:
                        f.write(template_content)
                    print("   ✅ Saved fixed library.html")
                else:
                    print("   📍 No changes needed")
            else:
                print("   ❌ library.html not found")
            
            print(f"\n🎉 Targeted template fix completed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test app: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print("❌ Error: " + str(e))
        import traceback
        traceback.print_exc()

def main():
    targeted_template_fix()

if __name__ == "__main__":
    main()
