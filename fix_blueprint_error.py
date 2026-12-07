#!/usr/bin/env python3
"""
Fix blueprint_files.bp missing error
"""

import pymysql
import sys

def fix_blueprint_error():
    """Fix the missing bp object in blueprint_files/__init__.py"""
    
    print("🔧 Fixing Blueprint Error")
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
            # 1. Read the current blueprint_files/__init__.py
            with open('/root/MusicChain-iThree/musicchaini3/blueprint_files/__init__.py', 'r') as f:
                content = f.read()
            
            print(f"📋 Current blueprint_files/__init__.py content:")
            print(f"   {content}")
            
            # 2. Create a proper bp object
            new_content = '''# blueprint_files/__init__.py

from flask import Blueprint

# Create a main blueprint for aggregated routes
bp = Blueprint('main', __name__)

# You can include any initialization code here if needed
# This file can be empty if no initialization is required
'''
            
            print(f"\n🔧 Creating bp object in blueprint_files/__init__.py...")
            
            # 3. Write the fixed file
            with open('/root/MusicChain-iThree/musicchaini3/blueprint_files/__init__.py', 'w') as f:
                f.write(new_content)
            
            print(f"   ✅ blueprint_files/__init__.py updated")
            print(f"   ✅ Created bp Blueprint object")
            
            print(f"\n🎉 Blueprint error fixed!")
            print(f"🚀 Restart Flask app to apply fixes")
            print(f"   flask run --debug")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_blueprint_error()
