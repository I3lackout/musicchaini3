#!/usr/bin/env python3
"""
Fix all URL endpoint errors in templates
"""

import pymysql
import sys
import os

def fix_all_url_endpoints():
    """Fix all URL endpoint errors in templates"""
    
    print("🔧 Fix All URL Endpoint Errors in Templates")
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
            # 1. Fix all URL endpoint errors in templates
            templates_dir = '/root/MusicChain-iThree/musicchaini3/templates'
            
            print(f"📋 Fixing URL endpoints in all templates...")
            
            # Common endpoint fixes needed
            endpoint_fixes = {
                'itc_exchange': 'aia_exchange',
                'ix3_bp.ix3': '/ix3_sc_tunnel',
                'on_chain_bp.on_chain': '/on_chain',
                'ix3': '/ix3_sc_tunnel',
                'on_chain': '/on_chain',
                'personalized': '/frontpage',
                'musicchainitc': '/musicchainiThree'
            }
            
            fixed_templates = []
            
            if os.path.exists(templates_dir):
                for template_file in os.listdir(templates_dir):
                    if template_file.endswith('.html'):
                        template_path = os.path.join(templates_dir, template_file)
                        
                        try:
                            with open(template_path, 'r') as f:
                                template_content = f.read()
                            
                            original_content = template_content
                            needs_fix = False
                            
                            # Apply all endpoint fixes
                            for wrong_endpoint, correct_value in endpoint_fixes.items():
                                if f"url_for('{wrong_endpoint}')" in template_content:
                                    template_content = template_content.replace(
                                        f"url_for('{wrong_endpoint}')",
                                        f"'{correct_value}'"
                                    )
                                    needs_fix = True
                                    print(f"   ✅ Fixed {wrong_endpoint} -> {correct_value} in {template_file}")
                                
                                # Also fix href patterns
                                if f'href="{{ url_for(\'{wrong_endpoint}\') }}"' in template_content:
                                    template_content = template_content.replace(
                                        f'href="{{ url_for(\'{wrong_endpoint}\') }}"',
                                        f'href="{correct_value}"'
                                    )
                                    needs_fix = True
                            
                            # Fix any remaining url_for calls that might cause issues
                            import re
                            # Replace any url_for calls that reference non-existent blueprints
                            url_for_pattern = r"url_for\('([^']+)'\)"
                            matches = re.findall(url_for_pattern, template_content)
                            
                            for match in matches:
                                if any(bp in match for bp in ['ix3_bp', 'on_chain_bp']):
                                    if 'ix3' in match:
                                        template_content = template_content.replace(
                                            f"url_for('{match}')",
                                            "'/ix3_sc_tunnel'"
                                        )
                                        needs_fix = True
                                        print(f"   ✅ Fixed blueprint URL {match} in {template_file}")
                                    elif 'on_chain' in match:
                                        template_content = template_content.replace(
                                            f"url_for('{match}')",
                                            "'/on_chain'"
                                        )
                                        needs_fix = True
                                        print(f"   ✅ Fixed blueprint URL {match} in {template_file}")
                            
                            if needs_fix:
                                with open(template_path, 'w') as f:
                                    f.write(template_content)
                                fixed_templates.append(template_file)
                        
                        except Exception as e:
                            print(f"   ❌ Error processing {template_file}: {e}")
            
            # 2. Check what routes actually exist in app.py
            app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            
            with open(app_path, 'r') as f:
                app_content = f.read()
            
            print(f"\n📋 Checking existing routes in app.py...")
            
            # Find all @app.route definitions
            import re
            route_pattern = r"@app\.route\(['\"]([^'\"]+)['\"]"
            routes = re.findall(route_pattern, app_content)
            
            print(f"   📍 Found {len(routes)} routes:")
            for route in routes[:20]:  # Show first 20
                print(f"      {route}")
            
            # Check for specific routes
            if '/aia_exchange' in routes:
                print(f"   ✅ aia_exchange route exists")
            else:
                print(f"   ❌ aia_exchange route NOT found")
            
            if '/ix3_sc_tunnel' in routes:
                print(f"   ✅ ix3_sc_tunnel route exists")
            else:
                print(f"   ❌ ix3_sc_tunnel route NOT found")
            
            if '/on_chain' in routes:
                print(f"   ✅ on_chain route exists")
            else:
                print(f"   ❌ on_chain route NOT found")
            
            print(f"\n🎉 URL endpoint fixes completed!")
            print(f"📄 Fixed templates: {fixed_templates}")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test Cash: http://152.53.122.73:5000/cash")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

def main():
    fix_all_url_endpoints()

if __name__ == "__main__":
    main()
