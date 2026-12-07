#!/usr/bin/env python3
"""
Check current routing setup
"""

import pymysql
import sys
import os

def check_current_routing():
    """Check current routing setup"""
    
    print("🔧 Checking Current Routing")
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
            # 1. Read app.py
            app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            
            with open(app_path, 'r') as f:
                app_content = f.read()
            
            print(f"📋 Checking current routing setup...")
            
            # 2. Check what routes are defined
            lines = app_content.split('\n')
            
            # Find all routes
            routes = []
            for i, line in enumerate(lines):
                if '@app.route(' in line:
                    # Extract route path
                    start = line.find('@app.route(') + 1
                    end = line.find(')', start)
                    if end > start:
                        route = line[start:end+1]
                        routes.append(route)
                        print(f"   🛣️ Route {len(routes)}: {route}")
            
            # 3. Check main route specifically
            main_route_found = False
            index_function_found = False
            
            for i, line in enumerate(lines):
                if '@app.route(\'/\')' in line:
                    main_route_found = True
                    print(f"   ✅ Main route found at line {i+1}")
                    
                    # Look for the index function
                    for j in range(i, min(i+10, len(lines))):
                        if 'def index():' in lines[j]:
                            index_function_found = True
                            print(f"   ✅ Index function found at line {j+1}")
                            
                            # Check what it returns
                            for k in range(j, min(j+5, len(lines))):
                                if 'return' in lines[k]:
                                    if 'redirect(' in lines[k]:
                                        print(f"   🔄 Main route redirects to: {lines[k].strip()}")
                                    elif 'render_template(' in lines[k]:
                                        print(f"   📄 Main route renders: {lines[k].strip()}")
                                    break
                            break
            
            # 4. Check for disclaimer route
            disclaimer_route_found = False
            for i, line in enumerate(lines):
                if '@app.route(\'/disclaimer\')' in line:
                    disclaimer_route_found = True
                    print(f"   ✅ Disclaimer route found at line {i+1}")
            
            print(f"\n📊 Routing Summary:")
            print(f"   Main route found: {main_route_found}")
            print(f"   Index function found: {index_function_found}")
            print(f"   Disclaimer route found: {disclaimer_route_found}")
            print(f"   Total routes found: {len(routes)}")
            
            if main_route_found and index_function_found:
                print(f"\n🎯 Recommendation: Main route is working correctly")
            elif main_route_found and not index_function_found:
                print(f"\n❌ Issue: Main route exists but no index function")
            else:
                print(f"\n❌ Issue: Main route not found")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    check_current_routing()
