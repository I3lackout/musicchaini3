#!/usr/bin/env python3
"""
Fix template syntax error in live_session.html
"""

import pymysql
import sys
import os

def fix_template_syntax_error():
    """Fix template syntax error in live_session.html"""
    
    print("🔧 Fix Template Syntax Error")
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
            # 1. Fix live_session.html syntax error
            template_path = '/root/MusicChain-iThree/musicchaini3/templates/live_session.html'
            
            if os.path.exists(template_path):
                with open(template_path, 'r') as f:
                    template_content = f.read()
                
                print("📋 Fixing template syntax error...")
                
                # Fix the specific syntax error
                original_line = '<a href="{{ \'/highest_valuable\') }}" id="Biography">'
                fixed_line = '<a href="/highest_valuable" id="Biography">'
                
                if original_line in template_content:
                    template_content = template_content.replace(original_line, fixed_line)
                    print(f"   ✅ Fixed syntax error in live_session.html")
                else:
                    # Look for similar syntax errors
                    import re
                    
                    # Find all malformed href patterns
                    malformed_pattern = r'href="\{\{ [\'"]([^\'"]+)[\'"]\)\}\}"'
                    matches = re.findall(malformed_pattern, template_content)
                    
                    for match in matches:
                        old_pattern = f'href="{{ \'{match}\' }}"'
                        new_pattern = f'href="/{match}"'
                        template_content = template_content.replace(old_pattern, new_pattern)
                        print(f"   ✅ Fixed malformed href: {match}")
                    
                    # Also check for other common syntax errors
                    syntax_errors = [
                        (r'\{\{ [\'"]([^\'"]+)[\'"]\)\}\}', r'/\1'),  # {{ '/path') }}" -> /path
                        (r'\{\{ ([^}]+)\}\}\}', r'{{ \1 }}'),     # Double closing braces
                        (r'\{\{\{ ([^}]+)', r'{{ \1'),          # Double opening braces
                        (r'([^}]+)\}\}\}', r'\1 }}'),          # Extra closing brace
                    ]
                    
                    for pattern, replacement in syntax_errors:
                        matches = re.findall(pattern, template_content)
                        if matches:
                            template_content = re.sub(pattern, replacement, template_content)
                            print(f"   ✅ Fixed syntax pattern: {pattern}")
                
                # Write fixed template
                with open(template_path, 'w') as f:
                    f.write(template_content)
                
                print("   ✅ Saved fixed template")
            else:
                print(f"   ❌ live_session.html not found")
            
            # 2. Check other templates for similar syntax errors
            print("\n📋 Checking other templates for syntax errors...")
            
            templates_dir = '/root/MusicChain-iThree/musicchaini3/templates'
            syntax_errors_found = []
            
            if os.path.exists(templates_dir):
                for template_file in os.listdir(templates_dir):
                    if template_file.endswith('.html') and template_file != 'live_session.html':
                        template_path = os.path.join(templates_dir, template_file)
                        
                        try:
                            with open(template_path, 'r') as f:
                                template_content = f.read()
                            
                            # Check for common syntax errors
                            if '\') }}"' in template_content:
                                syntax_errors_found.append((template_file, 'Malformed href with extra )'))
                            
                            if '{{ {{' in template_content:
                                syntax_errors_found.append((template_file, 'Double opening braces'))
                            
                            if '}} }}' in template_content:
                                syntax_errors_found.append((template_file, 'Double closing braces'))
                        
                        except Exception as e:
                            print(f"   ❌ Error checking {template_file}: {e}")
            
            if syntax_errors_found:
                print(f"   🔴 Syntax errors found in other templates:")
                for template_file, error_type in syntax_errors_found:
                    print(f"      {template_file}: {error_type}")
            else:
                print(f"   ✅ No syntax errors found in other templates")
            
            print(f"\n🎉 Template syntax error fix completed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test Live Session: http://152.53.122.73:5000/live-session/")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

def main():
    fix_template_syntax_error()

if __name__ == "__main__":
    main()
