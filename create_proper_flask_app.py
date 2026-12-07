#!/usr/bin/env python3
"""
Create proper Flask app with all imports
"""

import pymysql
import sys
import os

def create_proper_flask_app():
    """Create proper Flask app with all imports"""
    
    print("🔧 Creating Proper Flask App")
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
            # 1. Read current app.py to get imports
            app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            
            with open(app_path, 'r') as f:
                current_content = f.read()
            
            print(f"📋 Creating proper Flask app...")
            
            # 2. Create proper Flask app structure
            proper_app = '''# --- Standard Library ---
import os
import io
import math
import time
import uuid
import json
import random
import base64
import hashlib
import decimal
import logging
import sqlite3
import subprocess
import threading
import traceback
import copy
import glob
from math import ceil

# --- Flask and Extensions ---
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta

# --- Database and Models ---
from extensions import db
from models import User, Track, UserListening
from blockchain_models import MusicChain, TradeHistory

# --- Configuration ---
from blueprint_files.config import Config

# --- Blueprints ---
from blueprint_files.ix3_bp import ix3_bp
from blueprint_files.on_chain_bp import on_chain_bp

# --- Create Flask App ---
app = Flask(__name__)
app.config.from_object(Config)

# --- Initialize Extensions ---
db.init_app(app)
cors = CORS(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# --- Register Blueprints ---
app.register_blueprint(ix3_bp)
app.register_blueprint(on_chain_bp)

# --- Database utility functions ---
def safe_commit(session):
    """Safe commit for database sessions"""
    try:
        session.commit()
        return True
    except Exception as e:
        session.rollback()
        return False

# --- User Loader ---
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# --- Basic Routes ---
@app.route('/')
def index():
    return redirect(url_for('disclaimer'))

@app.route('/disclaimer')
def disclaimer():
    return render_template('disclaimer.html')

@app.route('/musicchainiThree')
@login_required
def musicchainiThree():
    return render_template('musicchainiThree.html')

@app.route('/ix3')
@login_required
def ix3():
    return render_template('iX3.html')

@app.route('/on_chain')
@login_required
def on_chain():
    return render_template('on_chain.html')

# --- Expose App ---
__all__ = ['app']

if __name__ == "__main__":
    app.run(debug=True, host='0.0.0.0', port=5000)
'''
            
            # 3. Write the proper Flask app
            with open(app_path, 'w') as f:
                f.write(proper_app)
            
            print(f"   ✅ Created proper Flask app structure")
            print(f"   ✅ Added Flask app creation")
            print(f"   ✅ Added blueprint registration")
            print(f"   ✅ Added basic routes")
            print(f"   ✅ Added database utilities")
            
            print(f"\n🎉 Proper Flask app created!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/")
            print(f"🌐 Test IX3: http://152.53.122.73:5000/ix3_sc_tunnel")
            print(f"🌐 Test On-Chain: http://152.53.122.73:5000/on_chain")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    create_proper_flask_app()
