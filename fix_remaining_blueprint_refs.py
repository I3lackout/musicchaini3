#!/usr/bin/env python3
"""
Fix all remaining blueprint references in templates
"""

import pymysql
import sys
import os
import re

def fix_remaining_blueprint_refs():
    """Fix all remaining blueprint references in templates"""
    
    print("🔧 Fixing All Remaining Blueprint References")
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
            # 1. Define all blueprint fixes
            blueprint_fixes = {
                'personalized': '/frontpage',
                'insights_diary': '/insights',
                'ix3_bp.musicchain_trade': '/musicchainiThree',
                'ix3_bp.ix3': '/ix3',
                'effectificienty.effectificienty': '/musicchainiThree',
                'on_chain': '/musicchainiThree',
                'musicchainitc': '/musicchainiThree',
                'I3lockchain_view': '/I3lockchain',
                'musicchainiThree': '/musicchainiThree',
                'admin_security_bp.security_unread_count': '/api/security/unread-count'
            }
            
            # 2. Fix all template files
            templates_dir = '/root/MusicChain-iThree/musicchaini3/templates'
            
            print(f"📋 Fixing blueprint references in all templates...")
            
            for filename in os.listdir(templates_dir):
                if filename.endswith('.html'):
                    template_file = os.path.join(templates_dir, filename)
                    
                    with open(template_file, 'r') as f:
                        content = f.read()
                    
                    # Check for blueprint references
                    found_refs = False
                    for blueprint_ref, replacement in blueprint_fixes.items():
                        if f"url_for('{blueprint_ref}')" in content:
                            content = content.replace(
                                f"url_for('{blueprint_ref}')",
                                f"'{replacement}'"
                            )
                            found_refs = True
                            print(f"   ✅ Fixed {blueprint_ref} in {filename}")
                    
                    if found_refs:
                        with open(template_file, 'w') as f:
                            f.write(content)
            
            # 3. Also check blueprint_files directory for templates
            blueprint_dir = '/root/MusicChain-iThree/musicchaini3/blueprint_files'
            
            if os.path.exists(blueprint_dir):
                for root, dirs, files in os.walk(blueprint_dir):
                    for filename in files:
                        if filename.endswith('.html'):
                            template_file = os.path.join(root, filename)
                            
                            with open(template_file, 'r') as f:
                                content = f.read()
                            
                            # Check for blueprint references
                            found_refs = False
                            for blueprint_ref, replacement in blueprint_fixes.items():
                                if f"url_for('{blueprint_ref}')" in content:
                                    content = content.replace(
                                        f"url_for('{blueprint_ref}')",
                                        f"'{replacement}'"
                                    )
                                    found_refs = True
                                    print(f"   ✅ Fixed {blueprint_ref} in blueprint_files/{filename}")
                            
                            if found_refs:
                                with open(template_file, 'w') as f:
                                    f.write(content)
            
            print(f"\n🎉 All remaining blueprint references fixed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_remaining_blueprint_refs()
