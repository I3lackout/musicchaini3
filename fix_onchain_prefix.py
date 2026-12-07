#!/usr/bin/env python3
"""
Fix on-chain prefix issue
"""

import pymysql
import sys
import os

def fix_onchain_prefix():
    """Fix on-chain prefix issue"""
    
    print("🔧 Fixing On-Chain Prefix Issue")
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
            # 1. Check for on-chain blueprint
            blueprint_dir = '/root/MusicChain-iThree/musicchaini3/blueprint_files'
            
            print(f"📋 Checking for on-chain blueprint...")
            
            # 2. Look for on-chain related blueprints
            onchain_prefix = '/on_chain'
            found_blueprint = False
            
            for filename in os.listdir(blueprint_dir):
                if filename.endswith('.py') and 'onchain' in filename.lower() or 'chain' in filename.lower():
                    blueprint_path = os.path.join(blueprint_dir, filename)
                    
                    with open(blueprint_path, 'r') as f:
                        blueprint_content = f.read()
                    
                    if 'Blueprint(' in blueprint_content:
                        import re
                        match = re.search(r'url_prefix="([^"]+)"', blueprint_content)
                        if match:
                            onchain_prefix = match.group(1)
                            print(f"   📍 Found on-chain blueprint prefix: {onchain_prefix}")
                            found_blueprint = True
                            break
            
            # 3. Add on-chain route to app.py
            app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            
            with open(app_path, 'r') as f:
                app_content = f.read()
            
            print(f"📋 Adding on-chain route...")
            
            # Add route for on-chain
            if f"@app.route('{onchain_prefix}')" not in app_content:
                lines = app_content.split('\n')
                fixed_lines = []
                
                for line in lines:
                    fixed_lines.append(line)
                    
                    # Add on-chain route after other routes
                    if '@app.route(\'/ix3\')' in line:
                        fixed_lines.extend([
                            '',
                            f'@app.route(\'{onchain_prefix}\')',
                            '@login_required',
                            'def on_chain():',
                            '    """On-Chain page"""',
                            '    from flask import render_template',
                            '    return render_template(\'on_chain.html\')',
                            ''
                        ])
                        print(f"   ✅ Added on-chain route")
                        break
                
                # Write the fixed app.py
                with open(app_path, 'w') as f:
                    f.write('\n'.join(fixed_lines))
            
            # 4. Also check template references
            template_path = '/root/MusicChain-iThree/musicchaini3/templates/base.html'
            
            with open(template_path, 'r') as f:
                template_content = f.read()
            
            # Fix template references to use direct URL
            if "url_for('on_chain')" in template_content:
                fixed_template = template_content.replace(
                    "url_for('on_chain')",
                    f"'{onchain_prefix}'"
                )
                
                with open(template_path, 'w') as f:
                    f.write(fixed_template)
                
                print(f"   ✅ Fixed template reference")
            
            print(f"\n🎉 On-chain prefix fix completed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000{onchain_prefix}")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_onchain_prefix()
