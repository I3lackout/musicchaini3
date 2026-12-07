#!/usr/bin/env python3
"""
Script to restore templates from backups on the server
"""

import os
import shutil

def restore_templates():
    """Restore templates from backups"""
    
    templates_dir = '/root/MusicChain-iThree/musicchaini3/templates'
    backups_dir = '/root/MusicChain-iThree/musicchaini3/backups_HIDDEN_COMPLETE/2025-10-31_11-58-28/templates'
    
    templates_to_restore = [
        'login.html',
        'signup.html'
    ]
    
    for template in templates_to_restore:
        backup_path = os.path.join(backups_dir, template)
        target_path = os.path.join(templates_dir, template)
        
        if os.path.exists(backup_path):
            shutil.copy(backup_path, target_path)
            print(f"✅ Restored {template} from backup")
        else:
            print(f"⚠️  Backup not found for {template}")
    
    print("✅ Template restoration completed")
    return True

if __name__ == '__main__':
    restore_templates()
