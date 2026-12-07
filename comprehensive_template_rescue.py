#!/usr/bin/env python3
"""
Comprehensive template rescue - fix all template issues
"""

import pymysql
import sys
import os
import re

def comprehensive_template_rescue():
    """Comprehensive template rescue - fix all template issues"""
    
    print("🔧 Comprehensive Template Rescue")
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
                            
                            # Fix 1: Extra closing parentheses in link_item calls
                            if 'link_item(' in template_content:
                                # Find all link_item patterns with extra parentheses
                                pattern = r'link_item\([^}]+)\)\)\s*\}\}'
                                matches = re.findall(pattern, template_content)
                                
                                for match in matches:
                                    if '))' in match:
                                        fixed_match = match.replace('))', ')')
                                        template_content = template_content.replace(match, fixed_match)
                                        fixes_in_template += 1
                                        print(f"   ✅ Fixed link_item extra ) in {template_file}")
                            
                            # Fix 2: Malformed href patterns
                            if "\') }}" in template_content:
                                # Fix malformed href with extra parenthesis
                                old_pattern = "\') }}"
                                new_pattern = "') }}"
                                template_content = template_content.replace(old_pattern, new_pattern)
                                fixes_in_template += 1
                                print(f"   ✅ Fixed malformed href in {template_file}")
                            
                            # Fix 3: Double closing braces
                            if "}} }}" in template_content:
                                template_content = template_content.replace("}} }}", " }}")
                                fixes_in_template += 1
                                print(f"   ✅ Fixed double closing braces in {template_file}")
                            
                            # Fix 4: Double opening braces
                            if "{{ {{" in template_content:
                                template_content = template_content.replace("{{ {{", "{{ ")
                                fixes_in_template += 1
                                print(f"   ✅ Fixed double opening braces in {template_file}")
                            
                            # Fix 5: Ensure proper template structure
                            if not template_content.strip().startswith('{% extends'):
                                # Check if it has proper base template
                                if '{% block content %}' in template_content and '{% extends' not in template_content:
                                    # Add extends at the beginning
                                    template_content = '{% extends "base.html" %}\n' + template_content
                                    fixes_in_template += 1
                                    print(f"   ✅ Added missing extends in {template_file}")
                            
                            # Write fixed template
                            if template_content != original_content:
                                with open(template_path, 'w') as f:
                                    f.write(template_content)
                                total_fixes += fixes_in_template
                                print(f"   📝 Applied {fixes_in_template} fixes to {template_file}")
                        
                        except Exception as e:
                            print(f"   ❌ Error fixing {template_file}: {e}")
            
            print(f"\n🎉 Comprehensive template rescue completed!")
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
    comprehensive_template_rescue()

if __name__ == "__main__":
    main()
