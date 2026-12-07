#!/usr/bin/env python3
"""
Fix blueprint registration order - register after app creation
"""

import pymysql
import sys
import os

def fix_blueprint_order():
    """Fix blueprint registration order"""
    
    print("🔧 Fixing Blueprint Registration Order")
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
            
            print(f"📋 Fixing blueprint registration order...")
            
            # 2. Remove blueprint registrations from imports section
            lines = app_content.split('\n')
            fixed_lines = []
            blueprint_registrations = []
            in_import_section = True
            
            for line in lines:
                # Collect blueprint registrations but don't add them yet
                if 'app.register_blueprint(' in line:
                    blueprint_registrations.append(line)
                    print(f"   Collecting: {line.strip()}")
                    continue
                
                fixed_lines.append(line)
                
                # Mark end of import section
                if line.startswith('# --- Register Critical Blueprints ---'):
                    in_import_section = False
                    # Skip the registration lines for now
                    continue
                elif in_import_section and line.strip() == '' and blueprint_registrations:
                    # We're at the end of imports, add registrations after app creation
                    in_import_section = False
            
            # 3. Find where app is created and add registrations after it
            final_lines = []
            app_created = False
            
            for line in fixed_lines:
                final_lines.append(line)
                
                # Add blueprint registrations right after app creation
                if 'app = Flask(' in line and not app_created:
                    app_created = True
                    # Add a few more lines to ensure app is fully initialized
                    continue
                elif app_created and line.strip() == '' and blueprint_registrations:
                    final_lines.extend([
                        '',
                        '# --- Register Critical Blueprints ---',
                    ])
                    final_lines.extend(blueprint_registrations)
                    final_lines.extend(['', ''])
                    blueprint_registrations = []  # Clear after adding
                    print(f"   ✅ Added {len(blueprint_registrations)} blueprint registrations after app creation")
                    break
            
            # 4. Write the fixed app.py
            with open(app_path, 'w') as f:
                f.write('\n'.join(final_lines))
            
            print(f"   ✅ Fixed blueprint registration order")
            
            print(f"\n🎉 Blueprint registration order fixed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_blueprint_order()
