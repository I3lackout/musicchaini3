#!/usr/bin/env python3
"""
Create backup and fix IX3/On-Chain links
"""

import pymysql
import sys
import os
from datetime import datetime

def create_backup_and_fix_links():
    """Create backup and fix IX3/On-Chain links"""
    
    print("🔧 Create Backup and Fix IX3/On-Chain Links")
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
            # 1. Create backup of current working app
            timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
            backup_dir = f'/root/MusicChain-iThree/musicchaini3/backups/{timestamp}'
            
            os.makedirs(backup_dir, exist_ok=True)
            
            app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            backup_app_path = os.path.join(backup_dir, 'app.py')
            
            with open(app_path, 'r') as f:
                app_content = f.read()
            
            with open(backup_app_path, 'w') as f:
                f.write(app_content)
            
            print(f"📋 Created backup: {backup_app_path}")
            
            # 2. Fix template links for IX3 and On-Chain
            template_path = '/root/MusicChain-iThree/musicchaini3/templates/base.html'
            
            with open(template_path, 'r') as f:
                template_content = f.read()
            
            print(f"📋 Fixing IX3 and On-Chain links...")
            
            # Fix the template links to use correct URLs
            fixed_template = template_content
            
            # Fix IX3 link to use /ix3_sc_tunnel prefix
            if "url_for('ix3_bp.ix3')" in fixed_template:
                fixed_template = fixed_template.replace(
                    "url_for('ix3_bp.ix3')",
                    "'/ix3_sc_tunnel'"
                )
                print(f"   ✅ Fixed IX3 link to /ix3_sc_tunnel")
            
            # Fix On-Chain link to use /on_chain prefix  
            if "url_for('on_chain_bp.on_chain')" in fixed_template:
                fixed_template = fixed_template.replace(
                    "url_for('on_chain_bp.on_chain')",
                    "'/on_chain'"
                )
                print(f"   ✅ Fixed On-Chain link to /on_chain")
            
            # Also check for other variations
            if "url_for('ix3')" in fixed_template:
                fixed_template = fixed_template.replace(
                    "url_for('ix3')",
                    "'/ix3_sc_tunnel'"
                )
                print(f"   ✅ Fixed ix3 url_for to /ix3_sc_tunnel")
            
            if "url_for('on_chain')" in fixed_template:
                fixed_template = fixed_template.replace(
                    "url_for('on_chain')",
                    "'/on_chain'"
                )
                print(f"   ✅ Fixed on_chain url_for to /on_chain")
            
            # Write the fixed template
            with open(template_path, 'w') as f:
                f.write(fixed_template)
            
            # 3. Check if blueprints are properly registered
            if 'from blueprint_files.ix3_bp import ix3_bp' in app_content:
                print(f"   ✅ IX3 blueprint imported")
            else:
                print(f"   ⚠️ IX3 blueprint import not found")
            
            if 'from blueprint_files.on_chain_bp import on_chain_bp' in app_content:
                print(f"   ✅ On-Chain blueprint imported")
            else:
                print(f"   ⚠️ On-Chain blueprint import not found")
            
            if 'app.register_blueprint(ix3_bp)' in app_content:
                print(f"   ✅ IX3 blueprint registered")
            else:
                print(f"   ⚠️ IX3 blueprint registration not found")
            
            if 'app.register_blueprint(on_chain_bp)' in app_content:
                print(f"   ✅ On-Chain blueprint registered")
            else:
                print(f"   ⚠️ On-Chain blueprint registration not found")
            
            print(f"\n🎉 Backup created and links fixed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test IX3: http://152.53.122.73:5000/ix3_sc_tunnel")
            print(f"🌐 Test On-Chain: http://152.53.122.73:5000/on_chain")
            print(f"🌐 Test main: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

def main():
    create_backup_and_fix_links()

if __name__ == "__main__":
    main()
