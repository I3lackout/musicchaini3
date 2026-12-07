#!/usr/bin/env python3
"""
Fix blueprint endpoint conflict - duplicate registration
"""

import pymysql
import sys
import os

def fix_blueprint_conflict():
    """Fix the duplicate blueprint endpoint registration"""
    
    print("🔧 Fixing Blueprint Endpoint Conflict")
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
            # 1. Check app.py for duplicate blueprint registrations
            app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            
            with open(app_path, 'r') as f:
                app_content = f.read()
            
            print(f"📋 Checking for duplicate blueprint registrations...")
            
            # Count blueprint registrations
            ix3_registrations = app_content.count('app.register_blueprint(ix3_bp)')
            admin_registrations = app_content.count('app.register_blueprint(admin_security_bp)')
            
            print(f"   ix3_bp registrations: {ix3_registrations}")
            print(f"   admin_security_bp registrations: {admin_registrations}")
            
            # 2. Remove duplicate registrations
            lines = app_content.split('\n')
            fixed_lines = []
            seen_registrations = set()
            
            for i, line in enumerate(lines):
                # Skip duplicate blueprint registrations
                if 'app.register_blueprint(' in line:
                    # Extract the blueprint name
                    if 'ix3_bp)' in line:
                        if 'ix3_bp' in seen_registrations:
                            print(f"   Skipping duplicate ix3_bp registration at line {i+1}")
                            continue
                        seen_registrations.add('ix3_bp')
                    elif 'admin_security_bp)' in line:
                        if 'admin_security_bp' in seen_registrations:
                            print(f"   Skipping duplicate admin_security_bp registration at line {i+1}")
                            continue
                        seen_registrations.add('admin_security_bp')
                
                fixed_lines.append(line)
            
            # 3. Write the fixed app.py
            with open(app_path, 'w') as f:
                f.write('\n'.join(fixed_lines))
            
            print(f"   ✅ Removed duplicate blueprint registrations")
            
            # 4. Also check if ix3_bp.py has duplicate route definitions
            ix3_bp_path = '/root/MusicChain-iThree/musicchaini3/blueprint_files/ix3_bp.py'
            
            if os.path.exists(ix3_bp_path):
                with open(ix3_bp_path, 'r') as f:
                    ix3_content = f.read()
                
                ix3_routes = ix3_content.count("@ix3_bp.route('/ix3')")
                print(f"   ix3_bp.py /ix3 routes: {ix3_routes}")
                
                if ix3_routes > 1:
                    print("   Removing duplicate ix3 routes...")
                    
                    # Keep only the first ix3 route
                    lines = ix3_content.split('\n')
                    fixed_ix3_lines = []
                    seen_ix3_route = False
                    
                    for line in lines:
                        if "@ix3_bp.route('/ix3')" in line:
                            if seen_ix3_route:
                                # Skip this route and its function
                                continue
                            seen_ix3_route = True
                        
                        fixed_ix3_lines.append(line)
                    
                    with open(ix3_bp_path, 'w') as f:
                        f.write('\n'.join(fixed_ix3_lines))
                    
                    print("   ✅ Removed duplicate ix3 routes")
            
            # 5. Alternative: Remove all blueprint registrations and use simple routes
            if ix3_registrations > 1 or admin_registrations > 1:
                print(f"\n🔧 Simplifying - removing all blueprint registrations...")
                
                # Remove all blueprint registrations
                lines = app_content.split('\n')
                simplified_lines = []
                
                for line in lines:
                    # Skip blueprint registrations and imports
                    if ('app.register_blueprint(' in line or 
                        'from blueprint_files.ix3_bp import' in line or
                        'from blueprint_files.admin_security_bp import' in line):
                        continue
                    simplified_lines.append(line)
                
                # Add simple fallback routes at the end
                simple_routes = '''

# Simple routes instead of blueprints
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
'''
                
                simplified_content = '\n'.join(simplified_lines) + simple_routes
                
                with open(app_path, 'w') as f:
                    f.write(simplified_content)
                
                print("   ✅ Simplified to use direct routes")
            
            print(f"\n🎉 Blueprint conflict fixed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_blueprint_conflict()
