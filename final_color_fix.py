#!/usr/bin/env python3
"""
Final Color Fix for MusicChain - Using !important for overrides
"""

import os
import re

def final_color_fix():
    """Final comprehensive color fix using !important declarations"""
    print("🎨 Final Color Fix for MusicChain...")
    print("🔧 Using !important for style overrides...")
    
    files_updated = 0
    
    # CSS files to update
    css_files = {
        'static/css/main.css': {
            'replacements': [
                # Primary colors to orange/golden
                (r'background:\s*#ff0000', r'background: #ff8c00 !important'),
                (r'background-color:\s*#ff0000', r'background-color: #ff8c00 !important'),
                (r'color:\s*#ff0000', r'color: #ffa500 !important'),
                
                # Keep red for focus elements
                (r'a:link.*color:\s*#ff0000', r'a:link {color: #ff0000 !important}'),
                (r'a:visited.*color:\s*#ff0000', r'a:visited {color: #ff0000 !important}'),
                (r'a:hover.*color:\s*#ff0000', r'a:hover {color: #ff0000 !important}'),
                (r'button:focus.*color:\s*#ff0000', r'button:focus {color: #ff0000 !important}'),
                (r'border:\s*#ff0000', r'border: #ff0000 !important'),
                (r'#ff0000', r'#ff0000'),
            ]
        },
        'static/css/library.css': {
            'replacements': [
                # Update button colors
                (r'\.follow-btn.*background-color:\s*#ff0000', r'.follow-btn { background-color: #ff8c00 !important}'),
                (r'\.follow-btn.*background-color:\s*red', r'.follow-btn { background-color: #ff8c00 !important}'),
                
                # Keep red for focus states
                (r'\.follow-btn.*u-blink.*background-color:\s*red', r'.follow-btn .u-blink { background-color: red !important}'),
            ]
        },
        'static/css/profile.css': {
            'replacements': [
                # Update profile link colors
                (r'\.Profile-Link:focus.*color:\s*#ff0000', r'.Profile-Link:focus { color: #ff0000 !important}'),
                (r'\.Profile3-Link:focus.*color:\s*#ff0000', r'.Profile3-Link:focus { color: #ff0000 !important}'),
                
                # Keep red for focus borders
                (r'border-top:\s*#ff0000.*ridge', r'border-top: 5px ridge #ff0000 !important'),
                (r'border-right:\s*#ff0000.*ridge', r'border-right: 5px ridge #ff0000 !important'),
                (r'border-bottom:\s*#ff0000.*ridge', r'border-bottom: 5px ridge #ff0000 !important'),
                (r'border-left:\s*#ff0000.*ridge', r'border-left: 5px ridge #ff0000 !important'),
            ]
        }
    }
    
    for css_file, config in css_files.items():
        if os.path.exists(css_file):
            print(f"📝 Processing {css_file}...")
            
            # Read current content
            with open(css_file, 'r') as f:
                content = f.read()
            
            original_content = content
            changes_made = 0
            
            # Apply replacements
            for pattern, replacement in config['replacements']:
                if re.search(pattern, content, re.IGNORECASE):
                    content = re.sub(pattern, replacement, content, flags=re.IGNORECASE)
                    changes_made += 1
                    print(f"  ✅ Applied: {pattern[:50]}...")
            
            # Only write if changes were made
            if changes_made > 0:
                # Create backup
                backup_file = css_file + '.final_backup'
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
    
    print(f"\n✅ Updated {files_updated} CSS files with !important declarations!")
    
    # Create final theme CSS with !important
    create_final_theme_css()
    
    return files_updated > 0

def create_final_theme_css():
    """Create final theme CSS with !important overrides"""
    print("🎨 Creating final theme CSS with !important...")
    
    final_theme = """
/* ==========================================================
   MusicChain Final Orange/Golden Theme
   Using !important for style overrides
   ========================================================== */

/* CSS Variables */
:root {
    --primary-orange: #ff8c00;      /* Dark orange */
    --golden-orange: #ffa500;       /* Golden orange */
    --light-orange: #ffb347;        /* Light orange */
    --focus-red: #ff0000;           /* Keep red for focus */
    --bg-dark: #1a1a1a;
    --bg-light: #2d2d2d;
    --bg-panel: #404040;
}

/* ==========================================================
   GLOBAL OVERRIDES (!important)
   ========================================================== */

/* Primary Elements - Orange/Golden (!important) */
body {
    background-color: var(--bg-dark) !important;
    color: var(--golden-orange) !important;
}

.header, .navbar, .nav-container {
    background-color: var(--primary-orange) !important;
}

.button-primary, .btn-primary {
    background-color: var(--golden-orange) !important;
    color: white !important;
    border: 2px solid var(--primary-orange) !important;
}

/* Focus Elements - Keep Red (!important) */
a:link, a:visited, a:hover {
    color: var(--focus-red) !important;
}

button:focus, input:focus, .focus-element {
    border-color: var(--focus-red) !important;
    box-shadow: 0 0 5px rgba(255, 0, 0, 0.3) !important;
}

/* Headers - Orange/Golden (!important) */
h1, h2, h3, h4, h5, h6 {
    color: var(--golden-orange) !important;
}

/* Cards and Panels */
.card, .panel, .well {
    background-color: var(--bg-panel) !important;
    border: 1px solid var(--primary-orange) !important;
}

/* Navigation */
.nav-link, .menu-item {
    color: var(--golden-orange) !important;
}

.nav-link:hover, .menu-item:hover {
    color: var(--light-orange) !important;
}

/* Upload Elements */
.upload-area {
    border: 2px dashed var(--primary-orange) !important;
    background-color: var(--bg-light) !important;
}

.upload-button {
    background-color: var(--golden-orange) !important;
    color: white !important;
}

.upload-button:hover {
    background-color: var(--light-orange) !important;
}

/* Tables */
.table-striped > tbody > tr:nth-of-type(odd) {
    background-color: var(--bg-light) !important;
}

.table-hover > tbody > tr:hover {
    background-color: var(--light-orange) !important;
}

/* Footer */
.footer {
    background-color: var(--bg-dark) !important;
    border-top: 3px solid var(--primary-orange) !important;
}

/* Mobile Menu */
.mobile-menu {
    background-color: var(--primary-orange) !important;
}

.mobile-menu a {
    color: var(--golden-orange) !important;
}

.mobile-menu a:hover {
    background-color: var(--light-orange) !important;
}

/* Status Indicators */
.status-online { color: var(--golden-orange) !important; }
.status-success { color: #28a745 !important; }
.status-error { color: var(--focus-red) !important; }

/* Blockchain Elements */
.block-new {
    border-left: 5px solid var(--golden-orange) !important;
}

.transaction-pending {
    color: var(--light-orange) !important;
}

.transaction-confirmed {
    color: #28a745 !important;
}

/* Player Controls */
.play-button {
    background-color: var(--golden-orange) !important;
    color: white !important;
    border: 3px solid var(--primary-orange) !important;
}

.play-button:hover {
    background-color: var(--light-orange) !important;
}

/* Volume Slider */
.volume-slider {
    background: var(--primary-dark-orange) !important;
}

.volume-slider::-webkit-slider-thumb {
    background: var(--golden-orange) !important;
}

/* Utility Classes */
.text-orange { color: var(--golden-orange) !important; }
.text-light-orange { color: var(--light-orange) !important; }
.bg-orange { background-color: var(--primary-dark-orange) !important; }
.bg-light-orange { background-color: var(--light-orange) !important; }
.border-orange { border-color: var(--primary-dark-orange) !important; }
.border-golden { border-color: var(--golden-orange) !important; }

/* Responsive */
@media (max-width: 768px) {
    .mobile-header {
        background-color: var(--primary-orange) !important;
    }
}
"""
    
    with open('static/css/orange_theme_final.css', 'w') as f:
        f.write(final_theme)
    
    print("✅ Created: static/css/orange_theme_final.css")
    return True

def show_final_status():
    """Show final color status"""
    print("🎯 Final Color Status:")
    
    # Check if final theme exists
    if os.path.exists('static/css/orange_theme_final.css'):
        print("  ✅ Final theme CSS created with !important")
        print("  📋 Add to HTML: <link rel='stylesheet' href='{{ url_for('static', filename='css/orange_theme_final.css') }}'>")
    
    # Count current colors in main CSS
    if os.path.exists('static/css/main.css'):
        with open('static/css/main.css', 'r') as f:
            content = f.read()
        orange_count = content.count('#ff8c00') + content.count('#ffa500')
        red_count = content.count('#ff0000') + content.lower().count('red')
        print(f"  📊 main.css: {orange_count} orange, {red_count} red")
    
    print("")
    print("🎯 Recommendation:")
    print("  📋 Use orange_theme_final.css for best results")
    print("  🔧 Contains !important overrides for all styles")
    print("  🎨 Professional orange/golden theme with red focus elements")

if __name__ == "__main__":
    print("🚀 MusicChain Final Color Fix")
    print("🎨 Using !important for style overrides")
    print("="*60)
    print("")
    
    if final_color_fix():
        print("")
        show_final_status()
