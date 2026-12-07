#!/usr/bin/env python3
"""
Restore backup and create templates only
"""

import pymysql
import sys
import os

def restore_and_create_templates_only():
    """Restore backup and create templates only"""
    
    print("🔧 Restore Backup and Create Templates Only")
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
            # 1. Restore from backup (clean state)
            backup_path = '/root/MusicChain-iThree/musicchaini3/backups/2025-10-31_11-58-28/app.py'
            
            if os.path.exists(backup_path):
                print(f"📋 Restoring from backup...")
                
                with open(backup_path, 'r') as f:
                    backup_content = f.read()
                
                current_app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
                
                with open(current_app_path, 'w') as f:
                    f.write(backup_content)
                
                print(f"   ✅ Restored app from backup")
            
            # 2. Only create missing templates, don't touch routes
            templates_dir = '/root/MusicChain-iThree/musicchaini3/templates'
            
            print(f"📋 Creating missing templates only...")
            
            if not os.path.exists(templates_dir):
                os.makedirs(templates_dir, exist_ok=True)
                print(f"   ✅ Created templates directory")
            
            # Create basic templates if missing
            basic_templates = {
                'login.html': '''{% extends 'base.html' %}
{% block content %}
<h2>Login to MusicChain iThree</h2>
<form method="POST">
    <div style="margin-bottom: 15px;">
        <label for="username">Username:</label><br>
        <input type="text" id="username" name="username" required style="padding: 5px; width: 200px;">
    </div>
    <div style="margin-bottom: 15px;">
        <label for="password">Password:</label><br>
        <input type="password" id="password" name="password" required style="padding: 5px; width: 200px;">
    </div>
    <div>
        <button type="submit" style="padding: 8px 15px; background: #007bff; color: white; border: none; cursor: pointer;">Login</button>
    </div>
</form>
{% endblock %}''',
                'disclaimer.html': '''{% extends 'base.html' %}
{% block content %}
<div style="max-width: 800px; margin: 0 auto; padding: 20px;">
    <h1>MusicChain iThree - Disclaimer</h1>
    <div style="background: #f8f9fa; padding: 20px; border-radius: 5px; margin: 20px 0;">
        <h2>Important Information</h2>
        <p>Welcome to MusicChain iThree, a blockchain-based music platform.</p>
        <p>This platform is for demonstration purposes. Please read our terms and conditions carefully before proceeding.</p>
        
        <h3>Terms of Service</h3>
        <ul>
            <li>This platform is for demonstration purposes</li>
            <li>All transactions are recorded on the blockchain</li>
            <li>Users are responsible for their account security</li>
        </ul>
        
        <div style="margin-top: 30px;">
            <a href="{{ url_for('login') }}" style="background: #28a745; color: white; padding: 10px 20px; text-decoration: none; border-radius: 3px;">I Agree - Login</a>
            <a href="{{ url_for('index') }}" style="background: #6c757d; color: white; padding: 10px 20px; text-decoration: none; border-radius: 3px; margin-left: 10px;">Back</a>
        </div>
    </div>
</div>
{% endblock %}'''
            }
            
            for template_name, content in basic_templates.items():
                template_path = os.path.join(templates_dir, template_name)
                if not os.path.exists(template_path):
                    with open(template_path, 'w') as f:
                        f.write(content)
                    print(f"   ✅ Created {template_name}")
                else:
                    print(f"   📄 {template_name} already exists")
            
            print(f"\n🎉 Backup restored and templates created!")
            print(f"🚀 Flask app should start without route conflicts:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

def main():
    restore_and_create_templates_only()

if __name__ == "__main__":
    main()
