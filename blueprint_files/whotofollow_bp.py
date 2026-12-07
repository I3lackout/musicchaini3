from flask import Blueprint, render_template, session
from flask_login import  current_user

whotofollow_bp = Blueprint('whotofollow', __name__)

@whotofollow_bp.route("/whotofollow/") 
def whotofollow():
    title = "MusicChain-WhoToFollow"
    user_status = session.get('user_status')
    if current_user.is_authenticated:
        user = current_user
        return render_template('whotofollow.html', title=title, user=user, user_status=user_status)
    return render_template('manuel1.html', title=title, user=None, user_status=user_status)

import os
import sqlite3
# Specify the directory where you want to store the database file
database_directory = os.environ.get('DATABASE_DIRECTORY', os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'database'))

# Ensure the directory exists, create if it doesn't
os.makedirs(database_directory, exist_ok=True)

# Specify the file path for the database
database_file = os.path.join(database_directory, "whotofollow.db")