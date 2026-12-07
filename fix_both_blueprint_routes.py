#!/usr/bin/env python3
"""
Fix both IX3 and On-Chain blueprint routes
"""

import pymysql
import sys
import os

def fix_both_blueprint_routes():
    """Fix both IX3 and On-Chain blueprint routes"""
    
    print("🔧 Fixing Both Blueprint Routes")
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
            # 1. Check if blueprints are registered in app.py
            app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            
            with open(app_path, 'r') as f:
                app_content = f.read()
            
            print(f"📋 Checking blueprint registration...")
            
            # 2. Add blueprint imports if missing
            if 'from blueprint_files.ix3_bp import ix3_bp' not in app_content:
                lines = app_content.split('\n')
                fixed_lines = []
                
                for line in lines:
                    fixed_lines.append(line)
                    
                    # Add blueprint imports after other imports
                    if 'from blueprint_files.config import Config' in line:
                        fixed_lines.extend([
                            'from blueprint_files.ix3_bp import ix3_bp',
                            'from blueprint_files.on_chain_bp import on_chain_bp',
                            ''
                        ])
                        print(f"   ✅ Added blueprint imports")
                        break
                
                app_content = '\n'.join(fixed_lines)
            
            # 3. Register blueprints if missing
            if 'app.register_blueprint(ix3_bp)' not in app_content:
                lines = app_content.split('\n')
                fixed_lines = []
                
                for line in lines:
                    fixed_lines.append(line)
                    
                    # Add blueprint registration after app creation
                    if 'app = Flask(__name__)' in line:
                        fixed_lines.extend([
                            '',
                            '# Register blueprints',
                            'app.register_blueprint(ix3_bp)',
                            'app.register_blueprint(on_chain_bp)',
                            ''
                        ])
                        print(f"   ✅ Added blueprint registration")
                        break
                
                app_content = '\n'.join(fixed_lines)
            
            # Write the fixed app.py
            with open(app_path, 'w') as f:
                f.write(app_content)
            
            # 4. Fix template references to use correct URLs
            template_path = '/root/MusicChain-iThree/musicchaini3/templates/base.html'
            
            with open(template_path, 'r') as f:
                template_content = f.read()
            
            print(f"📋 Fixing template references...")
            
            # Fix IX3 and On-Chain template references
            fixed_template = template_content
            
            if "url_for('ix3_bp.ix3')" in template_content:
                fixed_template = fixed_template.replace(
                    "url_for('ix3_bp.ix3')",
                    "'/ix3_sc_tunnel'"
                )
                print(f"   ✅ Fixed IX3 template reference")
            
            if "url_for('on_chain_bp.on_chain')" in template_content:
                fixed_template = fixed_template.replace(
                    "url_for('on_chain_bp.on_chain')",
                    "'/on_chain'"
                )
                print(f"   ✅ Fixed On-Chain template reference")
            
            # Write the fixed template
            with open(template_path, 'w') as f:
                f.write(fixed_template)
            
            # 5. Check if blueprint files exist and have the right functions
            ix3_bp_path = '/root/MusicChain-iThree/musicchaini3/blueprint_files/ix3_bp.py'
            onchain_bp_path = '/root/MusicChain-iThree/musicchaini3/blueprint_files/on_chain_bp.py'
            
            print(f"📋 Checking blueprint functions...")
            
            # Check IX3 blueprint for ix3 function
            with open(ix3_bp_path, 'r') as f:
                ix3_content = f.read()
            
            if '@ix3_bp.route(\'/\')' not in ix3_content and '@ix3_bp.route(\'/ix3\')' not in ix3_content:
                print(f"   ⚠️ IX3 blueprint missing route function")
            
            # Check On-Chain blueprint for on_chain function
            with open(onchain_bp_path, 'r') as f:
                onchain_content = f.read()
            
            if '@on_chain_bp.route(\'/\')' not in onchain_content and '@on_chain_bp.route(\'/on_chain\')' not in onchain_content:
                print(f"   ⚠️ On-Chain blueprint missing route function")
            
            print(f"\n🎉 Both blueprint routes fix completed!")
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
    fix_both_blueprint_routes()
