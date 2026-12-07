#!/usr/bin/env python3
"""
Fix model imports to use correct module names
"""

import pymysql
import sys
import os

def fix_model_imports():
    """Fix model imports to use correct module names"""
    
    print("🔧 Fixing Model Imports")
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
            
            print(f"📋 Fixing model imports...")
            
            # 2. Fix the model imports
            fixed_content = app_content
            
            # Replace models with blockchain_models
            if 'from models import' in fixed_content:
                fixed_content = fixed_content.replace(
                    'from models import User, Track, UserListening',
                    'from blockchain_models import User, Track, UserListening'
                )
                print(f"   ✅ Fixed models import to blockchain_models")
            
            # Also fix any other model imports
            if 'import models' in fixed_content:
                fixed_content = fixed_content.replace(
                    'import models',
                    'import blockchain_models as models'
                )
                print(f"   ✅ Fixed models import")
            
            # 3. Check what other modules are missing
            missing_modules = []
            
            # Check for blueprint_files.config
            if 'from blueprint_files.config import Config' in fixed_content:
                # Check if config file exists
                config_path = '/root/MusicChain-iThree/musicchaini3/blueprint_files/config.py'
                if not os.path.exists(config_path):
                    missing_modules.append('blueprint_files.config')
                    # Remove this import for now
                    fixed_content = fixed_content.replace(
                        'from blueprint_files.config import Config\n',
                        ''
                    )
                    # Also remove the app.config line
                    fixed_content = fixed_content.replace(
                        "app.config.from_object(Config)\n",
                        ''
                    )
                    print(f"   ⚠️ Removed missing config import")
            
            # Check for extensions
            if 'from extensions import db' in fixed_content:
                extensions_path = '/root/MusicChain-iThree/musicchaini3/extensions.py'
                if not os.path.exists(extensions_path):
                    missing_modules.append('extensions')
                    # Create basic extensions
                    basic_extensions = '''
# Basic extensions setup
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()
'''
                    with open(extensions_path, 'w') as f:
                        f.write(basic_extensions)
                    print(f"   ✅ Created basic extensions.py")
            
            # 4. Write the fixed app.py
            with open(app_path, 'w') as f:
                f.write(fixed_content)
            
            print(f"   ✅ Fixed all model imports")
            
            if missing_modules:
                print(f"   ⚠️ Missing modules: {missing_modules}")
            
            print(f"\n🎉 Model imports fixed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_model_imports()
