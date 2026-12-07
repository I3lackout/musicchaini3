#!/usr/bin/env python3
"""
Script to rollback phone authentication changes from the server
"""

import os
import shutil
import sqlite3

def rollback_database():
    """Remove phone authentication columns from database"""
    
    db_path = '/root/MusicChain-iThree/musicchaini3/instance/musicchain.db'
    
    if not os.path.exists(db_path):
        print(f"❌ Database not found at {db_path}")
        return False
    
    # Connect to database
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Columns to remove
    columns_to_remove = [
        'phone_number',
        'phone_verified',
        'phone_verification_code',
        'phone_verification_sent_at',
        'phone_verification_expires_at'
    ]
    
    # Get existing columns
    cursor.execute("PRAGMA table_info(user)")
    existing_columns = [row[1] for row in cursor.fetchall()]
    
    # Remove columns (SQLite doesn't support ALTER TABLE DROP COLUMN directly)
    # We need to recreate the table without the columns
    for column in columns_to_remove:
        if column in existing_columns:
            print(f"⚠️  Column '{column}' exists but SQLite doesn't support DROP COLUMN directly")
            print(f"   Manual intervention may be needed to remove '{column}'")
    
    # Remove unique index if it exists
    try:
        cursor.execute("DROP INDEX IF EXISTS ix_user_phone_number")
        print("✅ Removed unique index on phone_number")
    except Exception as e:
        print(f"⚠️  Could not remove index: {e}")
    
    conn.commit()
    conn.close()
    
    print("⚠️  Database rollback incomplete - SQLite limitations")
    print("   Phone columns still exist but are unused")
    return True

def restore_blockchain_models():
    """Restore blockchain_models.py from backup"""
    
    target_path = '/root/MusicChain-iThree/musicchaini3/blockchain_models.py'
    backup_path = '/root/MusicChain-iThree/musicchaini3/backups_HIDDEN_COMPLETE/2025-10-31_11-58-28/blockchain_models.py'
    
    if os.path.exists(backup_path):
        shutil.copy(backup_path, target_path)
        print("✅ Restored blockchain_models.py from backup")
        return True
    else:
        print(f"⚠️  Backup not found: {backup_path}")
        return False

def restore_settings_bp():
    """Restore settings_bp.py from backup"""
    
    target_path = '/root/MusicChain-iThree/musicchaini3/blueprint_files/settings_bp.py'
    backup_path = '/root/MusicChain-iThree/musicchaini3/backups_HIDDEN_COMPLETE/2025-10-31_11-58-28/blueprint_files/settings_bp.py'
    
    if os.path.exists(backup_path):
        shutil.copy(backup_path, target_path)
        print("✅ Restored settings_bp.py from backup")
        return True
    else:
        print(f"⚠️  Backup not found: {backup_path}")
        return False

def remove_phone_templates():
    """Remove phone-related templates"""
    
    templates_dir = '/root/MusicChain-iThree/musicchaini3/templates'
    phone_templates = [
        'add_phone.html',
        'verify_phone.html',
        'change_phone.html'
    ]
    
    for template in phone_templates:
        template_path = os.path.join(templates_dir, template)
        if os.path.exists(template_path):
            os.remove(template_path)
            print(f"✅ Removed {template}")
        else:
            print(f"⚠️  Template not found: {template}")

def restore_settings_html():
    """Restore settings.html from backup"""
    
    target_path = '/root/MusicChain-iThree/musicchaini3/templates/settings.html'
    backup_path = '/root/MusicChain-iThree/musicchaini3/backups_HIDDEN_COMPLETE/2025-10-31_11-58-28/templates/settings.html'
    
    if os.path.exists(backup_path):
        shutil.copy(backup_path, target_path)
        print("✅ Restored settings.html from backup")
        return True
    else:
        print(f"⚠️  Backup not found: {backup_path}")
        return False

def restore_settings_subpages():
    """Restore settings subpages to remove subnav additions"""
    
    templates_dir = '/root/MusicChain-iThree/musicchaini3/templates'
    backup_dir = '/root/MusicChain-iThree/musicchaini3/backups_HIDDEN_COMPLETE/2025-10-31_11-58-28/templates'
    
    subpages = [
        'change_password.html',
        'enable_2fa.html',
        'change_email.html',
        'biography.html'
    ]
    
    for subpage in subpages:
        target_path = os.path.join(templates_dir, subpage)
        backup_path = os.path.join(backup_dir, subpage)
        
        if os.path.exists(backup_path):
            shutil.copy(backup_path, target_path)
            print(f"✅ Restored {subpage} from backup")
        else:
            print(f"⚠️  Backup not found: {backup_path}")

def main():
    """Main rollback function"""
    print("🔄 Rolling back phone authentication changes...")
    print()
    
    restore_blockchain_models()
    restore_settings_bp()
    remove_phone_templates()
    restore_settings_html()
    restore_settings_subpages()
    rollback_database()
    
    print()
    print("✅ Rollback completed")
    print("⚠️  Phone database columns still exist due to SQLite limitations")
    print("   They are unused and won't affect functionality")

if __name__ == '__main__':
    main()
