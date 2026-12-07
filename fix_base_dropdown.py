#!/usr/bin/env python3
"""
Script to fix the dropdown menu in base.html on the server
Moves Settings to 3rd position with gear emoji
"""

import os
import re

def fix_base_dropdown():
    """Fix the dropdown menu in base.html"""
    
    base_html_path = '/root/MusicChain-iThree/musicchaini3/templates/base.html'
    
    if not os.path.exists(base_html_path):
        print(f"base.html not found at {base_html_path}")
        return False
    
    # Read the file
    with open(base_html_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Find and replace the dropdown content
    # Old pattern: Settings at the end
    old_pattern = r'<a href="{{ url_for\(\'settings\'\) }}" class="dpd-Link">Settings</a>'
    
    # New pattern: Settings at 3rd position with gear emoji
    new_pattern = '<a href="{{ url_for(\'settings\') }}" class="dpd-Link">⚙️ Settings</a>'
    
    # First, remove the old Settings link
    content = re.sub(old_pattern, '', content)
    
    # Now add Settings after About Us
    about_pattern = r'(<a href="{{ url_for\(\'aboutus\.aboutus\'\) }}" class="dpd-Link">About Us</a>)'
    replacement = r'\1\n                    <a href="{{ url_for(\'settings\') }}" class="dpd-Link">⚙️ Settings</a>'
    content = re.sub(about_pattern, replacement, content)
    
    # Write back
    with open(base_html_path, 'w', encoding='utf-8') as f:
        f.write(content)
    
    print("✅ Successfully updated base.html dropdown menu")
    print("   - Moved Settings to 3rd position")
    print("   - Added ⚙️ gear emoji")
    return True

if __name__ == '__main__':
    fix_base_dropdown()
