#!/usr/bin/env python3
"""
Add missing login route
"""

import pymysql
import sys
import os

def add_login_route():
    """Add missing login route"""
    
    print("🔧 Adding Missing Login Route")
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
            # 1. Read current app.py
            app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            
            with open(app_path, 'r') as f:
                app_content = f.read()
            
            print(f"📋 Adding login route...")
            
            # 2. Add login route before other routes
            lines = app_content.split('\n')
            fixed_lines = []
            
            for line in lines:
                fixed_lines.append(line)
                
                # Add login route before the index route
                if '@app.route(\'/\')' in line:
                    fixed_lines.extend([
                        '',
                        '@app.route(\'/login\')',
                        'def login():',
                        '    """Login page"""',
                        '    from flask import request, redirect, url_for, flash',
                        '    if current_user.is_authenticated:',
                        '        return redirect(url_for(\'musicchainiThree\'))',
                        '    if request.method == \'POST\':',
                        '        username = request.form.get(\'username\')',
                        '        password = request.form.get(\'password\')',
                        '        user = User.query.filter_by(username=username).first()',
                        '        if user and user.check_password(password):',
                        '            login_user(user)',
                        '            return redirect(url_for(\'musicchainiThree\'))',
                        '        flash(\'Invalid username or password\')',
                        '    return render_template(\'login.html\')',
                        '',
                        '@app.route(\'/logout\')',
                        'def logout():',
                        '    """Logout page"""',
                        '    from flask_login import logout_user',
                        '    from flask import redirect, url_for',
                        '    logout_user()',
                        '    return redirect(url_for(\'login\'))',
                        ''
                    ])
                    print(f"   ✅ Added login and logout routes")
                    break
            
            # Write the fixed app.py
            with open(app_path, 'w') as f:
                f.write('\n'.join(fixed_lines))
            
            print(f"\n🎉 Login route added!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/login")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    add_login_route()
