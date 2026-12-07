from flask import Blueprint, render_template, session, request, redirect, url_for, flash
from flask_login import current_user, login_required
import base64
import io

import pyotp
import qrcode

from extensions import db
from routes.helpers.helpers_complete import safe_commit
from routes.helpers.settings_page import render_settings_page
from blueprint_files.db_paths import get_database_directory

settings_bp = Blueprint('settings', __name__)

@settings_bp.route("/settings/")
@settings_bp.route("/settings/<int:track_id>")
@login_required
def settings(track_id=None):
    return render_settings_page(track_id)


@settings_bp.route('/enable-2fa', methods=['GET', 'POST'], endpoint='enable_2fa')
@login_required
def enable_2fa():
    user = current_user

    if not user.twofa_secret:
        user.twofa_secret = pyotp.random_base32()
        safe_commit(db.session)

    totp_uri = user.get_totp_uri()
    qr = qrcode.make(totp_uri)
    buf = io.BytesIO()
    qr.save(buf, format="PNG")
    buf.seek(0)
    qr_b64 = base64.b64encode(buf.read()).decode("utf-8")

    if request.method == 'POST':
        otp = request.form.get("otp")
        if user.verify_otp(otp):
            user.twofa_enabled = True
            safe_commit(db.session)
            flash("Two-Factor Authentication enabled successfully.", "success")
            return redirect(url_for('dashboard'))
        flash("Invalid OTP. Try again.", "danger")

    return render_template("enable_2fa.html", qr_b64=qr_b64, secret=user.twofa_secret)


import os
import sqlite3
# Specify the directory where you want to store the database file
database_directory = get_database_directory()

# Ensure the directory exists, create if it doesn't
os.makedirs(database_directory, exist_ok=True)

# Specify the file path for the database
database_file = os.path.join(database_directory, "settings.db")

try: 
    conn = sqlite3.connect(database_file) 
    print(f"Database {database_file} formed.")

    cursor = conn.cursor()

    # Create the table (if it doesn't exist)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS settings_Data (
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

    id = '020'
    created = '2024-04-19'
    title = 'settings'
    pagename = 'settings'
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
    thumbnails = 'settings_tn'
    comments = 'comment-section'
    SEO = 'SEO-Section'
    redirects = 'redirection-rules'
    languages = 'english'
    exportimport = 'export | import'
    downloads = 'download-section'

    cursor.execute('''
        INSERT INTO settings_Data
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
    try:
        conn.rollback()
        conn.close()
    except Exception:
        pass
except Exception as e:
    print(f"Settings metadata sqlite skipped: {e}")