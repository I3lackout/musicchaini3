#!/usr/bin/env python3
"""
Fix missing imports after blueprint removal
"""

import pymysql
import sys
import os

def fix_missing_imports():
    """Fix missing imports after blueprint removal"""
    
    print("🔧 Fixing Missing Imports")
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
            # 1. Read app.py
            app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            
            with open(app_path, 'r') as f:
                app_content = f.read()
            
            print(f"📋 Adding missing imports...")
            
            # 2. Find where to add imports (after existing imports)
            lines = app_content.split('\n')
            fixed_lines = []
            import_section_ended = False
            
            for i, line in enumerate(lines):
                fixed_lines.append(line)
                
                # Detect end of import section
                if (line.startswith('from ') or line.startswith('import ')) and not import_section_ended:
                    continue
                elif line.strip() == '' and not import_section_ended:
                    import_section_ended = True
                    # Add missing imports here
                    fixed_lines.extend([
                        '',
                        '# --- Required Imports (Formerly from blueprints) ---',
                        'from blueprint_files.me3r_bp import BufferHandler, SQLAlchemyHandler, MotorXProblemSolver, attach_log_stream, add_solver_message, flush_logs',
                        'from blueprint_files.logout_bp import logout_bp',
                        'from blueprint_files.search_bp import search_bp',
                        'from blueprint_files.notifications_bp import notifications_bp',
                        'from blueprint_files.more_bp import more_bp',
                        'from blueprint_files.aboutus_bp import aboutus_bp',
                        'from blueprint_files.blog_bp import blog_bp',
                        'from blueprint_files.copyright_bp import copyright_bp',
                        'from blueprint_files.creators_bp import creators_bp',
                        'from blueprint_files.dapp_bp import dapp_bp',
                        'from blueprint_files.development_bp import development_bp',
                        'from blueprint_files.membership_bp import membership_bp',
                        'from blueprint_files.support_bp import support_bp',
                        'from blueprint_files.backpage_bp import backpage_bp',
                        'from blueprint_files.tac_bp import tac_bp',
                        'from blueprint_files.cookies_bp import cookies_bp',
                        'from blueprint_files.dataprivacy_bp import dataprivacy_bp',
                        'from blueprint_files.faqs_bp import faqs_bp',
                        'from blueprint_files.impressum_bp import impressum_bp',
                        'from blueprint_files.likes_bp import likes_bp',
                        'from blueprint_files.insights_bp import insights_bp',
                        'from blueprint_files.whotofollow_bp import whotofollow_bp',
                        'from blueprint_files.marketing_bp import marketing_bp',
                        'from blueprint_files.whotocollaborate_bp import whotocollaborate_bp',
                        'from blueprint_files.partnership_bp import partnership_bp',
                        'from blueprint_files.indepth_bp import indepth_bp',
                        'from blueprint_files.mccc_bp import mccc_bp',
                        'from blueprint_files.attention_bp import attention_bp',
                        'from blueprint_files.charts_bp import charts_bp',
                        'from blueprint_files.admin_security_bp import admin_security_bp',
                        'from blueprint_files.ix3_bp import ix3_bp',
                        '',
                        '# --- Register Critical Blueprints ---',
                        'app.register_blueprint(logout_bp)',
                        'app.register_blueprint(search_bp)',
                        'app.register_blueprint(notifications_bp)',
                        'app.register_blueprint(more_bp)',
                        'app.register_blueprint(aboutus_bp)',
                        'app.register_blueprint(blog_bp)',
                        'app.register_blueprint(copyright_bp)',
                        'app.register_blueprint(creators_bp)',
                        'app.register_blueprint(dapp_bp)',
                        'app.register_blueprint(development_bp)',
                        'app.register_blueprint(membership_bp)',
                        'app.register_blueprint(support_bp)',
                        'app.register_blueprint(backpage_bp)',
                        'app.register_blueprint(tac_bp)',
                        'app.register_blueprint(cookies_bp)',
                        'app.register_blueprint(dataprivacy_bp)',
                        'app.register_blueprint(faqs_bp)',
                        'app.register_blueprint(impressum_bp)',
                        'app.register_blueprint(likes_bp)',
                        'app.register_blueprint(insights_bp)',
                        'app.register_blueprint(whotofollow_bp)',
                        'app.register_blueprint(marketing_bp)',
                        'app.register_blueprint(whotocollaborate_bp)',
                        'app.register_blueprint(partnership_bp)',
                        'app.register_blueprint(indepth_bp)',
                        'app.register_blueprint(mccc_bp)',
                        'app.register_blueprint(attention_bp)',
                        'app.register_blueprint(charts_bp)',
                        'app.register_blueprint(admin_security_bp)',
                        'app.register_blueprint(ix3_bp)',
                        ''
                    ])
                    print(f"   ✅ Added missing imports and blueprint registrations")
            
            # 3. Write the fixed app.py
            with open(app_path, 'w') as f:
                f.write('\n'.join(fixed_lines))
            
            print(f"   ✅ Fixed missing imports")
            
            print(f"\n🎉 Missing imports fixed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_missing_imports()
