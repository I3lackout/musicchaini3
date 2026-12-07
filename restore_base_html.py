#!/usr/bin/env python3
"""
Script to restore base.html from backup on the server
"""

import os
import shutil

def restore_base_html():
    """Restore base.html from backup"""
    
    base_html_path = '/root/MusicChain-iThree/musicchaini3/templates/base.html'
    backup_path = '/root/MusicChain-iThree/musicchaini3/templates/base.html.backup'
    
    if not os.path.exists(backup_path):
        print(f"❌ Backup not found at {backup_path}")
        print("Cannot restore base.html")
        return False
    
    # Restore from backup
    shutil.copy(backup_path, base_html_path)
    print("✅ Successfully restored base.html from backup")
    return True

if __name__ == '__main__':
    restore_base_html()
