#!/usr/bin/env python3
"""
Script to restore app.py from backup on the server
"""

import os
import shutil

def restore_app_py():
    """Restore app.py from backup"""
    
    app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
    backup_path = '/root/MusicChain-iThree/musicchaini3/backups_HIDDEN_COMPLETE/2026-01-12_15-15-44/app.py'
    
    if not os.path.exists(backup_path):
        print(f"❌ Backup not found at {backup_path}")
        print("Cannot restore app.py")
        return False
    
    # Create backup of current app.py first
    current_backup = '/root/MusicChain-iThree/musicchaini3/app.py.broken_backup'
    if os.path.exists(app_path):
        shutil.copy(app_path, current_backup)
        print(f"✅ Backed up current app.py to {current_backup}")
    
    # Restore from backup
    shutil.copy(backup_path, app_path)
    print("✅ Successfully restored app.py from backup")
    return True

if __name__ == '__main__':
    restore_app_py()
