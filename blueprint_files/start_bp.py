from flask import Blueprint, render_template, session, redirect, url_for
from flask_login import current_user
from app import (
    db, Track, User, TrackFollowing, TrackFollower, UserFollower, 
    UserRepost, UserLike, UserComments, UserListening, Download
)

start_bp = Blueprint('start', __name__)

@start_bp.route("/user/<username>/start") 
def start(username):
    title = "MusicChain-Start"

    # Check if the username is 'guest'
    if username == 'guest':
        guest = "Guest User"
        return render_template(
            'guest_start.html',  # Guest-specific template
            guest=guest,
            title=title
        )

    # Fetch user from the database (for authenticated users)
    user = User.query.filter_by(username=username).first_or_404()

    # Check if the user is authenticated
    if current_user.is_authenticated and current_user.username == username:
        # User is logged in, show personalized start page
        guest = None
        user_status = session.get('user_status')

        # Fetch track information
        track = Track.query.first()
        track_info = {"track": track} if track else None  

        # Ensure all queries work for logged-in users
        uploaded_tracks_count = Track.query.filter_by(user_id=user.id).count()
        num_followers = UserFollower.query.filter_by(profile_followed_id=user.id).count()
        num_followings = UserFollower.query.filter_by(profile_follower_id=user.id).count()
        total_received_listenings = UserListening.query.filter_by(user_id=user.id).count()
        total_received_playtime = db.session.query(db.func.sum(UserListening.playtime)).filter_by(user_id=user.id).scalar() or 0
        track_following_count = TrackFollowing.query.filter_by(follower_id=user.id).count()
        track_follow_count = TrackFollower.query.filter_by(followed_id=user.id).count()
        likening_count = UserLike.query.filter_by(user_id=user.id).count()
        like_count = (
            db.session.query(db.func.count(UserLike.id))
            .join(Track, UserLike.track_id == Track.id)
            .filter(Track.user_id == user.id)
            .scalar() or 0
        )
        repostening_count = UserRepost.query.filter_by(user_id=user.id).count()
        repost_count = (
            db.session.query(db.func.count(UserRepost.id))
            .join(Track, UserRepost.track_id == Track.id)
            .filter(Track.user_id == user.id)
            .scalar() or 0
        )
        downloading_count = Download.query.filter_by(user_id=user.id).count()
        download_count = (
            db.session.query(db.func.count(Download.id))
            .join(Track, Download.track_id == Track.id)
            .filter(Track.user_id == user.id)
            .scalar() or 0
        )
        commenting_count = UserComments.query.filter_by(user_id=user.id).count()
        comment_count = (
            db.session.query(db.func.count(UserComments.id))
            .join(Track, UserComments.track_id == Track.id)
            .filter(Track.user_id == user.id)
            .scalar() or 0
        )

        return render_template(
            'start.html',
            guest=guest,
            title=title,
            user=user,
            user_status=user_status,
            track=track,
            track_info=track_info,
            uploaded_tracks_count=uploaded_tracks_count,
            num_followers=num_followers,
            num_followings=num_followings,
            total_received_listenings=total_received_listenings,
            total_received_playtime=total_received_playtime,
            track_following_count=track_following_count,
            track_follow_count=track_follow_count,
            likening_count=likening_count,
            like_count=like_count,
            repostening_count=repostening_count,
            repost_count=repost_count,
            downloading_count=downloading_count,
            download_count=download_count,
            commenting_count=commenting_count,
            comment_count=comment_count
        )

    # Handle case where the user is not authenticated or not a guest
    return redirect(url_for('index'))  # Or handle however you'd like




import os
import sqlite3
# Specify the directory where you want to store the database file
database_directory = os.environ.get('DATABASE_DIRECTORY', os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'database'))


# Ensure the directory exists, create if it doesn't
os.makedirs(database_directory, exist_ok=True)

# Specify the file path for the database
database_file = os.path.join(database_directory, "start.db")

try: 
    conn = sqlite3.connect(database_file) 
    print(f"Database {database_file} formed.")

    cursor = conn.cursor()

    # Delete Table for not having the same Table multiplied in the Storage
    cursor.execute('DROP TABLE IF EXISTS start_Data')

    # Create the table (if it doesn't exist)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS start_Data (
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

    id = '002'
    created = '2024-04-19'
    title = 'start'
    pagename = 'start'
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
    thumbnails = 'start_tn'
    comments = 'comment-section'
    SEO = 'SEO-Section'
    redirects = 'redirection-rules'
    languages = 'english'
    exportimport = 'export | import'
    downloads = 'download-section'

    cursor.execute('''
        INSERT INTO start_Data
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