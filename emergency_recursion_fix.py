#!/usr/bin/env python3
"""
Emergency recursion fix - fix infinite template recursion
"""

import pymysql
import sys
import os

def emergency_recursion_fix():
    """Emergency recursion fix - fix infinite template recursion"""
    
    print("🔧 Emergency Recursion Fix")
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
            # 1. Fix the infinite recursion in base.html
            base_template_path = '/root/MusicChain-iThree/musicchaini3/templates/base.html'
            
            if os.path.exists(base_template_path):
                with open(base_template_path, 'r') as f:
                    base_content = f.read()
                
                print("📋 Fixing infinite recursion in base.html...")
                
                original_content = base_content
                fixes_applied = 0
                
                # Fix the infinite recursion problem
                # The issue is line 491: {% if track %} - this creates infinite loop
                # We need to replace this with a safe condition
                
                # Find the problematic line
                lines = base_content.split('\n')
                
                for i, line in enumerate(lines):
                    if '{% if track %}' in line and i >= 490 and i <= 492:
                        print(f"   📍 Found recursion line {i+1}: {line.strip()}")
                        
                        # Replace with safe condition that won't cause recursion
                        # Instead of checking if track exists, check if track is not None
                        safe_line = line.replace('{% if track %}', '{% if track is not none %}')
                        lines[i] = safe_line
                        fixes_applied += 1
                        print(f"   ✅ Fixed recursion on line {i+1}")
                
                # Also check for any other problematic patterns
                for i, line in enumerate(lines):
                    # Look for other potential recursion issues
                    if '{% if ' in line and 'track' in line and line.count('{% if') > 1:
                        # This might be nested or problematic
                        if 'track %}' in line:
                            safe_line = line.replace('track %}', 'track is not none')
                            lines[i] = safe_line
                            fixes_applied += 1
                            print(f"   ✅ Fixed track variable on line {i+1}")
                
                # Write the fixed base template
                fixed_base_content = '\n'.join(lines)
                
                if fixed_base_content != original_content:
                    with open(base_template_path, 'w') as f:
                        f.write(fixed_base_content)
                    print(f"   📝 Applied {fixes_applied} fixes to base.html")
                else:
                    print("   📍 No changes needed to base.html")
            else:
                print("   ❌ base.html not found")
            
            print(f"\n🎉 Emergency recursion fix completed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test app: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print("❌ Error: " + str(e))
        import traceback
        traceback.print_exc()

def main():
    emergency_recursion_fix()

if __name__ == "__main__":
    main()
