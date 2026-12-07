#!/usr/bin/env python3
"""
Add missing routes to app.py
"""

import pymysql
import sys
import os

def add_missing_routes():
    """Add missing routes to app.py"""
    
    print("🔧 Add Missing Routes to App")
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
            
            print(f"📋 Adding missing routes...")
            
            # 2. Check what routes we need to add
            missing_routes = []
            
            if '/aia_exchange' not in app_content:
                missing_routes.append('aia_exchange')
            
            if '/ix3_sc_tunnel' not in app_content:
                missing_routes.append('ix3_sc_tunnel')
            
            if '/on_chain' not in app_content:
                missing_routes.append('on_chain')
            
            if missing_routes:
                print(f"   📍 Missing routes: {missing_routes}")
                
                # Add missing routes at the end of the file
                routes_to_add = '''
# --- Missing Routes Added ---
@app.route('/aia_exchange')
@login_required
def aia_exchange():
    """AIA Exchange page"""
    return render_template('aia_exchange.html')

@app.route('/ix3_sc_tunnel')
@login_required
def ix3_sc_tunnel():
    """IX3 SC Tunnel page"""
    return render_template('iX3.html')

@app.route('/on_chain')
@login_required
def on_chain():
    """On-Chain page"""
    return render_template('on_chain.html')
'''
                
                # Add routes before the if __name__ block
                if 'if __name__ == "__main__":' in app_content:
                    app_content = app_content.replace(
                        'if __name__ == "__main__":',
                        routes_to_add + '\n\nif __name__ == "__main__":'
                    )
                else:
                    # Just append to the end
                    app_content += '\n' + routes_to_add
                
                # Write updated app.py
                with open(app_path, 'w') as f:
                    f.write(app_content)
                
                print(f"   ✅ Added missing routes")
            else:
                print(f"   ✅ All required routes already exist")
            
            # 3. Create basic templates for new routes if they don't exist
            templates_dir = '/root/MusicChain-iThree/musicchaini3/templates'
            
            basic_templates = {
                'aia_exchange.html': '''{% extends 'base.html' %}
{% block content %}
<h1>AIA Exchange</h1>
<p>Welcome to the AIA Exchange page.</p>
<p>This page handles AIA token exchanges and conversions.</p>
{% endblock %}'''
            }
            
            print(f"📋 Creating missing templates...")
            
            for template_name, content in basic_templates.items():
                template_path = os.path.join(templates_dir, template_name)
                if not os.path.exists(template_path):
                    with open(template_path, 'w') as f:
                        f.write(content)
                    print(f"   ✅ Created {template_name}")
            
            print(f"\n🎉 Missing routes added!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test AIA Exchange: http://152.53.122.73:5000/aia_exchange")
            print(f"🌐 Test IX3: http://152.53.122.73:5000/ix3_sc_tunnel")
            print(f"🌐 Test On-Chain: http://152.53.122.73:5000/on_chain")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

def main():
    add_missing_routes()

if __name__ == "__main__":
    main()
