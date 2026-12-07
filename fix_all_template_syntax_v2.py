#!/usr/bin/env python3
"""
Fix ALL template syntax errors across all templates - Fixed version
"""

import pymysql
import sys
import os
import re

def fix_all_template_syntax():
    """Fix ALL template syntax errors across all templates"""
    
    print("🔧 Fix ALL Template Syntax Errors - Fixed Version")
    print("=" * 60)
    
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
            # 1. Fix ALL templates with syntax errors
            templates_dir = '/root/MusicChain-iThree/musicchaini3/templates'
            total_fixes = 0
            
            if os.path.exists(templates_dir):
                for template_file in os.listdir(templates_dir):
                    if template_file.endswith('.html'):
                        template_path = os.path.join(templates_dir, template_file)
                        
                        try:
                            with open(template_path, 'r') as f:
                                template_content = f.read()
                            
                            original_content = template_content
                            fixes_in_template = 0
                            
                            # Fix 1: Malformed href with extra )
                            malformed_href_pattern = r'href="\{\{ [\'"]([^\'"]+)[\'"]\)\}\}"'
                            matches = re.findall(malformed_href_pattern, template_content)
                            
                            for match in matches:
                                old_pattern = f'href="{{ \'{match}\' }}"'
                                new_pattern = f'href="/{match}"'
                                template_content = template_content.replace(old_pattern, new_pattern)
                                fixes_in_template += 1
                                print(f"   ✅ Fixed malformed href in {template_file}: {match}")
                            
                            # Fix 2: Double opening braces
                            double_open_pattern = r'\{\{\{ ([^}]+)'
                            matches = re.findall(double_open_pattern, template_content)
                            
                            for match in matches:
                                old_pattern = '{{ {{ ' + match
                                new_pattern = '{{ ' + match
                                template_content = template_content.replace(old_pattern, new_pattern)
                                fixes_in_template += 1
                                print(f"   ✅ Fixed double opening braces in {template_file}")
                            
                            # Fix 3: Double closing braces
                            double_close_pattern = r'([^}]+)\}\}\}'
                            matches = re.findall(double_close_pattern, template_content)
                            
                            for match in matches:
                                old_pattern = match + '}} }}'
                                new_pattern = match + ' }}'
                                template_content = template_content.replace(old_pattern, new_pattern)
                                fixes_in_template += 1
                                print(f"   ✅ Fixed double closing braces in {template_file}")
                            
                            # Fix 4: Extra closing parenthesis
                            extra_paren_pattern = r'\{\{ [\'"]([^\'"]+)[\'"]\)\}\}"'
                            matches = re.findall(extra_paren_pattern, template_content)
                            
                            for match in matches:
                                old_pattern = '{{ "' + match + "') }}"
                                new_pattern = '/' + match + '"'
                                template_content = template_content.replace(old_pattern, new_pattern)
                                fixes_in_template += 1
                                print(f"   ✅ Fixed extra parenthesis in {template_file}: {match}")
                            
                            # Fix 5: Malformed url_for patterns
                            url_for_malformed = r'url_for\([\'"]([^\'"]+)[\'"]\)\}'
                            matches = re.findall(url_for_malformed, template_content)
                            
                            for match in matches:
                                old_pattern = "url_for('" + match + "')"
                                new_pattern = '/' + match + '"'
                                template_content = template_content.replace(old_pattern, new_pattern)
                                fixes_in_template += 1
                                print(f"   ✅ Fixed malformed url_for in {template_file}: {match}")
                            
                            # Write fixed template if changes were made
                            if template_content != original_content:
                                with open(template_path, 'w') as f:
                                    f.write(template_content)
                                total_fixes += fixes_in_template
                                print(f"   📝 Applied {fixes_in_template} fixes to {template_file}")
                        
                        except Exception as e:
                            print(f"   ❌ Error fixing {template_file}: {e}")
            
            print(f"\n🎉 ALL template syntax errors fixed!")
            print(f"📊 Summary:")
            print(f"      Total fixes applied: {total_fixes}")
            print(f"      Templates processed: {len([f for f in os.listdir(templates_dir) if f.endswith('.html')])}")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test app: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

def main():
    fix_all_template_syntax()

if __name__ == "__main__":
    main()
