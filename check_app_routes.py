#!/usr/bin/env python3
"""
Check app routes and fix if needed
"""

import pymysql
import sys
import os

def check_app_routes():
    """Check app routes and fix if needed"""
    
    print("🔧 Checking App Routes")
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
            
            print(f"📋 Checking app routes...")
            
            # 2. Look for route definitions
            routes_found = []
            lines = app_content.split('\n')
            
            for line in lines:
                if '@app.route(' in line:
                    routes_found.append(line.strip())
            
            print(f"   📍 Found routes: {routes_found}")
            
            # 3. Check if basic routes exist
            required_routes = [
                '@app.route(\'/\')',
                '@app.route(\'/login\')',
                '@app.route(\'/disclaimer\')',
                '@app.route(\'/musicchainiThree\')',
                '@app.route(\'/ix3\')',
                '@app.route(\'/on_chain\')'
            ]
            
            missing_routes = []
            for route in required_routes:
                if route not in app_content:
                    missing_routes.append(route)
            
            if missing_routes:
                print(f"   ⚠️ Missing routes: {missing_routes}")
                
                # Add missing routes
                lines = app_content.split('\n')
                fixed_lines = []
                
                for line in lines:
                    fixed_lines.append(line)
                    
                    # Add missing routes after Flask app creation
                    if 'app = Flask(__name__)' in line:
                        # Add all missing routes
                        if '@app.route(\'/\')' in missing_routes:
                            fixed_lines.extend([
                                '',
                                '@app.route(\'/\')',
                                'def index():',
                                '    return redirect(url_for(\'disclaimer\'))',
                                ''
                            ])
                        
                        if '@app.route(\'/login\')' in missing_routes:
                            fixed_lines.extend([
                                '@app.route(\'/login\')',
                                'def login():',
                                '    return render_template(\'login.html\')',
                                ''
                            ])
                        
                        if '@app.route(\'/disclaimer\')' in missing_routes:
                            fixed_lines.extend([
                                '@app.route(\'/disclaimer\')',
                                'def disclaimer():',
                                '    return render_template(\'disclaimer.html\')',
                                ''
                            ])
                        
                        if '@app.route(\'/musicchainiThree\')' in missing_routes:
                            fixed_lines.extend([
                                '@app.route(\'/musicchainiThree\')',
                                '@login_required',
                                'def musicchainiThree():',
                                '    return render_template(\'musicchainiThree.html\')',
                                ''
                            ])
                        
                        if '@app.route(\'/ix3\')' in missing_routes:
                            fixed_lines.extend([
                                '@app.route(\'/ix3\')',
                                '@login_required',
                                'def ix3():',
                                '    return render_template(\'iX3.html\')',
                                ''
                            ])
                        
                        if '@app.route(\'/on_chain\')' in missing_routes:
                            fixed_lines.extend([
                                '@app.route(\'/on_chain\')',
                                '@login_required',
                                'def on_chain():',
                                '    return render_template(\'on_chain.html\')',
                                ''
                            ])
                        
                        print(f"   ✅ Added missing routes")
                        break
                
                # Write the fixed app.py
                with open(app_path, 'w') as f:
                    f.write('\n'.join(fixed_lines))
            
            # 4. Check if Flask app is properly defined
            if 'app = Flask(__name__)' not in app_content:
                print(f"   ❌ Flask app not found!")
                # Add Flask app creation
                lines = app_content.split('\n')
                fixed_lines = []
                
                for line in lines:
                    fixed_lines.append(line)
                    
                    # Add Flask app after imports
                    if 'from flask import Flask' in line:
                        fixed_lines.extend([
                            '',
                            'app = Flask(__name__)',
                            ''
                        ])
                        break
                
                with open(app_path, 'w') as f:
                    f.write('\n'.join(fixed_lines))
                
                print(f"   ✅ Added Flask app creation")
            
            print(f"\n🎉 Route check completed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

def main():
    check_app_routes()

if __name__ == "__main__":
    main()
