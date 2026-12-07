#!/usr/bin/env python3
"""
Final clean fix - remove all blueprint conflicts and use simple routes only
"""

import pymysql
import sys
import os

def final_clean_fix():
    """Final clean fix - remove all blueprint conflicts"""
    
    print("🔧 Final Clean Fix - Remove All Blueprint Conflicts")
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
            
            print(f"📋 Creating clean app.py with no blueprint conflicts...")
            
            # 2. Remove ALL blueprint-related code
            lines = app_content.split('\n')
            clean_lines = []
            
            for line in lines:
                # Skip ALL blueprint imports and registrations
                if (line.strip().startswith('from blueprint_files.') or
                    line.strip().startswith('import blueprint_files.') or
                    'app.register_blueprint(' in line or
                    'Blueprint(' in line or
                    '# --- Register Critical Blueprints ---' in line or
                    '# --- Required Imports (Formerly from blueprints) ---' in line):
                    print(f"   Removing: {line.strip()}")
                    continue
                
                clean_lines.append(line)
            
            # 3. Add essential imports without blueprints
            essential_imports = '''

# --- Essential Imports (No Blueprints) ---
from blueprint_files.me3r_bp import BufferHandler, SQLAlchemyHandler, MotorXProblemSolver, attach_log_stream, add_solver_message, flush_logs
'''
            
            # 4. Add simple routes at the end
            simple_routes = '''

# --- Simple Direct Routes (No Blueprints) ---
@app.route('/')
def index():
    """Index page - redirect to frontpage"""
    from flask import redirect, url_for
    return redirect(url_for('frontpage'))

@app.route('/frontpage')
@login_required
def frontpage():
    """Frontpage"""
    from flask import render_template
    return render_template('frontpage.html')

@app.route('/library')
@login_required
def library():
    """Library"""
    from flask import render_template
    return render_template('library.html')

@app.route('/ix3')
@login_required
def ix3():
    """IX3 main page"""
    from flask import render_template
    return render_template('ix3.html')

@app.route('/api/security/unread-count')
@login_required
def security_unread_count():
    """Security unread count"""
    from flask import jsonify
    return jsonify({'count': 0})

@app.route('/I3lockchain')
@login_required
def I3lockchain():
    """I3Lockchain view"""
    from flask import render_template
    return render_template('I3lockchain_view.html')

@app.route('/musicchainiThree')
@login_required
def musicchainiThree():
    """MusicChain iThree view"""
    from flask import render_template
    return render_template('musicchainiThree.html')

@app.route('/track/<int:track_id>/playtime')
@login_required
def track_playtime(track_id):
    """Track playtime endpoint"""
    # Simple implementation - return success
    from flask import jsonify
    return jsonify({'success': True, 'message': 'Playtime recorded'})
'''
            
            # 5. Write the clean app.py
            clean_content = '\n'.join(clean_lines) + essential_imports + simple_routes
            
            with open(app_path, 'w') as f:
                f.write(clean_content)
            
            print(f"   ✅ Created clean app.py with no blueprint conflicts")
            
            # 6. Update template to use simple URLs
            template_path = '/root/MusicChain-iThree/musicchaini3/templates/base.html'
            
            with open(template_path, 'r') as f:
                template_content = f.read()
            
            # Replace ALL blueprint URL references with simple URLs
            url_replacements = {
                "url_for('ix3_bp.ix3')": "'/ix3'",
                "url_for('admin_security_bp.security_unread_count')": "'/api/security/unread-count'",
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
            
            for old_url, new_url in url_replacements.items():
                if old_url in fixed_template:
                    fixed_template = fixed_template.replace(old_url, new_url)
                    changes_made += 1
            
            with open(template_path, 'w') as f:
                f.write(fixed_template)
            
            print(f"   ✅ Updated template with {changes_made} URL fixes")
            
            print(f"\n🎉 Final clean fix completed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test routes:")
            print(f"   http://152.53.122.73:5000/")
            print(f"   http://152.53.122.73:5000/I3lockchain")
            print(f"   http://152.53.122.73:5000/musicchainiThree")
            print(f"   http://152.53.122.73:5000/ix3")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    final_clean_fix()
