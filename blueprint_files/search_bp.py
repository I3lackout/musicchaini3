from flask import Blueprint, render_template, session, current_app, redirect, url_for, request
from flask_login import current_user
import os
import sqlite3

search_bp = Blueprint('search', __name__)

def init_search_database():
    """Initialize search database within application context"""
    try:
        # Use instance directory for database
        database_directory = current_app.instance_path
        
        # Ensure directory exists, create if it doesn't
        os.makedirs(database_directory, exist_ok=True)
        
        # Specify the file path for the database
        database_file = os.path.join(database_directory, "search.db")
        
        conn = sqlite3.connect(database_file) 
        current_app.logger.info(f"Search database {database_file} created/found.")

        cursor = conn.cursor()

        # Create table (if it doesn't exist) - don't drop existing data
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS search_Data (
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

        # Check if data already exists
        cursor.execute("SELECT COUNT(*) FROM search_Data WHERE id = '005'")
        if cursor.fetchone()[0] == 0:
            id = '005'
            created = '2024-04-19'
            title = 'search'
            pagename = 'search'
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
            thumbnails = 'search_tn'
            comments = 'comment-section'
            SEO = 'SEO-Section'
            redirects = 'redirection-rules'
            languages = 'english'
            exportimport = 'export | import'
            downloads = 'download-section'

            cursor.execute('''
                INSERT INTO search_Data
                (id, created, title, pagename, author_metadata, layout, tag, status, 
                page_version, page_relationship, permission, analytics, custom_fields, 
                page_revision, thumbnails, comments, SEO, redirects, languages, exportimport, downloads) 
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (id, created, title, pagename, author_metadata, layout, tag, status, 
                  page_version, page_relationship, permission, analytics, custom_fields, 
                  page_revision, thumbnails, comments, SEO, redirects, languages, exportimport, downloads))

        conn.commit()
        conn.close()
        return True
    except sqlite3.Error as e:
        current_app.logger.error(f"Search database error: {e}")
        return False

@search_bp.route("/search/", methods=['GET'], strict_slashes=False)
def search():
    from flask import current_app
    view_fn = current_app.view_functions.get('search')
    if view_fn and view_fn != search:
        return view_fn()
    from app import search as canonical_search
    return canonical_search()