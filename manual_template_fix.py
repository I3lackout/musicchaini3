#!/usr/bin/env python3
"""
Manual template fix - direct file edit
"""

import pymysql
import sys
import os

def manual_template_fix():
    """Manual template fix - direct file edit"""
    
    print("🔧 Manual Template Fix - Direct Edit")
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
            # 1. Read index.html line by line
            template_path = '/root/MusicChain-iThree/musicchaini3/templates/index.html'
            
            if os.path.exists(template_path):
                with open(template_path, 'r') as f:
                    lines = f.readlines()
                
                print("📋 Manually fixing index.html line 58...")
                
                # Fix line 58 specifically (0-indexed, so line 57)
                for i, line in enumerate(lines):
                    if i == 57:  # Line 58 (0-indexed)
                        print("   📍 Found line 58: " + line.strip())
                        # Fix the extra parenthesis
                        if ")), " in line:
                            fixed_line = line.replace(")), ", "), ")
                            lines[i] = fixed_line
                            print("   ✅ Fixed to: " + fixed_line.strip())
                        break
                
                # Write back the fixed file
                with open(template_path, 'w') as f:
                    f.writelines(lines)
                
                print("   ✅ Saved fixed index.html")
            else:
                print("   ❌ index.html not found")
            
            print(f"\n🎉 Manual template fix completed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test app: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print("❌ Error: " + str(e))
        import traceback
        traceback.print_exc()

def main():
    manual_template_fix()

if __name__ == "__main__":
    main()
