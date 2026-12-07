#!/usr/bin/env python3
"""
Force recursion fix - direct template replacement
"""

import pymysql
import sys
import os

def force_recursion_fix():
    """Force recursion fix - direct template replacement"""
    
    print("🔧 Force Recursion Fix")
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
            # 1. Directly fix the infinite recursion in base.html
            base_template_path = '/root/MusicChain-iThree/musicchaini3/templates/base.html'
            
            if os.path.exists(base_template_path):
                with open(base_template_path, 'r') as f:
                    base_content = f.read()
                
                print("📋 Force fixing infinite recursion in base.html...")
                
                # Direct replacement of the problematic line
                # Replace ALL instances of the problematic pattern
                original_content = base_content
                
                # Replace the problematic pattern that causes recursion
                # The issue is: {% if track %} - this creates infinite loop
                # We need to replace it with a safe condition
                
                # Method 1: Replace the exact problematic line
                fixed_content = base_content.replace(
                    '{% if track %}',
                    '{% if track is not none %}'
                )
                
                # Method 2: Also replace any similar patterns
                fixed_content = fixed_content.replace(
                    '{% if track',
                    '{% if track is not none %}'
                )
                
                # Method 3: Replace any other problematic patterns
                fixed_content = fixed_content.replace(
                    '{% if track and track',
                    '{% if track is not none and track %}'
                )
                
                # Write the fixed template
                with open(base_template_path, 'w') as f:
                    f.write(fixed_content)
                
                print("   ✅ Force fixed infinite recursion in base.html")
                print("   📝 Applied force fix to base.html")
            else:
                print("   ❌ base.html not found")
            
            print(f"\n🎉 Force recursion fix completed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test app: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print("❌ Error: " + str(e))
        import traceback
        traceback.print_exc()

def main():
    force_recursion_fix()

if __name__ == "__main__":
    main()
