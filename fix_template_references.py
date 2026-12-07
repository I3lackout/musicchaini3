#!/usr/bin/env python3
"""
Fix remaining template blueprint references
"""

import pymysql
import sys
import os

def fix_template_references():
    """Fix remaining template blueprint references"""
    
    print("🔧 Fixing Remaining Template References")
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
            # 1. Read base.html template
            template_path = '/root/MusicChain-iThree/musicchaini3/templates/base.html'
            
            with open(template_path, 'r') as f:
                template_content = f.read()
            
            print(f"📋 Fixing remaining blueprint references in base.html...")
            
            # 2. Find and replace ALL blueprint references
            replacements = {
                "url_for('admin_security_bp.security_unread_count')": "'/api/security/unread-count'",
                "url_for('ix3_bp.ix3')": "'/ix3'",
                "url_for('frontpage_bp.frontpage')": "'/frontpage'",
                "url_for('library_bp.library')": "'/library'",
                "url_for('I3lockchain_view')": "'/I3lockchain'",
                "url_for('musicchainiThree')": "'/musicchainiThree'",
                "url_for('search_bp.search')": "'/search'",
                "url_for('notifications_bp.notifications')": "'/notifications'",
                "url_for('more_bp.more')": "'/more'",
                "url_for('aboutus_bp.aboutus')": "'/aboutus'",
                "url_for('blog_bp.blog')": "'/blog'",
                "url_for('copyright_bp.copyright')": "'/copyright'",
                "url_for('creators_bp.creators')": "'/creators'",
                "url_for('dapp_bp.dapp')": "'/dapp'",
                "url_for('development_bp.development')": "'/development'",
                "url_for('membership_bp.membership')": "'/membership'",
                "url_for('support_bp.support')": "'/support'",
                "url_for('backpage_bp.backpage')": "'/backpage'",
                "url_for('tac_bp.tac')": "'/tac'",
                "url_for('cookies_bp.cookies')": "'/cookies'",
                "url_for('dataprivacy_bp.dataprivacy')": "'/dataprivacy'",
                "url_for('faqs_bp.faqs')": "'/faqs'",
                "url_for('impressum_bp.impressum')": "'/impressum'",
                "url_for('likes_bp.likes')": "'/likes'",
                "url_for('insights_bp.insights')": "'/insights'",
                "url_for('whotofollow_bp.whotofollow')": "'/whotofollow'",
                "url_for('marketing_bp.marketing')": "'/marketing'",
                "url_for('whotocollaborate_bp.whotocollaborate')": "'/whotocollaborate'",
                "url_for('partnership_bp.partnership')": "'/partnership'",
                "url_for('indepth_bp.indepth')": "'/indepth'",
                "url_for('logout_bp.logout')": "'/logout'",
                "url_for('mccc_bp.mccc')": "'/mccc'",
                "url_for('attention_bp.attention')": "'/attention'",
                "url_for('charts_bp.charts')": "'/charts'",
            }
            
            fixed_template = template_content
            changes_made = 0
            
            for old_ref, new_ref in replacements.items():
                if old_ref in fixed_template:
                    fixed_template = fixed_template.replace(old_ref, new_ref)
                    changes_made += 1
                    print(f"   ✅ Fixed: {old_ref} -> {new_ref}")
            
            # 3. Write the fixed template
            with open(template_path, 'w') as f:
                f.write(fixed_template)
            
            print(f"   ✅ Fixed {changes_made} template references")
            
            # 4. Check other templates that might have blueprint references
            template_dir = '/root/MusicChain-iThree/musicchaini3/templates'
            
            print(f"\n📋 Checking other templates for blueprint references...")
            
            for filename in os.listdir(template_dir):
                if filename.endswith('.html') and filename != 'base.html':
                    file_path = os.path.join(template_dir, filename)
                    
                    with open(file_path, 'r') as f:
                        content = f.read()
                    
                    # Check for blueprint references
                    blueprint_refs = []
                    for old_ref in replacements.keys():
                        if old_ref in content:
                            blueprint_refs.append(old_ref)
                    
                    if blueprint_refs:
                        print(f"   📝 Found blueprint refs in {filename}:")
                        for ref in blueprint_refs:
                            print(f"      {ref}")
                        
                        # Fix this template too
                        fixed_content = content
                        for old_ref, new_ref in replacements.items():
                            if old_ref in fixed_content:
                                fixed_content = fixed_content.replace(old_ref, new_ref)
                        
                        with open(file_path, 'w') as f:
                            f.write(fixed_content)
                        
                        print(f"      ✅ Fixed {filename}")
            
            print(f"\n🎉 Template references fixed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_template_references()
