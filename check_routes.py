#!/usr/bin/env python3
"""
Check available routes in the MusicChain app
"""

import pymysql
import sys
import os

def check_routes():
    """Check what routes are available"""
    
    print("🔧 Checking Available Routes")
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
            # 1. Read app.py to check what routes are defined
            app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            
            with open(app_path, 'r') as f:
                app_content = f.read()
            
            print(f"📋 Checking available routes in app.py...")
            
            # 2. Find all @app.route decorators
            lines = app_content.split('\n')
            routes = []
            
            for i, line in enumerate(lines):
                if '@app.route(' in line:
                    # Extract the route
                    start = line.find('@app.route(') + len('@app.route(')
                    end = line.find(')', start)
                    if end > start:
                        route = line[start+1:end]
                        routes.append(route)
                        print(f"   ✅ Route: {route}")
            
            print(f"\n📊 Found {len(routes)} routes")
            
            # 3. Check for main route
            if '/' in routes:
                print(f"✅ Main route '/' found")
            else:
                print(f"❌ Main route '/' missing")
            
            # 4. Suggest available URLs
            print(f"\n🌐 Available URLs:")
            print(f"   http://152.53.122.73:5000/")
            for route in routes:
                if route != '/':
                    print(f"   http://152.53.122.73:5000{route}")
            
            print(f"\n🎯 Try these URLs:")
            print(f"   http://152.53.122.73:5000/ (main page)")
            print(f"   http://152.53.122.73:5000/frontpage")
            print(f"   http://152.53.122.73:5000/I3lockchain")
            print(f"   http://152.53.122.73:5000/musicchainiThree")
            print(f"   http://152.53.122.73:5000/ix3")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    check_routes()
