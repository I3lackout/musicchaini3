#!/usr/bin/env python3
"""
Check actual routes and fix URL references
"""

import pymysql
import sys
import os

def check_actual_routes():
    """Check actual routes and fix URL references"""
    
    print("🔧 Check Actual Routes and Fix URL References")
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
            # 1. Find actual routes in app.py
            app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            
            with open(app_path, 'r') as f:
                app_content = f.read()
            
            print(f"📋 Finding actual routes...")
            
            # Find all @app.route definitions
            import re
            route_pattern = r"@app\.route\(['\"]([^'\"]+)['\"]"
            routes = re.findall(route_pattern, app_content)
            
            # Filter for routes we care about
            relevant_routes = []
            for route in routes:
                if any(keyword in route for keyword in ['aia', 'exchange', 'ix3', 'on_chain', 'tunnel']):
                    relevant_routes.append(route)
            
            print(f"   📍 Relevant routes found:")
            for route in relevant_routes:
                print(f"      {route}")
            
            # 2. Check what the actual aia route is called
            aia_routes = [r for r in relevant_routes if 'aia' in r and 'exchange' in r]
            ix3_routes = [r for r in relevant_routes if 'ix3' in r or 'tunnel' in r]
            onchain_routes = [r for r in relevant_routes if 'on_chain' in r]
            
            print(f"\n   📊 Route Analysis:")
            print(f"      AIA routes: {aia_routes}")
            print(f"      IX3 routes: {ix3_routes}")
            print(f"      On-Chain routes: {onchain_routes}")
            
            # 3. Fix URL references based on actual routes
            templates_dir = '/root/MusicChain-iThree/musicchaini3/templates'
            
            print(f"\n📋 Fixing URL references...")
            
            # Determine correct route names
            correct_aia_route = aia_routes[0] if aia_routes else '/aia/exchange'
            correct_ix3_route = ix3_routes[0] if ix3_routes else '/ix3_sc_tunnel'
            correct_onchain_route = onchain_routes[0] if onchain_routes else '/on_chain'
            
            print(f"   ✅ Using routes:")
            print(f"      AIA: {correct_aia_route}")
            print(f"      IX3: {correct_ix3_route}")
            print(f"      On-Chain: {correct_onchain_route}")
            
            # 4. Fix templates
            if os.path.exists(templates_dir):
                for template_file in os.listdir(templates_dir):
                    if template_file.endswith('.html'):
                        template_path = os.path.join(templates_dir, template_file)
                        
                        try:
                            with open(template_path, 'r') as f:
                                template_content = f.read()
                            
                            original_content = template_content
                            needs_fix = False
                            
                            # Fix all URL references
                            if "'aia_exchange'" in template_content:
                                template_content = template_content.replace(
                                    "'aia_exchange'",
                                    f"'{correct_aia_route}'"
                                )
                                needs_fix = True
                            
                            if "'/ix3_sc_tunnel'" in template_content and correct_ix3_route != '/ix3_sc_tunnel':
                                template_content = template_content.replace(
                                    "'/ix3_sc_tunnel'",
                                    f"'{correct_ix3_route}'"
                                )
                                needs_fix = True
                            
                            if "'/on_chain'" in template_content and correct_onchain_route != '/on_chain':
                                template_content = template_content.replace(
                                    "'/on_chain'",
                                    f"'{correct_onchain_route}'"
                                )
                                needs_fix = True
                            
                            if needs_fix:
                                with open(template_path, 'w') as f:
                                    f.write(template_content)
                                print(f"   ✅ Fixed URLs in {template_file}")
                        
                        except Exception as e:
                            print(f"   ❌ Error processing {template_file}: {e}")
            
            # 5. Remove duplicate routes we added
            print(f"\n📋 Removing duplicate routes...")
            
            # Remove the routes we added at the end
            lines = app_content.split('\n')
            fixed_lines = []
            skip_section = False
            
            for line in lines:
                if '# --- Missing Routes Added ---' in line:
                    skip_section = True
                    continue
                
                if skip_section:
                    if 'if __name__ == "__main__":' in line:
                        skip_section = False
                        fixed_lines.append(line)
                    continue
                
                fixed_lines.append(line)
            
            # Write cleaned app.py
            with open(app_path, 'w') as f:
                f.write('\n'.join(fixed_lines))
            
            print(f"   ✅ Removed duplicate routes")
            
            print(f"\n🎉 Route analysis and fixes completed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test AIA: http://152.53.122.73:5000{correct_aia_route}")
            print(f"🌐 Test IX3: http://152.53.122.73:5000{correct_ix3_route}")
            print(f"🌐 Test On-Chain: http://152.53.122.73:5000{correct_onchain_route}")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

def main():
    check_actual_routes()

if __name__ == "__main__":
    main()
