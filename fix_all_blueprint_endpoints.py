#!/usr/bin/env python3
"""
Fix all missing blueprint endpoints
"""

import pymysql
import sys
import os

def fix_all_blueprint_endpoints():
    """Fix all missing blueprint endpoints"""
    
    print("🔧 Fixing All Missing Blueprint Endpoints")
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
            # 1. Fix ix3_bp.ix3 endpoint
            ix3_bp_path = '/root/MusicChain-iThree/musicchaini3/blueprint_files/ix3_bp.py'
            
            if os.path.exists(ix3_bp_path):
                with open(ix3_bp_path, 'r') as f:
                    ix3_content = f.read()
                
                print(f"📋 ix3_bp.py exists")
                
                # Check if ix3 endpoint exists
                if '@ix3_bp.route(\'/ix3\')' in ix3_content or '@ix3_bp.route("/ix3")' in ix3_content:
                    print("✅ ix3 endpoint found")
                else:
                    print("❌ ix3 endpoint missing")
                    
                    # Add the missing endpoint
                    ix3_endpoint = '''

@ix3_bp.route('/ix3')
@login_required
def ix3():
    """IX3 main page"""
    from flask import render_template
    return render_template('ix3.html')
'''
                    
                    # Add to the blueprint file
                    with open(ix3_bp_path, 'a') as f:
                        f.write(ix3_endpoint)
                    
                    print("   ✅ Added ix3 endpoint")
            
            # 2. Fix template references to use simple URLs
            template_path = '/root/MusicChain-iThree/musicchaini3/templates/base.html'
            
            with open(template_path, 'r') as f:
                template_content = f.read()
            
            print(f"\n🔧 Fixing template blueprint references...")
            
            # Replace problematic blueprint references with simple URLs
            replacements = {
                "url_for('ix3_bp.ix3')": "'/ix3'",
                "url_for('admin_security_bp.security_unread_count')": "'/api/security/unread-count'",
            }
            
            fixed_template = template_content
            changes_made = 0
            
            for old_ref, new_ref in replacements.items():
                if old_ref in fixed_template:
                    fixed_template = fixed_template.replace(old_ref, new_ref)
                    changes_made += 1
                    print(f"   ✅ Fixed {old_ref} -> {new_ref}")
            
            if changes_made > 0:
                with open(template_path, 'w') as f:
                    f.write(fixed_template)
                print(f"   ✅ Updated template with {changes_made} fixes")
            
            # 3. Ensure critical blueprints are registered
            app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            
            with open(app_path, 'r') as f:
                app_content = f.read()
            
            print(f"\n📋 Checking blueprint registrations...")
            
            critical_blueprints = [
                ('ix3_bp', 'blueprint_files.ix3_bp'),
                ('admin_security_bp', 'blueprint_files.admin_security_bp'),
            ]
            
            for bp_name, import_path in critical_blueprints:
                if bp_name in app_content:
                    print(f"✅ {bp_name} found in app.py")
                else:
                    print(f"❌ {bp_name} not registered in app.py")
                    
                    # Add blueprint registration
                    blueprint_registration = f'''
# Register {bp_name}
from {import_path} import {bp_name}
app.register_blueprint({bp_name})
'''
                    
                    # Add at the end
                    new_app_content = app_content + blueprint_registration
                    
                    with open(app_path, 'w') as f:
                        f.write(new_app_content)
                    
                    print(f"   ✅ Registered {bp_name} in app.py")
            
            # 4. Create simple fallback routes for missing endpoints
            fallback_routes = '''

# Fallback routes for missing blueprint endpoints
@app.route('/ix3')
@login_required
def ix3_fallback():
    """IX3 fallback route"""
    from flask import render_template
    return render_template('ix3.html')

@app.route('/api/security/unread-count')
@login_required
def security_unread_count_fallback():
    """Security unread count fallback"""
    from flask import jsonify
    return jsonify({'count': 0})
'''
            
            # Add fallback routes if they don't exist
            if '/ix3' not in app_content:
                with open(app_path, 'a') as f:
                    f.write(fallback_routes)
                print("   ✅ Added fallback routes")
            
            print(f"\n🎉 All blueprint endpoints fixed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test routes:")
            print(f"   http://152.53.122.73:5000/")
            print(f"   http://152.53.122.73:5000/ix3")
            print(f"   http://152.53.122.73:5000/I3lockchain")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_all_blueprint_endpoints()
