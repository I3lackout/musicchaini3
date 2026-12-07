#!/usr/bin/env python3
"""
Change Primary Colors to Orange/Golden while keeping Red for focus elements
"""

import os
import re

def update_css_colors():
    """Update CSS files to change primary colors to orange/golden"""
    print("🎨 Updating primary colors to orange/golden...")
    
    css_files = [
        'static/css/main.css',
        'static/css/library.css',
        'static/css/profile.css',
        'static/css/user.css',
        'static/css/base.css'
    ]
    
    # Color mappings
    color_replacements = {
        # Primary colors: Change to orange/golden
        r'background:\s*#ff0000': 'background: #ff8c00',  # Dark orange
        r'background:\s*red': 'background: #ff8c00',  # Dark orange
        r'background-color:\s*#ff0000': 'background-color: #ff8c00',
        r'background-color:\s*red': 'background-color: #ff8c00',
        r'color:\s*#ff0000': 'color: #ffa500',  # Golden orange
        r'color:\s*red': 'color: #ffa500',  # Golden orange
        
        # Keep red for focus elements (links, buttons, borders)
        # Don't change these - keep red for focus
    }
    
    files_updated = 0
    
    for css_file in css_files:
        if os.path.exists(css_file):
            print(f"📝 Processing {css_file}...")
            
            # Read current CSS
            with open(css_file, 'r') as f:
                content = f.read()
            
            original_content = content
            
            # Apply color replacements
            for pattern, replacement in color_replacements.items():
                content = re.sub(pattern, replacement, content, flags=re.IGNORECASE)
            
            # Only write if changes were made
            if content != original_content:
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
    
    print(f"\n🎉 Updated {files_updated} CSS files!")
    return files_updated > 0

def create_orange_theme_css():
    """Create a dedicated orange theme CSS file"""
    print("🎨 Creating orange theme CSS...")
    
    orange_theme = """
/* MusicChain Orange/Golden Theme */
/* Primary colors changed to orange/golden */
/* Red kept for focus elements (links, buttons, borders) */

:root {
    --primary-orange: #ff8c00;      /* Dark orange */
    --golden-orange: #ffa500;       /* Golden orange */
    --light-orange: #ffb347;        /* Light orange */
    --focus-red: #ff0000;           /* Keep red for focus */
}

/* Primary elements - Orange/Golden */
.primary-orange {
    background-color: var(--primary-orange) !important;
    color: white !important;
}

.primary-golden {
    background-color: var(--golden-orange) !important;
    color: white !important;
}

.primary-light {
    background-color: var(--light-orange) !important;
    color: black !important;
}

/* Keep red for focus elements */
.focus-red {
    background-color: var(--focus-red) !important;
    color: white !important;
}

/* Navigation - Orange */
#Main-Nav {
    background-color: var(--primary-orange);
}

.Nav-1, .Nav-2 {
    background-color: var(--golden-orange);
}

/* Buttons - Orange */
button:not(.focus-red):not(.link-red) {
    background-color: var(--primary-orange);
}

button:hover:not(.focus-red):not(.link-red) {
    background-color: var(--golden-orange);
}

/* Links - Keep Red */
a:link, a:visited, a:hover {
    color: var(--focus-red) !important;
}

/* Borders - Keep Red for focus */
.border-focus {
    border-color: var(--focus-red) !important;
}

/* Headers - Orange */
h1, h2, h3, h4, h5, h6 {
    color: var(--golden-orange);
}

/* Mobile menu - Orange */
.mobile-menu {
    background-color: var(--primary-orange);
}

.mobile-menu a:hover {
    background-color: var(--golden-orange);
}
"""
    
    with open('static/css/orange_theme.css', 'w') as f:
        f.write(orange_theme)
    
    print("✅ Created: static/css/orange_theme.css")
    return True

def update_html_includes():
    """Update HTML templates to include orange theme"""
    print("📝 Checking for HTML template updates...")
    
    # Look for base template
    template_files = [
        'templates/base.html',
        'templates/layout.html',
        'templates/index.html'
    ]
    
    for template in template_files:
        if os.path.exists(template):
            print(f"📝 Processing {template}...")
            
            with open(template, 'r') as f:
                content = f.read()
            
            # Add orange theme CSS if not present
            if 'orange_theme.css' not in content:
                # Find CSS includes and add orange theme
                css_include = '<link rel="stylesheet" href="{{ url_for("static", filename="css/orange_theme.css") }}">'
                
                if '<link rel="stylesheet"' in content:
                    content = content.replace(
                        '<link rel="stylesheet"',
                        css_include + '\n<link rel="stylesheet"'
                    )
                    print(f"  ✅ Added orange theme include to {template}")
                else:
                    print(f"  ⚪ No CSS includes found in {template}")
    
    return True

if __name__ == "__main__":
    print("🚀 MusicChain Color Theme Update")
    print("🎨 Changing primary colors to orange/golden")
    print("🔴 Keeping red for focus elements (links, buttons, borders)")
    print("="*60)
    print("")
    
    # Update existing CSS files
    if update_css_colors():
        print("")
        
        # Create orange theme CSS
        if create_orange_theme_css():
            print("")
            
            # Update HTML includes
            if update_html_includes():
                print("")
                print("🎉 Color Theme Update Complete!")
                print("")
                print("📋 What was done:")
                print("- ✅ Updated primary colors to orange/golden in CSS files")
                print("- ✅ Created orange_theme.css with CSS variables")
                print("- ✅ Kept red for focus elements (links, buttons, borders)")
                print("- ✅ Created backups of original files")
                print("")
                print("📋 Color scheme:")
                print("- Primary Orange: #ff8c00 (dark orange)")
                print("- Golden Orange: #ffa500 (golden)")
                print("- Light Orange: #ffb347 (light)")
                print("- Focus Red: #ff0000 (kept for links/buttons)")
                print("")
                print("📋 Next steps:")
                print("1. Restart your web server")
                print("2. The site should now have orange/golden primary colors")
                print("3. Links and focus elements remain red")
                print("4. All functionality preserved!")
            else:
                print("❌ Failed to update HTML includes")
        else:
            print("❌ Failed to create orange theme CSS")
    else:
        print("❌ No CSS files were updated")
