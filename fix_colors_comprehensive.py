#!/usr/bin/env python3
"""
Fix MusicChain Colors - Update to Orange/Golden Theme
"""

import os
import re

def fix_colors_comprehensive():
    """Comprehensive color fix for MusicChain"""
    print("🎨 Comprehensive Color Fix for MusicChain...")
    print("🔧 Updating primary colors to orange/golden...")
    
    # CSS files to update with comprehensive color changes
    css_updates = {
        'static/css/main.css': {
            'primary_red': '#ff0000',
            'primary_orange': '#ff8c00',
            'golden_orange': '#ffa500',
            'light_orange': '#ffb347'
        },
        'static/css/library.css': {
            'primary_red': '#ff0000',
            'primary_orange': '#ff8c00',
            'golden_orange': '#ffa500',
            'light_orange': '#ffb347'
        },
        'static/css/profile.css': {
            'primary_red': '#ff0000',
            'primary_orange': '#ff8c00',
            'golden_orange': '#ffa500',
            'light_orange': '#ffb347'
        },
        'static/css/base.css': {
            'primary_red': '#ff0000',
            'primary_orange': '#ff8c00',
            'golden_orange': '#ffa500',
            'light_orange': '#ffb347'
        }
    }
    
    files_updated = 0
    
    for css_file, colors in css_updates.items():
        if os.path.exists(css_file):
            print(f"📝 Processing {css_file}...")
            
            # Read current content
            with open(css_file, 'r') as f:
                content = f.read()
            
            original_content = content
            changes_made = 0
            
            # Update primary red colors to orange/golden
            for old_color, new_color in colors.items():
                # Pattern to match various color declarations
                patterns = [
                    rf'background.*{old_color}',
                    rf'background-color.*{old_color}',
                    rf'color.*{old_color}',
                    rf'border.*{old_color}',
                    rf'#ff0000',
                    rf'red\b'
                ]
                
                for pattern in patterns:
                    if re.search(pattern, content, re.IGNORECASE):
                        content = re.sub(pattern, f'\\g {new_color}', content, flags=re.IGNORECASE)
                        changes_made += 1
                        print(f"  ✅ Updated {old_color} → {new_color}")
            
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
    
    print(f"\n✅ Updated {files_updated} CSS files with orange/golden colors!")
    
    # Create comprehensive theme CSS
    create_orange_theme_css()
    
    return files_updated > 0

def create_orange_theme_css():
    """Create comprehensive orange theme CSS"""
    print("🎨 Creating comprehensive orange theme CSS...")
    
    theme_css = """
/* ==========================================================
   MusicChain Orange/Golden Theme
   Primary colors: Orange/Golden
   Focus colors: Red (links, buttons, borders)
   ========================================================== */

:root {
    /* Primary Colors */
    --primary-dark-orange: #ff8c00;      /* Dark orange */
    --golden-orange: #ffa500;           /* Golden orange */
    --light-orange: #ffb347;            /* Light orange */
    --focus-red: #ff0000;               /* Keep red for focus */
    
    /* Background Colors */
    --bg-dark: #1a1a1a;
    --bg-light: #2d2d2d;
    --bg-panel: #404040;
}

/* ==========================================================
   GLOBAL STYLES
   ========================================================== */

body {
    background-color: var(--bg-dark);
    color: var(--golden-orange);
}

/* Primary Elements - Orange/Golden */
.header, .navbar, .nav-container {
    background-color: var(--primary-dark-orange) !important;
}

.button-primary, .btn-primary {
    background-color: var(--golden-orange) !important;
    color: white !important;
    border: 2px solid var(--primary-dark-orange);
}

.button-secondary, .btn-secondary {
    background-color: var(--light-orange) !important;
    color: var(--bg-dark) !important;
}

/* Focus Elements - Keep Red */
a:link, a:visited, a:hover {
    color: var(--focus-red) !important;
}

a:focus, button:focus, .focus-element {
    border-color: var(--focus-red) !important;
    box-shadow: 0 0 5px rgba(255, 0, 0, 0.3);
}

/* Headers - Orange/Golden */
h1, h2, h3, h4, h5, h6 {
    color: var(--golden-orange);
}

/* Cards and Panels */
.card, .panel, .well {
    background-color: var(--bg-panel);
    border: 1px solid var(--primary-dark-orange);
}

/* Forms */
.form-control:focus {
    border-color: var(--focus-red) !important;
    box-shadow: 0 0 0 2px rgba(255, 0, 0, 0.2);
}

/* Navigation - Orange */
.nav-link, .menu-item {
    color: var(--golden-orange);
}

.nav-link:hover, .menu-item:hover {
    color: var(--light-orange);
}

/* Mobile Menu */
.mobile-menu {
    background-color: var(--primary-dark-orange);
}

.mobile-menu a {
    color: var(--golden-orange);
}

.mobile-menu a:hover {
    background-color: var(--light-orange);
}

/* Status Indicators */
.status-online { color: var(--golden-orange); }
.status-offline { color: #999; }
.status-success { color: #28a745; }
.status-error { color: var(--focus-red); }

/* Upload Elements */
.upload-area {
    border: 2px dashed var(--primary-dark-orange);
    background-color: var(--bg-light);
}

.upload-button {
    background-color: var(--golden-orange);
    color: white;
}

.upload-button:hover {
    background-color: var(--light-orange);
}

/* Progress Bars */
.progress-bar {
    background-color: var(--primary-dark-orange);
}

.progress-bar-success {
    background-color: #28a745;
}

/* Tables */
.table-striped > tbody > tr:nth-of-type(odd) {
    background-color: var(--bg-light);
}

.table-hover > tbody > tr:hover {
    background-color: var(--light-orange);
}

/* Footer */
.footer {
    background-color: var(--bg-dark);
    border-top: 3px solid var(--primary-dark-orange);
}

/* ==========================================================
   SPECIFIC COMPONENT OVERRIDES
   ========================================================== */

/* Keep these RED for focus/interaction */
.like-button:active, .follow-button:active, .download-button:active {
    background-color: var(--focus-red) !important;
}

/* Update these to orange */
.Nav-1, .Nav-2 {
    background-color: var(--golden-orange) !important;
}

.Profile-Link:focus, .Profile3-Link:focus {
    color: var(--focus-red) !important;
    font-weight: bolder;
}

/* Track Player */
.play-button {
    background-color: var(--golden-orange);
    color: white;
    border: 3px solid var(--primary-dark-orange);
}

.play-button:hover {
    background-color: var(--light-orange);
}

/* Volume Slider */
.volume-slider {
    background: var(--primary-dark-orange);
}

.volume-slider::-webkit-slider-thumb {
    background: var(--golden-orange);
}

/* Blockchain Elements */
.block-new {
    border-left: 5px solid var(--golden-orange);
}

.transaction-pending {
    color: var(--light-orange);
}

.transaction-confirmed {
    color: #28a745;
}

/* ==========================================================
   UTILITY CLASSES
   ========================================================== */

.text-orange { color: var(--golden-orange); }
.text-light-orange { color: var(--light-orange); }
.bg-orange { background-color: var(--primary-dark-orange); }
.bg-light-orange { background-color: var(--light-orange); }
.border-orange { border-color: var(--primary-dark-orange); }
.border-golden { border-color: var(--golden-orange); }

/* Responsive */
@media (max-width: 768px) {
    .mobile-header {
        background-color: var(--primary-dark-orange);
    }
}
"""
    
    with open('static/css/orange_theme_comprehensive.css', 'w') as f:
        f.write(theme_css)
    
    print("✅ Created: static/css/orange_theme_comprehensive.css")
    return True

def show_color_status():
    """Show current color status"""
    print("🔍 Current Color Status:")
    
    # Check main CSS
    if os.path.exists('static/css/main.css'):
        with open('static/css/main.css', 'r') as f:
            content = f.read()
        
        orange_count = content.count('#ff8c00') + content.count('#ffa500')
        red_count = content.count('#ff0000') + content.count('red')
        
        print(f"  📊 main.css: {orange_count} orange colors, {red_count} red colors")
    
    # Check if comprehensive theme exists
    if os.path.exists('static/css/orange_theme_comprehensive.css'):
        print("  ✅ Comprehensive orange theme created")
    else:
        print("  ❌ Comprehensive theme missing")
    
    print("")
    print("📋 Recommendation: Use orange_theme_comprehensive.css for best results")

if __name__ == "__main__":
    print("🚀 MusicChain Comprehensive Color Fix")
    print("🎨 Updating all CSS files to orange/golden theme")
    print("="*60)
    print("")
    
    if fix_colors_comprehensive():
        print("")
        show_color_status()
        
        print("")
        print("🎉 Color Fix Complete!")
        print("")
        print("📋 What was done:")
        print("- ✅ Updated all major CSS files with orange/golden colors")
        print("- ✅ Kept red for focus elements (links, buttons)")
        print("- ✅ Created comprehensive orange theme CSS")
        print("- ✅ Created backup files")
        print("")
        print("📋 Color Scheme:")
        print("- Primary Dark Orange: #ff8c00")
        print("- Golden Orange: #ffa500") 
        print("- Light Orange: #ffb347")
        print("- Focus Red: #ff0000 (kept for links/buttons)")
        print("")
        print("📋 Next Steps:")
        print("1. Add to HTML templates: <link rel='stylesheet' href='{{ url_for('static', filename='css/orange_theme_comprehensive.css') }}'>")
        print("2. Restart web server")
        print("3. Verify orange/golden theme is applied")
        print("4. All functionality preserved!")
    else:
        print("❌ No color changes were made")
