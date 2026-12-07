from flask import Blueprint, render_template, session, flash
from flask_login import current_user, login_required
from datetime import datetime, timezone, timedelta
import decimal
from app import db, perform_resource_generation

cash_bp = Blueprint('cash', __name__)

@cash_bp.route("/cash/")
@login_required
def cash():
    title = "MusicChain-Cash"
    user = current_user
    user_status = session.get('user_status')
    now = datetime.utcnow()

    # 🌀 Perform generation logic
    changes_made = perform_resource_generation(user, now)

    if changes_made:
        db.session.commit()

    # ⬇️ Pull updated balances AFTER generation
    user_data = {
        'mccc_balance': user.mccc_balance,
        'itc_balance': user.itc_balance,
        'balance': user.balance,
        'pinteraction_balance': user.pinteraction_balance,
        'tinteraction_balance': user.tinteraction_balance,
        'fuel_balance': user.fuel_balance,
        'gas_balance': user.gas_balance
    }

    return render_template('cash.html',
                           title=title,
                           user=user,
                           user_status=user_status,
                           user_data=user_data,
                           decimal=decimal)


import os
import sqlite3
# Specify the directory where you want to store the database file
database_directory = os.environ.get('DATABASE_DIRECTORY', os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'database'))

# Ensure the directory exists, create if it doesn't
os.makedirs(database_directory, exist_ok=True)

# Specify the file path for the database
database_file = os.path.join(database_directory, "cash.db")

try: 
    conn = sqlite3.connect(database_file) 
    print(f"Database {database_file} formed.")

    cursor = conn.cursor()

    # Delete Table for not having the same Table multiplied in the Storage
    cursor.execute('DROP TABLE IF EXISTS cash_Data')

    # Create the table (if it doesn't exist)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS cash_Data (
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

    id = '023'
    created = '2024-04-19'
    title = 'cash'
    pagename = 'cash'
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
    thumbnails = 'cash_tn'
    comments = 'comment-section'
    SEO = 'SEO-Section'
    redirects = 'redirection-rules'
    languages = 'english'
    exportimport = 'export | import'
    downloads = 'download-section'

    cursor.execute('''
        INSERT INTO cash_Data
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