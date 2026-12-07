#!/usr/bin/env python3
"""
Fix all remaining blueprint references in templates
"""

import pymysql
import sys
import os
import re

def fix_all_blueprint_refs():
    """Fix all remaining blueprint references in templates"""
    
    print("🔧 Fixing All Blueprint References")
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
            # 1. Fix base.html
            template_path = '/root/MusicChain-iThree/musicchaini3/templates/base.html'
            
            with open(template_path, 'r') as f:
                template_content = f.read()
            
            print(f"📋 Fixing all blueprint references in base.html...")
            
            # 2. Find all blueprint references
            blueprint_refs = re.findall(r"url_for\(['\"]([^'\"]+)\.['\"]", template_content)
            
            print(f"   Found blueprint references: {blueprint_refs}")
            
            # 3. Fix all blueprint references
            fixed_content = template_content
            
            # Common blueprint fixes
            fixes = {
                'effectificienty.effectificienty': '/musicchainiThree',
                'on_chain': '/musicchainiThree',
                'musicchainitc': '/musicchainiThree',
                'ix3_bp.ix3': '/ix3',
                'I3lockchain_view': '/I3lockchain',
                'musicchainiThree': '/musicchainiThree',
                'admin_security_bp.security_unread_count': '/api/security/unread-count'
            }
            
            for blueprint_ref, replacement in fixes.items():
                if blueprint_ref in fixed_content:
                    fixed_content = fixed_content.replace(
                        f"url_for('{blueprint_ref}')",
                        f"'{replacement}'"
                    )
                    print(f"   ✅ Fixed: {blueprint_ref} -> {replacement}")
            
            # 4. Write the fixed template
            with open(template_path, 'w') as f:
                f.write(fixed_content)
            
            print(f"   ✅ Fixed base.html")
            
            # 5. Check other templates
            templates_dir = '/root/MusicChain-iThree/musicchaini3/templates'
            
            for filename in os.listdir(templates_dir):
                if filename.endswith('.html') and filename != 'base.html':
                    template_file = os.path.join(templates_dir, filename)
                    
                    with open(template_file, 'r') as f:
                        content = f.read()
                    
                    # Check for blueprint references
                    found_refs = False
                    for blueprint_ref, replacement in fixes.items():
                        if blueprint_ref in content:
                            content = content.replace(
                                f"url_for('{blueprint_ref}')",
                                f"'{replacement}'"
                            )
                            found_refs = True
                    
                    if found_refs:
                        with open(template_file, 'w') as f:
                            f.write(content)
                        print(f"   ✅ Fixed: {filename}")
            
            print(f"\n🎉 All blueprint references fixed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_all_blueprint_refs()
