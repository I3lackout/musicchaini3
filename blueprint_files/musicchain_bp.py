from flask import Blueprint, render_template, session, request
from flask_login import  current_user
from datetime import datetime
from app import (
    db, Track, User, UserListening
)

musicchain_bp = Blueprint('musicchain', __name__)

@musicchain_bp.route("/musicchain/", methods=["GET"])
@musicchain_bp.route("/musicchain/<int:track_id>", methods=["GET"])
def musicchain(track_id=None):
    title = "Welcome On MusicChain"
    
    # Determine if the user is logged in or a guest
    user = current_user if current_user.is_authenticated else None
    guest = None if user else "Guest User"

    # Get user status from session
    user_status = session.get('user_status')

    if track_id:  # Check if track_id was passed in the URL
        track = Track.query.filter_by(id=track_id).first_or_404()
    else:
        track = None  # No track selected
    
    # Query the last 1300 listenings, excluding the track creator's own listens
    recent_tracks_query = (
        db.session.query(
            Track.id.label('track_id'),
            Track.trackname,
            Track.genre,
            Track.listenings.label('total_listenings'),
            Track.playtime.label('total_playtime'),
            Track.artistname.label('artist_username'),
            Track.user_id.label('artist_user_id'),
            UserListening.listened_at,
            UserListening.user_id,
            User.username.label('listener_username'),
            UserListening.user_given_listening_specific_track,
            UserListening.user_given_playtime_specific_track,
            UserListening.listenings.label('user_total_given_listenings'),
            UserListening.playtime.label('user_total_given_playtime'),
        )
        .join(UserListening, UserListening.track_id == Track.id)
        .join(User, User.id == UserListening.user_id)
        .filter(UserListening.track_id == Track.id)
        .filter(UserListening.user_given_listening_specific_track >= 1)  # Filter for individual listenings
        .order_by(UserListening.listened_at.desc())
        .limit(1300)
        .all()
    )

    tracks_data = []
    for row in recent_tracks_query:
        if row.listened_at is None:
            listened_at_formatted = "-"
        elif isinstance(row.listened_at, str):
            listened_at_formatted = datetime.strptime(row.listened_at, '%Y-%m-%d %H:%M:%S').strftime('%Y-%m-%d %H:%M:%S')
        else:
            listened_at_formatted = row.listened_at.strftime('%Y-%m-%d %H:%M:%S')

        tracks_data.append({
            'track_id': row.track_id,
            'trackname': row.trackname,
            'genre': row.genre,
            'listenings_count': row.total_listenings,
            'playtime': row.total_playtime,
            'total_listenings': row.total_listenings,
            'total_playtime': row.total_playtime,
            'artist_username': row.artist_username,
            'listener_username': row.listener_username,
            'listened_at': listened_at_formatted,
            'user_given_listening_specific_track': row.user_given_listening_specific_track,
            'user_given_playtime_specific_track': row.user_given_playtime_specific_track,
            'user_total_given_listenings': row.user_total_given_listenings,
            'user_total_given_playtime': row.user_total_given_playtime,
        })

    return render_template(
        'musicchain.html',
        title=title,
        user=user,
        guest=guest,
        user_status=user_status,
        tracks_data=tracks_data,
        track=track,
        track_id=track_id
    )

import os
import sqlite3
# Specify the directory where you want to store the database file
database_directory = os.environ.get('DATABASE_DIRECTORY', os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'database'))

# Ensure the directory exists, create if it doesn't
os.makedirs(database_directory, exist_ok=True)

# Specify the file path for the database
database_file = os.path.join(database_directory, "musicchain.db")

try: 
    conn = sqlite3.connect(database_file) 
    print(f"Database {database_file} formed.")

    cursor = conn.cursor()

    # Create the table (if it doesn't exist)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS musicchain_Data (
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

    id = '001'
    created = '2024-04-19'
    title = 'musicchain'
    pagename = 'musicchain'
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
    thumbnails = 'musicchain_tn'
    comments = 'comment-section'
    SEO = 'SEO-Section'
    redirects = 'redirection-rules'
    languages = 'english'
    exportimport = 'export | import'
    downloads = 'download-section'

    cursor.execute('''
        INSERT INTO musicchain_Data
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