#!/usr/bin/env python3
"""
Check existing routes and fix template issues
"""

import pymysql
import sys
import os

def check_existing_routes():
    """Check existing routes and fix template issues"""
    
    print("🔧 Check Existing Routes and Fix Template Issues")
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
            # 1. Read current app.py and check what routes exist
            app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            
            with open(app_path, 'r') as f:
                app_content = f.read()
            
            print(f"📋 Checking existing routes...")
            
            # 2. Look for existing route definitions
            routes_found = []
            lines = app_content.split('\n')
            
            for line in lines:
                if '@app.route(' in line:
                    routes_found.append(line.strip())
            
            print(f"   📍 Found routes: {len(routes_found)} routes")
            for route in routes_found[:10]:  # Show first 10
                print(f"      {route}")
            
            # 3. Remove the duplicate login route we added
            if '@app.route(\'/login\')' in app_content:
                print(f"📋 Removing duplicate login route...")
                
                # Remove the last occurrence of login route
                lines = app_content.split('\n')
                fixed_lines = []
                skip_login = False
                
                for line in lines:
                    if '@app.route(\'/login\')' in line and not skip_login:
                        # Check if this is the duplicate (at the end)
                        line_index = lines.index(line)
                        if line_index > 20000:  # If it's near the end, it's our duplicate
                            skip_login = True
                            continue
                    elif skip_login and line.strip().startswith('def login():'):
                        continue
                    elif skip_login and line.strip().startswith('"""Login page"""'):
                        continue
                    elif skip_login and 'from flask import request' in line:
                        skip_login = False
                        continue
                    
                    fixed_lines.append(line)
                
                # Write the fixed app.py
                with open(app_path, 'w') as f:
                    f.write('\n'.join(fixed_lines))
                
                print(f"   ✅ Removed duplicate login route")
            
            # 4. Check templates and create missing ones
            templates_dir = '/root/MusicChain-iThree/musicchaini3/templates'
            
            print(f"📋 Checking templates...")
            
            if os.path.exists(templates_dir):
                existing_templates = os.listdir(templates_dir)
                print(f"   📄 Existing templates: {len(existing_templates)} templates")
            else:
                os.makedirs(templates_dir, exist_ok=True)
                print(f"   ✅ Created templates directory")
            
            # Create basic templates if missing
            basic_templates = {
                'login.html': '''{% extends 'base.html' %}
{% block content %}
<h2>Login to MusicChain</h2>
<form method="POST">
    <div>
        <label>Username:</label><br>
        <input type="text" name="username" required>
    </div>
    <div>
        <label>Password:</label><br>
        <input type="password" name="password" required>
    </div>
    <div>
        <button type="submit">Login</button>
    </div>
</form>
{% endblock %}''',
                'disclaimer.html': '''{% extends 'base.html' %}
{% block content %}
<h1>MusicChain iThree - Disclaimer</h1>
<p>Welcome to MusicChain iThree blockchain platform.</p>
<p><a href="{{ url_for('login') }}">Proceed to Login</a></p>
{% endblock %}'''
            }
            
            for template_name, content in basic_templates.items():
                template_path = os.path.join(templates_dir, template_name)
                if not os.path.exists(template_path):
                    with open(template_path, 'w') as f:
                        f.write(content)
                    print(f"   ✅ Created {template_name}")
            
            print(f"\n🎉 Route and template check completed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

def main():
    check_existing_routes()

if __name__ == "__main__":
    main()
