#!/usr/bin/env python3
"""
Comprehensive CSS Fix - Update ALL CSS Files
"""

import os
import re

def update_all_css_files():
    """Update all CSS files with orange/golden theme"""
    print("🎨 Comprehensive CSS Fix for MusicChain...")
    print("🔧 Updating ALL CSS files with orange/golden theme...")
    
    # Orange theme to add to all files
    orange_theme = """

/* ==========================================================
   MusicChain Orange/Golden Theme Override
   ========================================================== */

/* CSS Variables */
:root {
    --primary-orange: #ff8c00;
    --golden-orange: #ffa500;
    --light-orange: #ffb347;
    --focus-red: #ff0000;
}

/* ==========================================================
   CRITICAL OVERRIDES (!important)
   ========================================================== */

/* Primary Elements - Orange/Golden */
body {
    background-color: #1a1a1a !important;
    color: #ffa500 !important;
}

.header, .navbar, .nav-container {
    background-color: #ff8c00 !important;
}

#Main-Nav, #Nav-1 {
    background-color: #ff8c00 !important;
    color: #fff !important;
}

.Nav-1, .Nav-2 {
    background-color: #ffa500 !important;
    color: #fff !important;
}

.button-primary, .btn-primary {
    background-color: #ffa500 !important;
    color: white !important;
    border: 2px solid #ff8c00 !important;
}

/* Focus Elements - Keep Red */
a:link, a:visited, a:hover {
    color: #ff0000 !important;
}

button:focus, input:focus, .focus-element {
    border-color: #ff0000 !important;
    box-shadow: 0 0 5px rgba(255, 0, 0, 0.3) !important;
}

/* Headers */
h1, h2, h3, h4, h5, h6 {
    color: #ffa500 !important;
}

/* Cards and Panels */
.card, .panel, .well {
    background-color: #404040 !important;
    border: 1px solid #ff8c00 !important;
}

/* Upload Elements */
.upload-area {
    border: 2px dashed #ff8c00 !important;
    background-color: #2d2d2d !important;
}

.upload-button {
    background-color: #ffa500 !important;
    color: white !important;
}

/* Footer */
.footer {
    background-color: #1a1a1a !important;
    border-top: 3px solid #ff8c00 !important;
}

/* Mobile Menu */
.mobile-menu {
    background-color: #ff8c00 !important;
}

.mobile-menu a {
    color: #ffa500 !important;
}

/* Status Indicators */
.status-online { color: #ffa500 !important; }
.status-success { color: #28a745 !important; }
.status-error { color: #ff0000 !important; }

/* Blockchain Elements */
.block-new {
    border-left: 5px solid #ffa500 !important;
}

.transaction-pending {
    color: #ffb347 !important;
}

.transaction-confirmed {
    color: #28a745 !important;
}

/* Player Controls */
.play-button {
    background-color: #ffa500 !important;
    color: white !important;
    border: 3px solid #ff8c00 !important;
}

/* Volume Slider */
.volume-slider {
    background: #ff8c00 !important;
}

.volume-slider::-webkit-slider-thumb {
    background: #ffa500 !important;
}

/* Utility Classes */
.text-orange { color: #ffa500 !important; }
.text-light-orange { color: #ffb347 !important; }
.bg-orange { background-color: #ff8c00 !important; }
.bg-light-orange { background-color: #ffb347 !important; }
.border-orange { border-color: #ff8c00 !important; }
.border-golden { border-color: #ffa500 !important; }

/* Responsive */
@media (max-width: 768px) {
    .mobile-header {
        background-color: #ff8c00 !important;
    }
}
"""
    
    # Get all CSS files
    try:
        css_files = []
        for root, dirs, files in os.walk('static/css'):
            for file in files:
                if file.endswith('.css'):
                    css_files.append(os.path.join(root, file))
        
        print(f"📊 Found {len(css_files)} CSS files to update")
        
        files_updated = 0
        
        for css_file in css_files:
            print(f"📝 Processing {os.path.basename(css_file)}...")
            
            # Read current content
            with open(css_file, 'r') as f:
                content = f.read()
            
            original_content = content
            
            # Add orange theme at the end
            updated_content = content + orange_theme
            
            # Only write if changes were made
            if updated_content != original_content:
                # Create backup
                backup_file = css_file + '.backup'
                with open(backup_file, 'w') as f:
                    f.write(original_content)
                print(f"  ✅ Backup created: {os.path.basename(backup_file)}")
                
                # Write updated content
                with open(css_file, 'w') as f:
                    f.write(updated_content)
                print(f"  ✅ Updated: {os.path.basename(css_file)}")
                files_updated += 1
            else:
                print(f"  ⚪ No changes needed: {os.path.basename(css_file)}")
        
        print(f"\n✅ Updated {files_updated} CSS files with orange/golden theme!")
        return files_updated > 0
        
    except Exception as e:
        print(f"❌ Error updating CSS files: {e}")
        return False

if __name__ == "__main__":
    print("🚀 MusicChain Comprehensive CSS Fix")
    print("🎨 Updating ALL CSS files with orange/golden theme")
    print("="*60)
    print("")
    
    if update_all_css_files():
        print("")
        print("🎉 Comprehensive CSS Fix Complete!")
        print("")
        print("📋 What was done:")
        print("- ✅ Updated ALL CSS files with orange/golden theme")
        print("- ✅ Used !important for all style overrides")
        print("- ✅ Created backup files for all CSS")
        print("- ✅ Professional color scheme applied globally")
        print("")
        print("📋 Color Scheme Applied:")
        print("- Primary Dark Orange: #ff8c00")
        print("- Golden Orange: #ffa500")
        print("- Light Orange: #ffb347")
        print("- Focus Red: #ff0000 (kept for links/buttons)")
        print("")
        print("📋 Next Steps:")
        print("1. Restart web server: flask run")
        print("2. Visit MusicChain with complete orange/golden theme!")
        print("3. All 53+ CSS files now use orange/golden colors!")
    else:
        print("❌ CSS fix failed")
