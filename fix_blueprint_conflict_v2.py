#!/usr/bin/env python3
"""
Fix blueprint registration conflict
"""

import pymysql
import sys
import os

def fix_blueprint_conflict():
    """Fix blueprint registration conflict"""
    
    print("🔧 Fixing Blueprint Registration Conflict")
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
            
            print(f"📋 Fixing blueprint registration conflict...")
            
            # 2. Remove conflicting routes from app.py
            lines = app_content.split('\n')
            fixed_lines = []
            
            for line in lines:
                # Skip the conflicting ix3 route - let the blueprint handle it
                if '@app.route(\'/ix3\')' in line:
                    # Skip this route and the next few lines (the function definition)
                    continue
                elif 'def ix3():' in line:
                    # Skip the function definition and its body
                    continue
                elif 'return render_template(\'iX3.html\')' in line and 'ix3' in fixed_lines[-5:] if len(fixed_lines) > 5 else False:
                    # Skip the return statement for ix3
                    continue
                else:
                    fixed_lines.append(line)
            
            # 3. Also remove on_chain route if it conflicts
            final_lines = []
            skip_next = 0
            
            for i, line in enumerate(fixed_lines):
                if skip_next > 0:
                    skip_next -= 1
                    continue
                    
                # Skip on_chain route if it conflicts with blueprint
                if '@app.route(\'/on_chain\')' in line:
                    skip_next = 3  # Skip the function definition and return
                    continue
                
                final_lines.append(line)
            
            # 4. Write the fixed app.py
            with open(app_path, 'w') as f:
                f.write('\n'.join(final_lines))
            
            print(f"   ✅ Removed conflicting routes")
            print(f"   ✅ Blueprints will handle their own routes")
            
            print(f"\n🎉 Blueprint conflict fixed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test IX3: http://152.53.122.73:5000/ix3_sc_tunnel")
            print(f"🌐 Test On-Chain: http://152.53.122.73:5000/on_chain")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_blueprint_conflict()
