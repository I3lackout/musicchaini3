#!/usr/bin/env python3
"""
Remove all blueprint registrations and use simple direct routes
"""

import pymysql
import sys
import os

def remove_all_blueprints():
    """Remove all blueprint registrations and use simple direct routes"""
    
    print("🔧 Removing All Blueprint Registrations")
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
            
            print(f"📋 Removing all blueprint registrations...")
            
            # 2. Remove all blueprint-related lines
            lines = app_content.split('\n')
            clean_lines = []
            
            for line in lines:
                # Skip blueprint imports and registrations
                if (line.strip().startswith('from blueprint_files.') or
                    line.strip().startswith('import blueprint_files.') or
                    'app.register_blueprint(' in line or
                    'Blueprint(' in line):
                    print(f"   Removing: {line.strip()}")
                    continue
                
                clean_lines.append(line)
            
            # 3. Add simple direct routes at the end
            simple_routes = '''

# --- Simple Direct Routes (No Blueprints) ---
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
'''
            
            # 4. Write the clean app.py
            clean_content = '\n'.join(clean_lines) + simple_routes
            
            with open(app_path, 'w') as f:
                f.write(clean_content)
            
            print(f"   ✅ Removed all blueprint registrations")
            print(f"   ✅ Added simple direct routes")
            
            # 5. Update template to use simple URLs
            template_path = '/root/MusicChain-iThree/musicchaini3/templates/base.html'
            
            with open(template_path, 'r') as f:
                template_content = f.read()
            
            # Replace all blueprint URL references with simple URLs
            url_replacements = {
                "url_for('ix3_bp.ix3')": "'/ix3'",
                "url_for('admin_security_bp.security_unread_count')": "'/api/security/unread-count'",
                "url_for('frontpage_bp.frontpage')": "'/frontpage'",
                "url_for('library_bp.library')": "'/library'",
                "url_for('I3lockchain_view')": "'/I3lockchain'",
                "url_for('musicchainiThree')": "'/musicchainiThree'",
            }
            
            fixed_template = template_content
            changes_made = 0
            
            for old_url, new_url in url_replacements.items():
                if old_url in fixed_template:
                    fixed_template = fixed_template.replace(old_url, new_url)
                    changes_made += 1
                    print(f"   ✅ Fixed template URL: {old_url} -> {new_url}")
            
            with open(template_path, 'w') as f:
                f.write(fixed_template)
            
            print(f"   ✅ Updated template with {changes_made} URL fixes")
            
            print(f"\n🎉 All blueprints removed successfully!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test routes:")
            print(f"   http://152.53.122.73:5000/")
            print(f"   http://152.53.122.73:5000/ix3")
            print(f"   http://152.53.122.73:5000/I3lockchain")
            print(f"   http://152.53.122.73:5000/musicchainiThree")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    remove_all_blueprints()
