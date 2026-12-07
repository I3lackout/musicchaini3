#!/usr/bin/env python3
"""
Simple template check and creation
"""

import pymysql
import sys
import os

def simple_template_check():
    """Simple template check and creation"""
    
    print("🔧 Simple Template Check")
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
            # 1. Check templates directory
            templates_dir = '/root/MusicChain-iThree/musicchaini3/templates'
            
            print(f"📋 Checking templates directory...")
            
            if not os.path.exists(templates_dir):
                os.makedirs(templates_dir, exist_ok=True)
                print(f"   ✅ Created templates directory")
            
            # 2. Create login.html if missing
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
            
            # 3. Create disclaimer.html if missing
            disclaimer_path = os.path.join(templates_dir, 'disclaimer.html')
            if not os.path.exists(disclaimer_path):
                disclaimer_content = '''{% extends 'base.html' %}
{% block content %}
<h1>Disclaimer</h1>
<p>Welcome to MusicChain iThree</p>
<a href="{{ url_for('login') }}" class="btn">Proceed to Login</a>
{% endblock %}'''
                
                with open(disclaimer_path, 'w') as f:
                    f.write(disclaimer_content)
                print(f"   ✅ Created disclaimer.html")
            
            # 4. Create iX3.html if missing
            ix3_path = os.path.join(templates_dir, 'iX3.html')
            if not os.path.exists(ix3_path):
                ix3_content = '''{% extends 'base.html' %}
{% block content %}
<h1>IX3 Page</h1>
<p>Welcome to the IX3 tunnel mode</p>
{% endblock %}'''
                
                with open(ix3_path, 'w') as f:
                    f.write(ix3_content)
                print(f"   ✅ Created iX3.html")
            
            # 5. Create on_chain.html if missing
            onchain_path = os.path.join(templates_dir, 'on_chain.html')
            if not os.path.exists(onchain_path):
                onchain_content = '''{% extends 'base.html' %}
{% block content %}
<h1>On-Chain Page</h1>
<p>Welcome to the on-chain mode</p>
{% endblock %}'''
                
                with open(onchain_path, 'w') as f:
                    f.write(onchain_content)
                print(f"   ✅ Created on_chain.html")
            
            print(f"\n🎉 Template creation completed!")
            print(f"🚀 Test the app:")
            print(f"   flask run --debug")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

def main():
    simple_template_check()

if __name__ == "__main__":
    main()
