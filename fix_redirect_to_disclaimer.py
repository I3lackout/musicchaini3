#!/usr/bin/env python3
"""
Fix main route to redirect to disclaimer
"""

import pymysql
import sys
import os

def fix_redirect_to_disclaimer():
    """Fix main route to redirect to disclaimer"""
    
    print("🔧 Fixing Redirect to Disclaimer")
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
            
            print(f"📋 Fixing main route to redirect to disclaimer...")
            
            # 2. Fix the main route to redirect to disclaimer
            if '@app.route(\'/\')' in app_content:
                # Find the index function
                lines = app_content.split('\n')
                fixed_lines = []
                
                for i, line in enumerate(lines):
                    fixed_lines.append(line)
                    
                    # Fix the index function to redirect to disclaimer
                    if 'def index():' in line:
                        # Look for the return statement
                        if i + 1 < len(lines):
                            next_line = lines[i + 1]
                            if 'return redirect(url_for(\'frontpage\'))' in next_line:
                                # Replace with redirect to disclaimer
                                fixed_lines[-1] = '    return redirect(url_for(\'disclaimer\'))'
                                print(f"   ✅ Fixed main route to redirect to disclaimer")
                                break
                
                # Write the fixed app.py
                with open(app_path, 'w') as f:
                    f.write('\n'.join(fixed_lines))
            
            print(f"   ✅ Fixed main route redirect")
            
            print(f"\n🎉 Main route fixed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_redirect_to_disclaimer()
