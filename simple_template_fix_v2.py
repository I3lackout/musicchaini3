#!/usr/bin/env python3
"""
Simple template syntax fix - no f-strings - fixed version
"""

import pymysql
import sys
import os

def simple_template_fix():
    """Simple template syntax fix - no f-strings"""
    
    print("🔧 Simple Template Syntax Fix - Fixed Version")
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
                            
                            # Fix the main malformed href pattern
                            if "\') }}" in template_content:
                                # Replace all instances of the malformed pattern
                                import re
                                pattern = r'href="\{\{ [\'"]([^\'"]+)[\'"]\)\}\}"'
                                matches = re.findall(pattern, template_content)
                                
                                for match in matches:
                                    old_text = 'href="{{ \'' + match + "') }}"'
                                    new_text = 'href="/' + match + '"'
                                    template_content = template_content.replace(old_text, new_text)
                                    fixes_in_template += 1
                                    print("   ✅ Fixed malformed href in " + template_file + ": " + match)
                            
                            # Fix double opening braces
                            if "{{ {{" in template_content:
                                template_content = template_content.replace("{{ {{", "{{ ")
                                fixes_in_template += 1
                                print("   ✅ Fixed double opening braces in " + template_file)
                            
                            # Fix double closing braces
                            if "}} }}" in template_content:
                                template_content = template_content.replace("}} }}", " }}")
                                fixes_in_template += 1
                                print("   ✅ Fixed double closing braces in " + template_file)
                            
                            # Write fixed template if changes were made
                            if template_content != original_content:
                                with open(template_path, 'w') as f:
                                    f.write(template_content)
                                total_fixes += fixes_in_template
                                print("   📝 Applied " + str(fixes_in_template) + " fixes to " + template_file)
                        
                        except Exception as e:
                            print("   ❌ Error fixing " + template_file + ": " + str(e))
            
            print("\n🎉 Template syntax fix completed!")
            print("📊 Summary:")
            print("      Total fixes applied: " + str(total_fixes))
            print("🚀 Restart Flask app to apply fixes:")
            print("   flask run --debug")
            print("🌐 Test app: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print("❌ Error: " + str(e))
        import traceback
        traceback.print_exc()

def main():
    simple_template_fix()

if __name__ == "__main__":
    main()
