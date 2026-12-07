#!/usr/bin/env python3
"""
Fix blueprint imports and registration
"""

import pymysql
import sys
import os

def fix_blueprint_imports():
    """Fix blueprint imports and registration"""
    
    print("🔧 Fixing Blueprint Imports and Registration")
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
            
            print(f"📋 Adding blueprint imports...")
            
            # 2. Remove the broken blueprint registration first
            lines = app_content.split('\n')
            fixed_lines = []
            
            for line in lines:
                # Skip the broken registration lines
                if 'app.register_blueprint(ix3_bp)' in line or 'app.register_blueprint(on_chain_bp)' in line:
                    continue
                fixed_lines.append(line)
            
            app_content = '\n'.join(fixed_lines)
            
            # 3. Add imports after other imports
            if 'from blueprint_files.ix3_bp import ix3_bp' not in app_content:
                lines = app_content.split('\n')
                fixed_lines = []
                
                for line in lines:
                    fixed_lines.append(line)
                    
                    # Add blueprint imports after other imports
                    if 'from extensions import db' in line:
                        fixed_lines.extend([
                            'from blueprint_files.ix3_bp import ix3_bp',
                            'from blueprint_files.on_chain_bp import on_chain_bp',
                            ''
                        ])
                        print(f"   ✅ Added blueprint imports")
                        break
                
                app_content = '\n'.join(fixed_lines)
            
            # 4. Add blueprint registration after app creation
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
            
            # Write the fixed app.py
            with open(app_path, 'w') as f:
                f.write('\n'.join(fixed_lines))
            
            print(f"\n🎉 Blueprint imports and registration fixed!")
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
    fix_blueprint_imports()
