#!/usr/bin/env python3
"""
Restore the original working structure - single app.py approach
"""

import pymysql
import sys
import os

def restore_working_structure():
    """Restore the original working app structure"""
    
    print("🔧 Restoring Original Working Structure")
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
            # 1. Update wsgi.py to use app.py directly (like the original)
            wsgi_path = '/root/MusicChain-iThree/musicchaini3/wsgi.py'
            
            original_wsgi = '''import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Import app directly (original working structure)
from app import app

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
'''
            
            with open(wsgi_path, 'w') as f:
                f.write(original_wsgi)
            
            print("   ✅ Restored original wsgi.py structure")
            
            # 2. Add app object to app.py (like the original)
            app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            
            with open(app_path, 'r') as f:
                app_content = f.read()
            
            # Check if app object exists
            if 'app = Flask(' in app_content:
                print("   ✅ Flask app already exists in app.py")
            else:
                # Add Flask app creation at the end
                app_creation = '''

# --- Flask App Creation (Original Structure) ---
from flask import Flask
from extensions import db, bcrypt, login_manager, mail, cors, migrate, session, cache, talisman
from blueprint_files.config import Config

app = Flask(__name__)
app.config.from_object(Config)

# Initialize extensions
db.init_app(app)
bcrypt.init_app(app)
login_manager.init_app(app)
mail.init_app(app)
cors.init_app(app)
migrate.init_app(app, db)
session.init_app(app)
cache.init_app(app)
talisman.init_app(app)

# Create tables
with app.app_context():
    db.create_all()
'''
                
                # Add app creation at the end
                new_app_content = app_content + app_creation
                
                with open(app_path, 'w') as f:
                    f.write(new_app_content)
                
                print("   ✅ Added Flask app creation to app.py")
            
            # 3. Update Flask CLI to use app.py directly
            # Create a simple .env file or update environment
            env_content = '''FLASK_APP=app.py
FLASK_ENV=development
'''
            
            with open('/root/MusicChain-iThree/musicchaini3/.env', 'w') as f:
                f.write(env_content)
            
            print("   ✅ Created .env file with FLASK_APP=app.py")
            
            print(f"\n🎉 Original working structure restored!")
            print(f"🚀 Now run Flask app with:")
            print(f"   export FLASK_APP=app.py")
            print(f"   flask run --debug")
            print(f"🌐 Or simply:")
            print(f"   python app.py")
            print(f"🌐 Test: http://152.53.122.73:5000")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    restore_working_structure()
