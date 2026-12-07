#!/usr/bin/env python3
"""
Fingerprint-based endpoint fix
"""

import pymysql
import sys
import os

def fingerprint_fix_endpoints():
    """Fingerprint-based endpoint fix"""
    
    print("🔧 Fingerprint-Based Endpoint Fix")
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
            # 1. Fingerprint all actual routes in app.py
            app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            
            with open(app_path, 'r') as f:
                app_content = f.read()
            
            print("📋 Fingerprinting all routes...")
            
            # Find all route definitions and their function names
            import re
            
            # Pattern to capture route and function name
            route_func_pattern = r"@app\.route\(['\"]([^'\"]+)['\"]\s*\)\s*\n\s*def\s+(\w+)\s*\("
            matches = re.findall(route_func_pattern, app_content)
            
            # Create endpoint mapping
            endpoint_map = {}
            for route, func_name in matches:
                endpoint_map[func_name] = route
            
            print(f"   📍 Found {len(matches)} route-function pairs")
            
            # Show some examples
            for i, (route, func_name) in enumerate(matches[:10]):
                print(f"      {func_name} -> {route}")
            
            # 2. Fix common endpoint mismatches
            endpoint_fixes = {
                'SInteractions': 'PInteractions',
                'itc_exchange': 'aia_exchange',
                'personalized': 'frontpage',
                'musicchainitc': 'musicchainiThree'
            }
            
            print(f"\n📋 Applying endpoint fixes...")
            
            # 3. Fix all templates
            templates_dir = '/root/MusicChain-iThree/musicchaini3/templates'
            
            if os.path.exists(templates_dir):
                for template_file in os.listdir(templates_dir):
                    if template_file.endswith('.html'):
                        template_path = os.path.join(templates_dir, template_file)
                        
                        try:
                            with open(template_path, 'r') as f:
                                template_content = f.read()
                            
                            original_content = template_content
                            needs_fix = False
                            
                            # Fix all endpoint mismatches
                            for wrong_endpoint, correct_endpoint in endpoint_fixes.items():
                                # Check if wrong endpoint exists in template
                                if f"url_for('{wrong_endpoint}'" in template_content:
                                    # Find the correct route
                                    if correct_endpoint in endpoint_map:
                                        correct_route = endpoint_map[correct_endpoint]
                                        template_content = template_content.replace(
                                            f"url_for('{wrong_endpoint}'",
                                            f"'{correct_route}'"
                                        )
                                        needs_fix = True
                                        print(f"   ✅ Fixed {wrong_endpoint} -> {correct_route} in {template_file}")
                                    else:
                                        # Try to find similar endpoint
                                        similar_endpoints = [ep for ep in endpoint_map.keys() if correct_endpoint.lower() in ep.lower()]
                                        if similar_endpoints:
                                            correct_route = endpoint_map[similar_endpoints[0]]
                                            template_content = template_content.replace(
                                                f"url_for('{wrong_endpoint}'",
                                                f"'{correct_route}'"
                                            )
                                            needs_fix = True
                                            print(f"   ✅ Fixed {wrong_endpoint} -> {correct_route} (similar) in {template_file}")
                            
                            # Also fix any url_for calls with parameters that might be wrong
                            # Pattern to find url_for calls with parameters
                            url_for_param_pattern = r"url_for\('([^']+)',\s*([^)]+)\)"
                            param_matches = re.findall(url_for_param_pattern, template_content)
                            
                            for endpoint, params in param_matches:
                                if endpoint in endpoint_fixes:
                                    correct_endpoint = endpoint_fixes[endpoint]
                                    if correct_endpoint in endpoint_map:
                                        correct_route = endpoint_map[correct_endpoint]
                                        old_call = f"url_for('{endpoint}', {params})"
                                        new_call = f"'{correct_route}'"
                                        template_content = template_content.replace(old_call, new_call)
                                        needs_fix = True
                                        print(f"   ✅ Fixed param call {endpoint} -> {correct_route} in {template_file}")
                            
                            if needs_fix:
                                with open(template_path, 'w') as f:
                                    f.write(template_content)
                        
                        except Exception as e:
                            print(f"   ❌ Error processing {template_file}: {e}")
            
            print(f"\n🎉 Fingerprint-based endpoint fixes completed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test Analytics: http://152.53.122.73:5000/analytics")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

def main():
    fingerprint_fix_endpoints()

if __name__ == "__main__":
    main()
