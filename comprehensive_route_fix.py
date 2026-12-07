#!/usr/bin/env python3
"""
Comprehensive route fix - scan and fix ALL route calls
"""

import pymysql
import sys
import os
import re

def comprehensive_route_fix():
    """Comprehensive route fix - scan and fix ALL route calls"""
    
    print("🔧 Comprehensive Route Fix - Scan ALL Route Calls")
    print("=" * 60)
    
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
            # 1. Read app.py and get ALL actual routes
            app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            
            with open(app_path, 'r') as f:
                app_content = f.read()
            
            print("📋 Fingerprinting ALL actual routes...")
            
            # Get all route-function pairs
            route_func_pattern = r"@app\.route\(['\"]([^'\"]+)['\"]\s*\)\s*\n\s*def\s+(\w+)\s*\("
            route_matches = re.findall(route_func_pattern, app_content)
            
            # Create comprehensive endpoint mapping
            endpoint_map = {}
            for route, func_name in route_matches:
                endpoint_map[func_name] = route
                endpoint_map[func_name.lower()] = route
                endpoint_map[func_name.replace('_', '')] = route
            
            print(f"   📍 Found {len(route_matches)} actual routes")
            
            # 2. Scan ALL templates for url_for calls
            print("\n📋 Scanning ALL templates for url_for calls...")
            
            templates_dir = '/root/MusicChain-iThree/musicchaini3/templates'
            all_url_for_calls = []
            template_files = []
            
            if os.path.exists(templates_dir):
                for template_file in os.listdir(templates_dir):
                    if template_file.endswith('.html'):
                        template_path = os.path.join(templates_dir, template_file)
                        template_files.append(template_file)
                        
                        try:
                            with open(template_path, 'r') as f:
                                template_content = f.read()
                            
                            # Find all url_for calls
                            url_for_pattern = r"url_for\(['\"]([^'\"]+)['\"]"
                            url_for_matches = re.findall(url_for_pattern, template_content)
                            
                            # Find url_for calls with parameters
                            url_for_param_pattern = r"url_for\(['\"]([^'\"]+)['\"],\s*([^)]+)\)"
                            param_matches = re.findall(url_for_param_pattern, template_content)
                            
                            for endpoint in url_for_matches:
                                all_url_for_calls.append((template_file, endpoint, None))
                            
                            for endpoint, params in param_matches:
                                all_url_for_calls.append((template_file, endpoint, params))
                        
                        except Exception as e:
                            print(f"   ❌ Error reading {template_file}: {e}")
            
            print(f"   📍 Found {len(all_url_for_calls)} url_for calls across {len(template_files)} templates")
            
            # 3. Analyze and categorize issues
            print("\n📋 Analyzing route issues...")
            
            issues_found = []
            for template_file, endpoint, params in all_url_for_calls:
                # Check if endpoint exists in our mapping
                if endpoint not in endpoint_map:
                    # Try to find similar endpoints
                    similar_endpoints = []
                    for key in endpoint_map.keys():
                        if endpoint.lower() in key.lower() or key.lower() in endpoint.lower():
                            similar_endpoints.append((key, endpoint_map[key]))
                    
                    issues_found.append({
                        'template': template_file,
                        'endpoint': endpoint,
                        'params': params,
                        'similar': similar_endpoints,
                        'issue_type': 'missing_endpoint'
                    })
            
            print(f"   📍 Found {len(issues_found)} route issues")
            
            # 4. Group issues by type
            missing_endpoints = [i for i in issues_found if i['issue_type'] == 'missing_endpoint']
            
            print(f"\n📊 Issue Summary:")
            print(f"      Missing endpoints: {len(missing_endpoints)}")
            
            # 5. Show critical issues
            if missing_endpoints:
                print(f"\n🔴 Missing Endpoint Issues:")
                for issue in missing_endpoints[:10]:  # Show first 10
                    print(f"      {issue['template']}: {issue['endpoint']}")
                    if issue['similar']:
                        print(f"         Similar: {[f'{k} -> {v}' for k, v in issue['similar'][:3]]}")
            
            # 6. Apply fixes
            print(f"\n📋 Applying comprehensive fixes...")
            
            fixes_applied = 0
            
            for template_file in template_files:
                template_path = os.path.join(templates_dir, template_file)
                
                try:
                    with open(template_path, 'r') as f:
                        template_content = f.read()
                    
                    original_content = template_content
                    needs_fix = False
                    
                    # Fix each missing endpoint
                    for issue in missing_endpoints:
                        if issue['template'] == template_file:
                            wrong_endpoint = issue['endpoint']
                            
                            # Try to find the best match
                            if issue['similar']:
                                # Use the first similar endpoint
                                best_match = issue['similar'][0][1]
                                
                                # Replace url_for call
                                if issue['params']:
                                    # With parameters
                                    old_pattern = f"url_for('{wrong_endpoint}', {issue['params']})"
                                    new_pattern = f"'{best_match}'"
                                else:
                                    # Without parameters
                                    old_pattern = f"url_for('{wrong_endpoint}')"
                                    new_pattern = f"'{best_match}'"
                                
                                template_content = template_content.replace(old_pattern, new_pattern)
                                needs_fix = True
                                fixes_applied += 1
                                print(f"   ✅ Fixed {wrong_endpoint} -> {best_match} in {template_file}")
                            else:
                                # No similar found, try common fixes
                                common_fixes = {
                                    'live_session_create': '/live_session_sia',
                                    'live_session': '/live_session',
                                    'SInteractions': '/pinteractions',
                                    'itc_exchange': '/aia/exchange',
                                    'personalized': '/frontpage',
                                    'musicchainitc': '/musicchainiThree'
                                }
                                
                                if wrong_endpoint in common_fixes:
                                    best_match = common_fixes[wrong_endpoint]
                                    
                                    if issue['params']:
                                        old_pattern = f"url_for('{wrong_endpoint}', {issue['params']})"
                                        new_pattern = f"'{best_match}'"
                                    else:
                                        old_pattern = f"url_for('{wrong_endpoint}')"
                                        new_pattern = f"'{best_match}'"
                                    
                                    template_content = template_content.replace(old_pattern, new_pattern)
                                    needs_fix = True
                                    fixes_applied += 1
                                    print(f"   ✅ Fixed {wrong_endpoint} -> {best_match} in {template_file}")
                    
                    # Write fixed template
                    if needs_fix:
                        with open(template_path, 'w') as f:
                            f.write(template_content)
                
                except Exception as e:
                    print(f"   ❌ Error fixing {template_file}: {e}")
            
            # 7. Check for musicchain listening stream relations
            print(f"\n📋 Checking musicchain listening stream relations...")
            
            # Look for listening/stream related models and relations
            listening_patterns = [
                r'class.*Listening.*Model',
                r'relationship.*listening',
                r'backref.*listening',
                r'foreign_key.*listening',
                r'user_listening',
                r'listenings_given',
                r'listenings_received'
            ]
            
            listening_issues = []
            for i, line in enumerate(app_content.split('\n')):
                for pattern in listening_patterns:
                    if re.search(pattern, line, re.IGNORECASE):
                        # Check for potential relation issues
                        if any(issue in line for issue in ['None', 'null', 'missing', 'wrong']):
                            listening_issues.append((i+1, line.strip()))
            
            if listening_issues:
                print(f"   🔴 Listening relation issues found:")
                for line_num, line in listening_issues[:5]:
                    print(f"      Line {line_num}: {line[:100]}...")
            
            print(f"\n🎉 Comprehensive route fix completed!")
            print(f"📊 Summary:")
            print(f"      Total routes found: {len(route_matches)}")
            print(f"      Total url_for calls: {len(all_url_for_calls)}")
            print(f"      Issues found: {len(issues_found)}")
            print(f"      Fixes applied: {fixes_applied}")
            print(f"      Listening issues: {len(listening_issues)}")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

def main():
    comprehensive_route_fix()

if __name__ == "__main__":
    main()
