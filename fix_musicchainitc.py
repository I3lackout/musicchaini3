#!/usr/bin/env python3
"""
Fix musicchainitc endpoint reference
"""

import pymysql
import sys
import os

def fix_musicchainitc():
    """Fix musicchainitc endpoint reference"""
    
    print("🔧 Fixing musicchainitc Endpoint Reference")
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
            # 1. Fix the template reference
            template_path = '/root/MusicChain-iThree/musicchaini3/templates/base.html'
            
            with open(template_path, 'r') as f:
                template_content = f.read()
            
            print(f"📋 Fixing musicchainitc template reference...")
            
            # 2. Fix the musicchainitc reference
            if "url_for('musicchainitc')" in template_content:
                # Replace with direct URL
                fixed_template = template_content.replace(
                    "url_for('musicchainitc')",
                    "'/musicchainiThree'"
                )
                
                with open(template_path, 'w') as f:
                    f.write(fixed_template)
                
                print(f"   ✅ Fixed musicchainitc template reference")
            
            print(f"\n🎉 musicchainitc fix completed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_musicchainitc()
