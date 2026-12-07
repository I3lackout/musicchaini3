#!/usr/bin/env python3
"""
Fix IX3 URL prefix issue
"""

import pymysql
import sys
import os

def fix_ix3_prefix():
    """Fix IX3 URL prefix issue"""
    
    print("🔧 Fixing IX3 URL Prefix Issue")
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
            # 1. Check the blueprint URL prefix
            blueprint_path = '/root/MusicChain-iThree/musicchaini3/blueprint_files/ix3_bp.py'
            
            with open(blueprint_path, 'r') as f:
                blueprint_content = f.read()
            
            print(f"📋 Checking IX3 blueprint URL prefix...")
            
            # 2. Find the current URL prefix
            if 'url_prefix=' in blueprint_content:
                import re
                match = re.search(r'url_prefix="([^"]+)"', blueprint_content)
                if match:
                    current_prefix = match.group(1)
                    print(f"   📍 Current URL prefix: {current_prefix}")
                    
                    # Check if we need to add a direct route to app.py
                    app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
                    
                    with open(app_path, 'r') as f:
                        app_content = f.read()
                    
                    print(f"📋 Adding IX3 route with correct prefix...")
                    
                    # Add route that matches the blueprint prefix
                    if f"@app.route('{current_prefix}')" not in app_content:
                        lines = app_content.split('\n')
                        fixed_lines = []
                        
                        for line in lines:
                            fixed_lines.append(line)
                            
                            # Add IX3 route after other routes
                            if '@app.route(\'/musicchainiThree\')' in line:
                                fixed_lines.extend([
                                    '',
                                    f'@app.route(\'{current_prefix}\')',
                                    '@login_required',
                                    'def ix3_redirect():',
                                    '    """IX3 redirect to blueprint"""',
                                    '    from flask import redirect, url_for',
                                    '    return redirect(url_for("ix3_bp.ix3"))',
                                    '',
                                    '@app.route(\'/ix3\')',
                                    '@login_required',
                                    'def ix3():',
                                    '    """IX3 main page"""',
                                    '    from flask import render_template',
                                    '    return render_template(\'iX3.html\')',
                                    ''
                                ])
                                print(f"   ✅ Added IX3 routes")
                                break
                        
                        # Write the fixed app.py
                        with open(app_path, 'w') as f:
                            f.write('\n'.join(fixed_lines))
            
            print(f"\n🎉 IX3 URL prefix fix completed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/ix3")
            print(f"🌐 Test: http://152.53.122.73:5000/ix3_sc_tunnel")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_ix3_prefix()
