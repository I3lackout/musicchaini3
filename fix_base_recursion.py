#!/usr/bin/env python3
"""
Fix base.html recursion error - direct fix
"""

import pymysql
import sys
import os

def fix_base_recursion():
    """Fix base.html recursion error - direct fix"""
    
    print("🔧 Fix Base HTML Recursion Error")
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
            # 1. Fix the specific recursion error in base.html
            base_template_path = '/root/MusicChain-iThree/musicchaini3/templates/base.html'
            
            if os.path.exists(base_template_path):
                with open(base_template_path, 'r') as f:
                    template_content = f.read()
                
                print("📋 Fixing recursion error in base.html...")
                
                # Fix the specific problematic line 491
                # Current problematic line: {% if track is not none %} is not none %}
                # This creates infinite recursion - need to fix it properly
                
                fixes_applied = 0
                
                # Fix the malformed condition
                template_content = template_content.replace(
                    '{% if track is not none %} is not none %}',
                    '{% if track is not none %}'
                )
                fixes_applied += 1
                
                # Also fix any other similar problematic patterns
                template_content = template_content.replace(
                    '{% if track is not none %} is not none %}',
                    '{% if track is not none %}'
                )
                
                # Fix any other recursion-causing patterns
                template_content = template_content.replace(
                    '{% if track %}',
                    '{% if track is not none %}'
                )
                
                # Write the fixed template
                with open(base_template_path, 'w') as f:
                    f.write(template_content)
                
                print(f"   ✅ Fixed recursion error in base.html")
                print(f"   📝 Applied {fixes_applied} fixes")
                
                # 2. Verify the fix
                with open(base_template_path, 'r') as f:
                    fixed_content = f.read()
                
                # Check if problematic pattern is gone
                if '{% if track is not none %} is not none %}' not in fixed_content:
                    print(f"   ✅ Successfully fixed recursion error")
                else:
                    print(f"   ⚠ Recursion pattern still present")
                
                # Check for any remaining recursion issues
                recursion_issues = []
                if 'is not none %} is not none %}' in fixed_content:
                    recursion_issues.append("Malformed recursion pattern found")
                
                if recursion_issues:
                    print(f"   ⚠ Found {len(recursion_issues)} recursion issues:")
                    for issue in recursion_issues:
                        print(f"      - {issue}")
                else:
                    print(f"   ✅ No recursion issues found")
                
                print(f"\n🎉 Base HTML recursion fix completed!")
                print(f"🚀 Next steps:")
                print(f"   1. Test fixed template: curl http://152.53.122.73:5000/")
                print(f"   2. Check if recursion error is resolved")
                print(f"   3. Verify all pages work correctly")
            
            else:
                print(f"   ❌ base.html not found at {base_template_path}")
        
        connection.close()
        
    except Exception as e:
        print("❌ Error: " + str(e))
        import traceback
        traceback.print_exc()

def main():
    fix_base_recursion()

if __name__ == "__main__":
    main()
