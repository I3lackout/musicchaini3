from flask import Blueprint, render_template, session
from flask_login import  current_user

notifications_bp = Blueprint('notifications', __name__)

@notifications_bp.route("/notifications/") 
def notifications():
    title = "MusicChain-Notifications"
    user_status = session.get('user_status')
    if current_user.is_authenticated:
        user = current_user
        return render_template('notifications.html', title=title, user=user, user_status=user_status)
    return render_template('manuel1.html', title=title, user=None, user_status=user_status)


import os
import sqlite3
# Specify the directory where you want to store the database file
database_directory = "C:/Users/I3lac/MusicChain/McC_admin"

# Ensure the directory exists, create if it doesn't
os.makedirs(database_directory, exist_ok=True)

# Specify the file path for the database
database_file = os.path.join(database_directory, "more.db")

try: 
    conn = sqlite3.connect(database_file) 
    print(f"Database {database_file} formed.")

    cursor = conn.cursor()

    # Delete Table for not having the same Table multiplied in the Storage
    cursor.execute('DROP TABLE IF EXISTS more_Data')

    # Create the table (if it doesn't exist)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS more_Data (
            id INTEGER PRIMARY KEY,
            created TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            title TEXT NOT NULL,
            pagename TEXT NOT NULL,
            author_metadata TEXT NOT NULL,
            layout TEXT NOT NULL,
            tag TEXT NOT NULL,
            status TEXT NOT NULL,
            page_version REAL NOT NULL,
            page_relationship TEXT NOT NULL,
            permission TEXT NOT NULL,
            analytics TEXT NOT NULL,
            custom_fields TEXT NOT NULL,
            page_revision TEXT NOT NULL,
            thumbnails TEXT NOT NULL,
            comments TEXT NOT NULL,
            SEO TEXT NOT NULL,
            redirects TEXT NOT NULL,
            languages TEXT NOT NULL,
            exportimport TEXT NOT NULL,
            downloads TEXT NOT NULL
        )
    ''')

    id = '012'
    created = '2024-04-19'
    title = 'more'
    pagename = 'more'
    author_metadata = 'author: I3lackout'
    layout = 'inherited from base'
    tag = 'Nav-1-Page'
    status = 'published (no content)'
    page_version = 0.5  # Convert to numeric
    page_relationship = 'inherited base:Nav-1-Page'
    permission = 'only Admin has permission to change content'
    analytics = 'for Admin-Dashboard'
    custom_fields = 'custom-fields & metadata = ?'
    page_revision = 'content = ?'
    thumbnails = 'more_tn'
    comments = 'comment-section'
    SEO = 'SEO-Section'
    redirects = 'redirection-rules'
    languages = 'english'
    exportimport = 'export | import'
    downloads = 'download-section'

    cursor.execute('''
        INSERT INTO more_Data
        (id, created, title, pagename, author_metadata, layout, tag, status, 
        page_version, page_relationship, permission, analytics, custom_fields, 
        page_revision, thumbnails, comments, SEO, redirects, languages, exportimport, downloads) 
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (id, created, title, pagename, author_metadata, layout, tag, status, 
          page_version, page_relationship, permission, analytics, custom_fields, 
          page_revision, thumbnails, comments, SEO, redirects, languages, exportimport, downloads))

    conn.commit()
    conn.close()  # Close the connection
except sqlite3.Error as e:
    print(f"Error: {e}")
    conn.rollback()
    conn.close()  # Close the connection