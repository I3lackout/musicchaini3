from flask import Blueprint, render_template, session
from flask_login import  current_user
from blueprint_files.db_paths import get_database_directory

partnership_bp = Blueprint('partnership', __name__)

@partnership_bp.route("/partnership/") 
def partnership():
    title = "MusicChain-Partnership"
    user_status = session.get('user_status')
    if current_user.is_authenticated:
        user = current_user
        return render_template('partnership.html', title=title, user=user, user_status=user_status)
    return render_template('manuel1.html', title=title, user=None, user_status=user_status)

import os
import sqlite3
# Specify the directory where you want to store the database file
database_directory = get_database_directory()

# Ensure the directory exists, create if it doesn't
os.makedirs(database_directory, exist_ok=True)

# Specify the file path for the database
database_file = os.path.join(database_directory, "partnership.db")