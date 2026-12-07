#!/usr/bin/env python3
"""
Restore original app and add missing routes safely
"""

import pymysql
import sys
import os

def restore_original_and_add_routes():
    """Restore original app and add missing routes safely"""
    
    print("🔧 Restore Original App and Add Routes Safely")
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
            # 1. Restore from original backup
            backup_path = '/root/MusicChain-iThree/musicchaini3/backups/2025-10-31_11-58-28/app.py'
            
            if os.path.exists(backup_path):
                print(f"📋 Restoring from original backup...")
                
                with open(backup_path, 'r') as f:
                    backup_content = f.read()
                
                current_app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
                
                with open(current_app_path, 'w') as f:
                    f.write(backup_content)
                
                print(f"   ✅ Restored app from backup")
            
            # 2. Now just add the missing login route at the end
            app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            
            with open(app_path, 'r') as f:
                app_content = f.read()
            
            print(f"📋 Adding missing login route...")
            
            # Add login route at the end of the file
            if '@app.route(\'/login\')' not in app_content:
                login_route = '''

@app.route('/login')
def login():
    """Login page"""
    from flask import request, redirect, url_for, flash
    if current_user.is_authenticated:
        return redirect(url_for('musicchainiThree'))
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            login_user(user)
            return redirect(url_for('musicchainiThree'))
        flash('Invalid username or password')
    return render_template('login.html')

@app.route('/logout')
def logout():
    """Logout page"""
    from flask_login import logout_user
    from flask import redirect, url_for
    logout_user()
    return redirect(url_for('login'))
'''
                
                # Add at the end of the file
                with open(app_path, 'a') as f:
                    f.write(login_route)
                
                print(f"   ✅ Added login and logout routes")
            
            # 3. Check if templates exist, create basic ones if needed
            templates_dir = '/root/MusicChain-iThree/musicchaini3/templates'
            
            if not os.path.exists(templates_dir):
                os.makedirs(templates_dir, exist_ok=True)
                print(f"   ✅ Created templates directory")
            
            # Create basic login template
            login_path = os.path.join(templates_dir, 'login.html')
            if not os.path.exists(login_path):
                login_content = '''{% extends 'base.html' %}
{% block content %}
<h2>Login</h2>
<form method="POST">
    <input type="text" name="username" placeholder="Username" required>
    <input type="password" name="password" placeholder="Password" required>
    <button type="submit">Login</button>
</form>
{% endblock %}'''
                
                with open(login_path, 'w') as f:
                    f.write(login_content)
                print(f"   ✅ Created login.html")
            
            print(f"\n🎉 Original app restored and routes added!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

def main():
    restore_original_and_add_routes()

if __name__ == "__main__":
    main()
