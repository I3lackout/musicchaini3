#!/usr/bin/env python3
"""
Check and create missing templates
"""

import pymysql
import sys
import os

def check_templates():
    """Check and create missing templates"""
    
    print("🔧 Checking and Creating Missing Templates")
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
            # 1. Check what templates exist
            templates_dir = '/root/MusicChain-iThree/musicchaini3/templates'
            
            print(f"📋 Checking existing templates...")
            
            if os.path.exists(templates_dir):
                existing_templates = os.listdir(templates_dir)
                print(f"   📄 Existing templates: {existing_templates}")
            else:
                print(f"   ❌ Templates directory not found!")
                os.makedirs(templates_dir, exist_ok=True)
                print(f"   ✅ Created templates directory")
            
            # 2. Check for required templates
            required_templates = [
                'base.html',
                'login.html', 
                'disclaimer.html',
                'musicchainiThree.html',
                'iX3.html',
                'on_chain.html'
            ]
            
            missing_templates = []
            for template in required_templates:
                template_path = os.path.join(templates_dir, template)
                if not os.path.exists(template_path):
                    missing_templates.append(template)
            
            if missing_templates:
                print(f"   ⚠️ Missing templates: {missing_templates}")
                
                # Create basic missing templates
                for template in missing_templates:
                    template_path = os.path.join(templates_dir, template)
                    
                    if template == 'base.html':
                        content = '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>MusicChain iThree</title>
    <link rel="stylesheet" href="{{ url_for('static', filename='css/style.css') }}">
</head>
<body>
    <nav>
        <a href="{{ url_for('index') }}">Home</a>
        <a href="{{ url_for('disclaimer') }}">Disclaimer</a>
        {% if current_user.is_authenticated %}
            <a href="{{ url_for('musicchainiThree') }}">MusicChain</a>
            <a href="{{ url_for('ix3') }}">IX3</a>
            <a href="{{ url_for('on_chain') }}">On-Chain</a>
            <a href="{{ url_for('logout') }}">Logout</a>
        {% else %}
            <a href="{{ url_for('login') }}">Login</a>
        {% endif %}
    </nav>
    
    {% block body %}
    <div class="container">
        {% block content %}{% endblock %}
    </div>
    {% endblock %}
    
    <footer>
        <p>&copy; 2026 MusicChain iThree</p>
    </footer>
</body>
</html>'''
                    
                    elif template == 'login.html':
                        content = '''{% extends 'base.html' %}

{% block content %}
<div class="login-container">
    <h2>Login to MusicChain iThree</h2>
    <form method="POST">
        <div class="form-group">
            <label for="username">Username:</label>
            <input type="text" id="username" name="username" required>
        </div>
        <div class="form-group">
            <label for="password">Password:</label>
            <input type="password" id="password" name="password" required>
        </div>
        <button type="submit" class="btn btn-primary">Login</button>
    </form>
    {% with messages = get_flashed_messages() %}
        {% if messages %}
            <div class="alert alert-danger">
                {% for message in messages %}
                    <p>{{ message }}</p>
                {% endfor %}
            </div>
        {% endif %}
    {% endwith %}
</div>
{% endblock %}'''
                    
                    elif template == 'disclaimer.html':
                        content = '''{% extends 'base.html' %}

{% block content %}
<div class="disclaimer-container">
    <h1>MusicChain iThree - Disclaimer</h1>
    <div class="disclaimer-content">
        <h2>Important Information</h2>
        <p>Welcome to MusicChain iThree. This is a blockchain-based music platform.</p>
        <p>Please read our terms and conditions carefully before proceeding.</p>
        
        <h3>Terms of Service</h3>
        <ul>
            <li>This platform is for demonstration purposes</li>
            <li>All transactions are recorded on the blockchain</li>
            <li>Users are responsible for their account security</li>
        </ul>
        
        <div class="actions">
            <a href="{{ url_for('login') }}" class="btn btn-primary">I Agree - Login</a>
            <a href="/" class="btn btn-secondary">Back</a>
        </div>
    </div>
</div>
{% endblock %}'''
                    
                    else:
                        # Generic template for other pages
                        content = f'''{{% extends 'base.html' %}}

{{% block content %}}
<div class="page-container">
    <h1>{template.replace('.html', '').title()}</h1>
    <p>This is the {template.replace('.html', '')} page.</p>
    <p>Content will be added here.</p>
</div>
{{% endblock %}}'''
                    
                    with open(template_path, 'w') as f:
                        f.write(content)
                    
                    print(f"   ✅ Created {template}")
            
            print(f"\n🎉 Template check completed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    check_templates()
