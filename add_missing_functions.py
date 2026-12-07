#!/usr/bin/env python3
"""
Add missing functions to app.py
"""

import pymysql
import sys
import os

def add_missing_functions():
    """Add missing functions to app.py"""
    
    print("🔧 Adding Missing Functions")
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
            
            print(f"📋 Adding missing functions...")
            
            # 2. Add missing functions at the end of the file
            missing_functions = '''

# Add missing utility functions
def safe_commit(session):
    """Safe commit for database sessions"""
    try:
        session.commit()
        return True
    except Exception as e:
        session.rollback()
        return False

def safe_csrf_token():
    """Generate safe CSRF token"""
    try:
        from flask_wtf.csrf import generate_csrf
        return generate_csrf()
    except ImportError:
        # Fallback if flask_wtf is not available
        import secrets
        return secrets.token_hex(16)

def update_last_seen():
    """Update last seen timestamp"""
    from datetime import datetime
    return datetime.utcnow()

# Add missing imports
from flask_wtf.csrf import generate_csrf
'''
            
            # 3. Add the functions after the existing imports
            if 'from flask import Flask' in app_content:
                # Find where to insert the functions
                lines = app_content.split('\n')
                fixed_lines = []
                
                for line in lines:
                    fixed_lines.append(line)
                    
                    # Add missing functions after Flask imports
                    if 'from flask_login import LoginManager' in line:
                        fixed_lines.extend(missing_functions.split('\n'))
                        print(f"   ✅ Added missing functions")
                        break
                
                # Write the fixed app.py
                with open(app_path, 'w') as f:
                    f.write('\n'.join(fixed_lines))
            
            print(f"   ✅ Added missing functions to app.py")
            
            print(f"\n🎉 Missing functions added!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    add_missing_functions()
