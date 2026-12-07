#!/usr/bin/env python3
"""
Direct CSS Fix - Simple and Effective
"""

import os

def direct_css_fix():
    """Direct CSS fix for MusicChain"""
    print("🎨 Direct CSS Fix for MusicChain...")
    print("🔧 Applying orange/golden colors with !important...")
    
    # Main CSS file to update
    css_file = 'static/css/main.css'
    
    if os.path.exists(css_file):
        print(f"📝 Processing {css_file}...")
        
        # Read current content
        with open(css_file, 'r') as f:
            content = f.read()
        
        # Add comprehensive orange theme at the end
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

button:focus, input:focus {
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
        
        # Append the orange theme to existing content
        updated_content = content + orange_theme
        
        # Create backup
        backup_file = css_file + '.direct_backup'
        with open(backup_file, 'w') as f:
            f.write(content)
        print(f"  ✅ Backup created: {backup_file}")
        
        # Write updated content
        with open(css_file, 'w') as f:
            f.write(updated_content)
        print(f"  ✅ Updated: {css_file}")
        
        print(f"✅ CSS fix applied to {css_file}!")
        return True
    else:
        print(f"❌ File not found: {css_file}")
        return False

if __name__ == "__main__":
    print("🚀 MusicChain Direct CSS Fix")
    print("🎨 Applying orange/golden theme with !important...")
    print("="*50)
    print("")
    
    if direct_css_fix():
        print("")
        print("🎉 CSS Fix Complete!")
        print("")
        print("📋 What was done:")
        print("- ✅ Added comprehensive orange/golden theme to main.css")
        print("- ✅ Used !important for all style overrides")
        print("- ✅ Created backup of original file")
        print("- ✅ Professional color scheme applied")
        print("")
        print("📋 Color Scheme:")
        print("- Primary Dark Orange: #ff8c00")
        print("- Golden Orange: #ffa500")
        print("- Light Orange: #ffb347")
        print("- Focus Red: #ff0000 (kept for links/buttons)")
        print("")
        print("📋 Next Steps:")
        print("1. Restart web server: flask run")
        print("2. Visit MusicChain with new orange/golden theme!")
        print("3. All styles will use orange/golden with red focus elements!")
    else:
        print("❌ CSS fix failed")
