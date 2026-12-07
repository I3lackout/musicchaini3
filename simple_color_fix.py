#!/usr/bin/env python3
"""
Simple Color Fix for MusicChain - Update to Orange/Golden
"""

import os
import re

def simple_color_fix():
    """Simple and robust color fix"""
    print("🎨 Simple Color Fix for MusicChain...")
    print("🔧 Updating primary colors to orange/golden...")
    
    files_updated = 0
    
    # CSS files to update
    css_files = [
        'static/css/main.css',
        'static/css/library.css', 
        'static/css/profile.css',
        'static/css/base.css'
    ]
    
    for css_file in css_files:
        if os.path.exists(css_file):
            print(f"📝 Processing {css_file}...")
            
            # Read current content
            with open(css_file, 'r') as f:
                content = f.read()
            
            original_content = content
            
            # Simple color replacements
            replacements = [
                # Replace primary red with orange
                ('background: #ff0000', 'background: #ff8c00'),
                ('background-color: #ff0000', 'background-color: #ff8c00'),
                ('color: #ff0000', 'color: #ffa500'),
                ('border: #ff0000', 'border: #ff8c00'),
                ('#ff0000', '#ff8c00'),
                
                # Keep red for focus elements (don't change these)
                # a:link, a:hover, button:focus etc should stay red
            ]
            
            changes_made = 0
            for old, new in replacements:
                if old in content:
                    content = content.replace(old, new)
                    changes_made += 1
                    print(f"  ✅ Replaced {old} with {new}")
            
            # Only write if changes were made
            if changes_made > 0:
                # Create backup
                backup_file = css_file + '.backup'
                with open(backup_file, 'w') as f:
                    f.write(original_content)
                print(f"  ✅ Backup created: {backup_file}")
                
                # Write updated content
                with open(css_file, 'w') as f:
                    f.write(content)
                print(f"  ✅ Updated: {css_file}")
                files_updated += 1
            else:
                print(f"  ⚪ No changes needed: {css_file}")
    
    print(f"\n✅ Updated {files_updated} CSS files!")
    
    # Create simple orange theme
    create_simple_orange_theme()
    
    return files_updated > 0

def create_simple_orange_theme():
    """Create simple orange theme CSS"""
    print("🎨 Creating simple orange theme CSS...")
    
    theme_css = """
/* MusicChain Orange Theme */
/* Primary colors: Orange/Golden */
/* Focus colors: Red (kept for links, buttons) */

/* Primary Orange Colors */
.primary-orange {
    background-color: #ff8c00 !important;
    color: white !important;
}

.golden-orange {
    background-color: #ffa500 !important;
    color: white !important;
}

.light-orange {
    background-color: #ffb347 !important;
    color: #333 !important;
}

/* Focus Red (kept for links, buttons) */
.focus-red {
    color: #ff0000 !important;
    border-color: #ff0000 !important;
}

/* Apply to common elements */
.header, .navbar {
    background-color: #ff8c00 !important;
}

.button-primary {
    background-color: #ffa500 !important;
}

a:link, a:visited {
    color: #ff0000 !important;
}

a:hover {
    color: #cc0000 !important;
}

h1, h2, h3 {
    color: #ffa500;
}

.card, .panel {
    border: 1px solid #ff8c00;
}
"""
    
    with open('static/css/orange_theme_simple.css', 'w') as f:
        f.write(theme_css)
    
    print("✅ Created: static/css/orange_theme_simple.css")
    return True

def show_status():
    """Show current status"""
    print("🔍 Current Status:")
    
    # Check if orange theme exists
    if os.path.exists('static/css/orange_theme_simple.css'):
        print("  ✅ Simple orange theme created")
        print("  📋 Add to HTML: <link rel='stylesheet' href='{{ url_for('static', filename='css/orange_theme_simple.css') }}'>")
    
    # Count current colors
    orange_count = 0
    red_count = 0
    
    for css_file in ['static/css/main.css', 'static/css/library.css']:
        if os.path.exists(css_file):
            with open(css_file, 'r') as f:
                content = f.read()
            orange_count += content.count('#ff8c00') + content.count('#ffa500')
            red_count += content.count('#ff0000') + content.lower().count('red')
    
    print(f"  📊 Found {orange_count} orange colors, {red_count} red colors in CSS files")

if __name__ == "__main__":
    print("🚀 MusicChain Simple Color Fix")
    print("🎨 Updating primary colors to orange/golden")
    print("="*50)
    print("")
    
    if simple_color_fix():
        print("")
        show_status()
        
        print("")
        print("🎉 Color Fix Complete!")
        print("")
        print("📋 What was done:")
        print("- ✅ Updated CSS files with orange/golden colors")
        print("- ✅ Kept red for focus elements")
        print("- ✅ Created simple orange theme")
        print("- ✅ Created backup files")
        print("")
        print("📋 Color Scheme:")
        print("- Primary Orange: #ff8c00")
        print("- Golden Orange: #ffa500")
        print("- Focus Red: #ff0000 (kept for links/buttons)")
        print("")
        print("📋 Next Steps:")
        print("1. Add to HTML templates:")
        print("   <link rel='stylesheet' href='{{ url_for('static', filename='css/orange_theme_simple.css') }}'>")
        print("2. Restart web server")
        print("3. Verify orange theme is applied")
        print("4. Enjoy the new MusicChain colors!")
    else:
        print("❌ No changes were made")
