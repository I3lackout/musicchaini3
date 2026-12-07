#!/usr/bin/env python3
"""
Quick CSS Fix for shared.css and profile.css
"""

import os
import re

def quick_css_fix():
    """Quick fix for shared.css and profile.css"""
    print("🔧 Quick CSS Fix for shared.css and profile.css...")
    
    # Files to fix
    css_files = ['static/css/shared.css', 'static/css/profile.css']
    
    # Critical replacements for these specific files
    replacements = {
        # shared.css fixes
        'background: #000': 'background: #1a1a1a !important',
        'background-color: #000': 'background-color: #1a1a1a !important',
        'color: #fff': 'color: #ffa500 !important',
        
        # profile.css fixes
        'color: #ff0000': 'color: #ff0000 !important',
        'border: 5px solid #ff0000': 'border: 5px solid #ff0000 !important',
    }
    
    files_updated = 0
    
    for css_file in css_files:
        if os.path.exists(css_file):
            print(f"📝 Processing {css_file}...")
            
            # Read current content
            with open(css_file, 'r') as f:
                content = f.read()
            
            original_content = content
            changes_made = 0
            
            # Apply replacements
            for old, new in replacements.items():
                if old in content:
                    content = content.replace(old, new)
                    changes_made += 1
                    print(f"  ✅ Fixed: {old} → {new}")
            
            # Only write if changes were made
            if changes_made > 0:
                # Create backup
                backup_file = css_file + '.quick_backup'
                with open(backup_file, 'w') as f:
                    f.write(original_content)
                print(f"  ✅ Backup created: {os.path.basename(backup_file)}")
                
                # Write updated content
                with open(css_file, 'w') as f:
                    f.write(content)
                print(f"  ✅ Updated: {os.path.basename(css_file)}")
                files_updated += 1
            else:
                print(f"  ⚪ No changes needed: {css_file}")
    
    print(f"\n✅ Updated {files_updated} CSS files!")
    return files_updated > 0

if __name__ == "__main__":
    print("🚀 Quick CSS Fix for shared.css and profile.css")
    print("🔧 Fixing background and text colors...")
    print("="*50)
    print("")
    
    if quick_css_fix():
        print("")
        print("🎉 Quick CSS Fix Complete!")
        print("")
        print("📋 What was done:")
        print("- ✅ Fixed background colors in shared.css")
        print("- ✅ Fixed text colors in profile.css")
        print("- ✅ Used !important for overrides")
        print("- ✅ Created backup files")
        print("")
        print("📋 Color Fixes:")
        print("- shared.css: background #000 → #1a1a1a")
        print("- shared.css: text #fff → #ffa500")
        print("- profile.css: color/border #ff0000 (kept with !important)")
        print("")
        print("📋 Next Steps:")
        print("1. Restart web server: flask run")
        print("2. Check the fixed colors")
        print("3. Upload images should work with new background!")
    else:
        print("❌ CSS fix failed")
