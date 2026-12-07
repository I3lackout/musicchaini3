#!/usr/bin/env python3
"""
Fix personalized route reference
"""

import pymysql
import sys
import os

def fix_personalized_route():
    """Fix personalized route reference"""
    
    print("🔧 Fixing Personalized Route Reference")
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
            template_path = '/root/MusicChain-iThree/musicchaini3/templates/feed.html'
            
            with open(template_path, 'r') as f:
                template_content = f.read()
            
            print(f"📋 Fixing personalized route reference...")
            
            # 2. Fix the personalized reference
            if "url_for('personalized')" in template_content:
                # Replace with frontpage since personalized doesn't exist
                fixed_template = template_content.replace(
                    "url_for('personalized')",
                    "'/frontpage'"
                )
                
                with open(template_path, 'w') as f:
                    f.write(fixed_template)
                
                print(f"   ✅ Fixed personalized route reference")
            
            print(f"\n🎉 Personalized route fix completed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_personalized_route()
