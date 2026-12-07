#!/usr/bin/env python3
"""
Restore app from backup and add blueprints properly
"""

import pymysql
import sys
import os

def restore_and_add_blueprints():
    """Restore app from backup and add blueprints properly"""
    
    print("🔧 Restore App and Add Blueprints Properly")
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
            # 1. Restore from backup first
            backup_path = '/root/MusicChain-iThree/musicchaini3/backups/2025-10-31_11-58-28/app.py'
            
            if os.path.exists(backup_path):
                print(f"📋 Restoring from backup...")
                
                with open(backup_path, 'r') as f:
                    backup_content = f.read()
                
                current_app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
                
                with open(current_app_path, 'w') as f:
                    f.write(backup_content)
                
                print(f"   ✅ Restored app from backup")
            
            # 2. Now add blueprint imports properly
            app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            
            with open(app_path, 'r') as f:
                app_content = f.read()
            
            print(f"📋 Adding blueprint imports...")
            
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
            
            print(f"\n🎉 App restored and blueprints added!")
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
    restore_and_add_blueprints()
