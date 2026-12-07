#!/usr/bin/env python3
"""
Fix user.html template syntax error
"""

import pymysql
import sys
import os
import re

def fix_user_template_syntax():
    """Fix user.html template syntax error"""
    
    print("🔧 Fix User Template Syntax Error")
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
            # 1. Fix specific template syntax error in user.html
            user_template_path = '/root/MusicChain-iThree/musicchaini3/templates/user.html'
            
            if os.path.exists(user_template_path):
                with open(user_template_path, 'r') as f:
                    template_content = f.read()
                
                print("📋 Fixing template syntax error in user.html...")
                
                # Fix specific problematic line 480
                # Original: <a href="{{ '/highest_valuable') }}" class="p-c-red">
                # Fixed:   <a href="/highest_valuable" class="p-c-red">
                
                fixes_applied = 0
                
                # Fix malformed href pattern
                template_content = template_content.replace(
                    "{{ '/highest_valuable') }}",
                    "/highest_valuable"
                )
                fixes_applied += 1
                
                # Also fix any similar patterns with extra closing parentheses
                template_content = re.sub(
                    r'\{\{\s*\'([^\']+)\'\s*\)\s*\}\}',
                    r'\1',
                    template_content
                )
                
                # Fix any other malformed href patterns
                template_content = re.sub(
                    r'<a\s+href=\{\{\s*\'([^\']+)\'\s*\)\s*\}\}',
                    r'<a href="\1"',
                    template_content
                )
                
                # Write fixed template
                with open(user_template_path, 'w') as f:
                    f.write(template_content)
                
                print(f"   ✅ Fixed template syntax error in user.html")
                print(f"   📝 Applied {fixes_applied} syntax fixes")
                
                # 2. Verify fix
                with open(user_template_path, 'r') as f:
                    fixed_content = f.read()
                
                # Check if problematic pattern is gone
                if "{{ '/highest_valuable') }}" not in fixed_content:
                    print(f"   ✅ Successfully fixed syntax error")
                else:
                    print(f"   ⚠ Syntax error still present")
                
                # Check for any remaining syntax issues
                syntax_issues = []
                if '}}' in fixed_content and '{{' in fixed_content:
                    # Count unmatched braces
                    open_count = fixed_content.count('{{')
                    close_count = fixed_content.count('}}')
                    if open_count != close_count:
                        syntax_issues.append(f"Unmatched braces: {open_count} open, {close_count} close")
                
                if syntax_issues:
                    print(f"   ⚠ Found {len(syntax_issues)} remaining syntax issues:")
                    for issue in syntax_issues:
                        print(f"      - {issue}")
                else:
                    print(f"   ✅ No syntax issues found")
                
                print(f"\n🎉 User template syntax fix completed!")
                print(f"🚀 Next steps:")
                print(f"   1. Test fixed template: curl http://152.53.122.73:5000/user/I3LACKOUT")
                print(f"   2. Check if syntax error is resolved")
                print(f"   3. Verify all user pages work correctly")
            
            else:
                print(f"   ❌ user.html not found at {user_template_path}")
        
        connection.close()
        
    except Exception as e:
        print("❌ Error: " + str(e))
        import traceback
        traceback.print_exc()

def main():
    fix_user_template_syntax()

if __name__ == "__main__":
    main()
