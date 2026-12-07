#!/usr/bin/env python3
"""
Fix index.html template syntax error
"""

import pymysql
import sys
import os

def fix_index_template():
    """Fix index.html template syntax error"""
    
    print("🔧 Fix Index Template Syntax Error")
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
                fixes_applied = 0
                
                # Fix the specific line 58 error
                error_line = '{{ link_item(counter, \'/highest_valuable\' if track else \'musicchain\')), "Single Track") }}'
                fixed_line = '{{ link_item(counter, \'/highest_valuable\' if track else \'musicchain\'), "Single Track") }}'
                
                if error_line in template_content:
                    template_content = template_content.replace(error_line, fixed_line)
                    fixes_applied += 1
                    print("   ✅ Fixed extra parenthesis in index.html line 58")
                
                # Also check for other similar patterns
                import re
                
                # Find any patterns with double closing parentheses
                double_paren_pattern = r'\{\{[^}]+\)\)\}\}'
                matches = re.findall(double_paren_pattern, template_content)
                
                for match in matches:
                    # Fix by removing extra closing parenthesis
                    fixed_match = match.replace('))', ')')
                    template_content = template_content.replace(match, fixed_match)
                    fixes_applied += 1
                    print("   ✅ Fixed double closing parenthesis in index.html")
                
                # Find any malformed link_item calls
                link_item_pattern = r'\{\{\s*link_item\([^}]+)\)\)\s*\}\}'
                matches = re.findall(link_item_pattern, template_content)
                
                for match in matches:
                    if '))' in match:
                        fixed_match = match.replace('))', ')')
                        template_content = template_content.replace(match, fixed_match)
                        fixes_applied += 1
                        print("   ✅ Fixed link_item double parenthesis in index.html")
                
                # Write fixed template
                if template_content != original_content:
                    with open(template_path, 'w') as f:
                        f.write(template_content)
                    print("   ✅ Saved fixed index.html")
                    print(f"   📝 Applied {fixes_applied} fixes")
                else:
                    print("   📍 No syntax errors found in index.html")
            else:
                print("   ❌ index.html not found")
            
            print(f"\n🎉 Index template syntax fix completed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test app: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

def main():
    fix_index_template()

if __name__ == "__main__":
    main()
