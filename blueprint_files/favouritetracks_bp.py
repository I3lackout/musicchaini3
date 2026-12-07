from flask import Blueprint, render_template, session
from flask_login import  current_user

favouritetracks_bp = Blueprint('favouritetracks', __name__)



import os
import sqlite3
# Specify the directory where you want to store the database file
database_directory = os.environ.get('DATABASE_DIRECTORY', os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'database'))

# Ensure the directory exists, create if it doesn't
os.makedirs(database_directory, exist_ok=True)

# Specify the file path for the database
database_file = os.path.join(database_directory, "favouritetracks.db")