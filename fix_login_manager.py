#!/usr/bin/env python3
"""
Fix missing login_manager initialization
"""

import pymysql
import sys
import os

def fix_login_manager():
    """Fix missing login_manager initialization"""
    
    print("🔧 Fixing Missing Login Manager")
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
            
            print(f"📋 Adding missing login_manager initialization...")
            
            # 2. Find where Flask extensions are initialized and add login_manager
            lines = app_content.split('\n')
            fixed_lines = []
            
            for line in lines:
                fixed_lines.append(line)
                
                # Add login_manager initialization after bcrypt
                if 'bcrypt.init_app(app)' in line:
                    fixed_lines.extend([
                        'login_manager.init_app(app)',
                        'login_manager.login_view = "login"',
                        'login_manager.session_protection = "strong"',
                        '',
                    ])
                    print(f"   ✅ Added login_manager initialization after line: {line.strip()}")
                    break
            
            # 3. Write the fixed app.py
            with open(app_path, 'w') as f:
                f.write('\n'.join(fixed_lines))
            
            print(f"   ✅ Fixed login_manager initialization")
            
            # 4. Also check if User model is imported
            if 'from models import User' not in app_content:
                print(f"📋 Adding User model import...")
                
                # Find where to add User import
                lines = app_content.split('\n')
                updated_lines = []
                
                for line in lines:
                    updated_lines.append(line)
                    
                    # Add User import after other model imports
                    if line.startswith('from blockchain_models import') and 'User' not in line:
                        updated_lines.append('from models import User')
                        print(f"   ✅ Added User model import")
                        break
                
                # Write the updated app.py
                with open(app_path, 'w') as f:
                    f.write('\n'.join(updated_lines))
            
            print(f"\n🎉 Login manager fixed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_login_manager()
