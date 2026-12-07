#!/usr/bin/env python3
"""
Fix IX3 routing issue
"""

import pymysql
import sys
import os

def fix_ix3_routing():
    """Fix IX3 routing issue"""
    
    print("🔧 Fixing IX3 Routing Issue")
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
            # 1. Fix the blueprint URL prefix
            blueprint_path = '/root/MusicChain-iThree/musicchaini3/blueprint_files/ix3_bp.py'
            
            with open(blueprint_path, 'r') as f:
                blueprint_content = f.read()
            
            print(f"📋 Fixing IX3 blueprint URL prefix...")
            
            # 2. Change the URL prefix from /ix3_sc_tunnel to /ix3
            if 'url_prefix="/ix3_sc_tunnel"' in blueprint_content:
                fixed_blueprint = blueprint_content.replace(
                    'url_prefix="/ix3_sc_tunnel"',
                    'url_prefix="/ix3"'
                )
                
                with open(blueprint_path, 'w') as f:
                    f.write(fixed_blueprint)
                
                print(f"   ✅ Changed URL prefix to /ix3")
            
            # 3. Also check if there's a direct /ix3 route in app.py
            app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            
            with open(app_path, 'r') as f:
                app_content = f.read()
            
            print(f"📋 Checking for /ix3 route in app.py...")
            
            # 4. Add /ix3 route if it doesn't exist
            if "@app.route('/ix3')" not in app_content:
                # Find where to add the route
                lines = app_content.split('\n')
                fixed_lines = []
                
                for line in lines:
                    fixed_lines.append(line)
                    
                    # Add ix3 route after other routes
                    if '@app.route(\'/musicchainiThree\')' in line:
                        fixed_lines.extend([
                            '',
                            '@app.route(\'/ix3\')',
                            '@login_required',
                            'def ix3():',
                            '    """IX3 main page"""',
                            '    from flask import render_template',
                            '    return render_template(\'iX3.html\')',
                            ''
                        ])
                        print(f"   ✅ Added /ix3 route to app.py")
                        break
                
                # Write the fixed app.py
                with open(app_path, 'w') as f:
                    f.write('\n'.join(fixed_lines))
            
            print(f"\n🎉 IX3 routing fix completed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/ix3")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_ix3_routing()
