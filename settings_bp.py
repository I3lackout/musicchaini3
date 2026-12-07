from flask import Blueprint, render_template, session, request, redirect, url_for, flash
from flask_login import  current_user, login_required
from blockchain_models import Track
from datetime import datetime, timedelta
import secrets
import re

settings_bp = Blueprint('settings', __name__)

@settings_bp.route("/settings/") 
@login_required
def settings():
    title = "MusicChain-Settings"
    user = current_user if current_user.is_authenticated else None
    user_status = session.get('user_status', {})

    track = enriched_tracks_data[0] if enriched_tracks_data else None
    # Get all tracks uploaded by this user
    tracks = Track.query.filter_by(user_id=user.id).all() if user else []

    return render_template(
        'settings.html',
        title=title,
        user=user,
        user_status=user_status,
        tracks=tracks,
        track=track  # pass tracks to the template
    )


@settings_bp.route("/settings/add-phone/", methods=['GET', 'POST'])
@login_required
def add_phone():
    user = current_user if current_user.is_authenticated else None
    
    if user.phone_number:
        flash('You already have a phone number added. Use change phone to update it.', 'error')
        return redirect(url_for('settings'))
    
    if request.method == 'POST':
        phone_number = request.form.get('phone_number', '').strip()
        
        # Validate phone number format (must start with + and have 10-15 digits)
        if not re.match(r'^\+[0-9]{10,15}$', phone_number):
            return render_template('add_phone.html', error_message='Invalid phone number format. Use format: +1234567890')
        
        # Check if phone number already exists
        from blockchain_models import User
        existing_user = User.query.filter_by(phone_number=phone_number).first()
        if existing_user:
            return render_template('add_phone.html', error_message='This phone number is already registered to another account.')
        
        # Generate 6-digit verification code
        verification_code = ''.join(secrets.choice('0123456789') for _ in range(6))
        
        # Update user with phone number and verification code
        user.phone_number = phone_number
        user.phone_verification_code = verification_code
        user.phone_verification_sent_at = datetime.utcnow()
        user.phone_verification_expires_at = datetime.utcnow() + timedelta(minutes=15)
        user.phone_verified = False
        
        from extensions import db
        db.session.commit()
        
        # In production, send SMS here using a service like Twilio
        # For now, we'll just log it (you should replace this with actual SMS sending)
        print(f"SMS Verification Code for {phone_number}: {verification_code}")
        
        flash(f'Verification code sent to {phone_number}. Code: {verification_code} (Development mode - replace with SMS in production)', 'success')
        return redirect(url_for('verify_phone'))
    
    return render_template('add_phone.html')


@settings_bp.route("/settings/verify-phone/", methods=['GET', 'POST'])
@login_required
def verify_phone():
    user = current_user if current_user.is_authenticated else None
    
    if not user.phone_number:
        flash('Please add a phone number first.', 'error')
        return redirect(url_for('add_phone'))
    
    if user.phone_verified:
        flash('Your phone number is already verified.', 'success')
        return redirect(url_for('settings'))
    
    if request.method == 'POST':
        verification_code = request.form.get('verification_code', '').strip()
        
        # Check if code is expired
        if user.phone_verification_expires_at and user.phone_verification_expires_at < datetime.utcnow():
            flash('Verification code has expired. Please request a new one.', 'error')
            return render_template('verify_phone.html', phone_number=user.phone_number, error_message='Code expired')
        
        # Verify code
        if verification_code == user.phone_verification_code:
            user.phone_verified = True
            user.phone_verification_code = None
            user.phone_verification_expires_at = None
            
            from extensions import db
            db.session.commit()
            
            flash('Phone number verified successfully!', 'success')
            return redirect(url_for('settings'))
        else:
            return render_template('verify_phone.html', phone_number=user.phone_number, error_message='Invalid verification code')
    
    return render_template('verify_phone.html', phone_number=user.phone_number)


@settings_bp.route("/settings/resend-phone-verification/", methods=['GET'])
@login_required
def resend_phone_verification():
    user = current_user if current_user.is_authenticated else None
    
    if not user.phone_number:
        flash('Please add a phone number first.', 'error')
        return redirect(url_for('add_phone'))
    
    if user.phone_verified:
        flash('Your phone number is already verified.', 'success')
        return redirect(url_for('settings'))
    
    # Generate new 6-digit verification code
    verification_code = ''.join(secrets.choice('0123456789') for _ in range(6))
    
    user.phone_verification_code = verification_code
    user.phone_verification_sent_at = datetime.utcnow()
    user.phone_verification_expires_at = datetime.utcnow() + timedelta(minutes=15)
    
    from extensions import db
    db.session.commit()
    
    # In production, send SMS here
    print(f"SMS Verification Code for {user.phone_number}: {verification_code}")
    
    flash(f'New verification code sent to {user.phone_number}. Code: {verification_code} (Development mode)', 'success')
    return redirect(url_for('verify_phone'))


@settings_bp.route("/settings/change-phone/", methods=['GET', 'POST'])
@login_required
def change_phone():
    user = current_user if current_user.is_authenticated else None
    
    if not user.phone_number:
        flash('Please add a phone number first.', 'error')
        return redirect(url_for('add_phone'))
    
    if request.method == 'POST':
        new_phone_number = request.form.get('new_phone_number', '').strip()
        password = request.form.get('password', '')
        
        # Validate phone number format
        if not re.match(r'^\+[0-9]{10,15}$', new_phone_number):
            return render_template('change_phone.html', 
                                 current_phone=user.phone_number, 
                                 current_phone_verified=user.phone_verified,
                                 error_message='Invalid phone number format. Use format: +1234567890')
        
        # Verify password
        from werkzeug.security import check_password_hash
        if not check_password_hash(user.password_hash, password):
            return render_template('change_phone.html', 
                                 current_phone=user.phone_number,
                                 current_phone_verified=user.phone_verified,
                                 error_message='Incorrect password')
        
        # Check if new phone number already exists
        from blockchain_models import User
        existing_user = User.query.filter_by(phone_number=new_phone_number).first()
        if existing_user and existing_user.id != user.id:
            return render_template('change_phone.html', 
                                 current_phone=user.phone_number,
                                 current_phone_verified=user.phone_verified,
                                 error_message='This phone number is already registered to another account.')
        
        # Generate new verification code
        verification_code = ''.join(secrets.choice('0123456789') for _ in range(6))
        
        # Update user with new phone number and reset verification
        user.phone_number = new_phone_number
        user.phone_verification_code = verification_code
        user.phone_verification_sent_at = datetime.utcnow()
        user.phone_verification_expires_at = datetime.utcnow() + timedelta(minutes=15)
        user.phone_verified = False
        
        from extensions import db
        db.session.commit()
        
        # In production, send SMS here
        print(f"SMS Verification Code for {new_phone_number}: {verification_code}")
        
        flash(f'Verification code sent to {new_phone_number}. Code: {verification_code} (Development mode)', 'success')
        return redirect(url_for('verify_phone'))
    
    return render_template('change_phone.html', 
                         current_phone=user.phone_number,
                         current_phone_verified=user.phone_verified)



import os
import sqlite3
# Specify the directory where you want to store the database file
database_directory = '/root/MusicChain-iThree/musicchaini3/database'

# Ensure the directory exists, create if it doesn't
os.makedirs(database_directory, exist_ok=True)

# Specify the file path for the database
database_file = os.path.join(database_directory, "settings.db")

try: 
    conn = sqlite3.connect(database_file) 
    print(f"Database {database_file} formed.")

    cursor = conn.cursor()

    # Delete Table for not having the same Table multiplied in the Storage
    cursor.execute('DROP TABLE IF EXISTS settings_Data')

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
    conn.rollback()
    conn.close()  # Close the connection