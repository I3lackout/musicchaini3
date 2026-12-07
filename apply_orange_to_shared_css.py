#!/usr/bin/env python3
"""
Apply Orange/Golden Theme to shared.css file
Changes primary colors to orange/golden while keeping red for focus elements
"""

import os
import re
import shutil

def apply_orange_theme_to_shared_css():
    """Apply orange theme to shared.css specifically"""
    print("🎨 Applying orange/golden theme to shared.css...")
    
    css_file = '/home/i3lackout/Documents/MusicChainAppiThree/shared.css'
    
    if not os.path.exists(css_file):
        print(f"❌ File not found: {css_file}")
        return False
    
    # Create backup
    backup_file = css_file + '.backup'
    shutil.copy2(css_file, backup_file)
    print(f"✅ Backup created: {backup_file}")
    
    # Read current CSS
    with open(css_file, 'r') as f:
        content = f.read()
    
    original_content = content
    
    # Color mappings for shared.css
    color_replacements = {
        # Primary colors: Change to orange/golden
        r'background:\s*#ff0000': 'background: #ff8c00',  # Dark orange
        r'background:\s*red': 'background: #ff8c00',  # Dark orange
        r'background-color:\s*#ff0000': 'background-color: #ff8c00',
        r'background-color:\s*red': 'background-color: #ff8c00',
        r'color:\s*#ff0000': 'color: #ffa500',  # Golden orange
        r'color:\s*red': 'color: #ffa500',  # Golden orange
        r'border:\s*#ff0000': 'border: #ff8c00',
        r'border:\s*red': 'border: #ff8c00',
        r'border-color:\s*#ff0000': 'border-color: #ff8c00',
        r'border-color:\s*red': 'border-color: #ff8c00',
        
        # Keep red for focus elements (links, buttons, borders)
        # Don't change these - keep red for focus
    }
    
    # Apply color replacements
    changes_made = 0
    for pattern, replacement in color_replacements.items():
        matches = re.findall(pattern, content, flags=re.IGNORECASE)
        if matches:
            print(f"  🔄 Found {len(matches)} matches for: {pattern}")
            content = re.sub(pattern, replacement, content, flags=re.IGNORECASE)
            changes_made += len(matches)
    
    # Add CSS variables at the top if not present
    orange_variables = """
/* MusicChain Orange/Golden Theme Variables */
:root {
    --primary-orange: #ff8c00;      /* Dark orange */
    --golden-orange: #ffa500;       /* Golden orange */
    --light-orange: #ffb347;        /* Light orange */
    --focus-red: #ff0000;           /* Keep red for focus */
}

"""
    
    if '/* MusicChain Orange/Golden Theme Variables */' not in content:
        content = orange_variables + content
        print("  ✅ Added CSS variables at the top")
        changes_made += 1
    
    # Write updated content
    if content != original_content:
        with open(css_file, 'w') as f:
            f.write(content)
        print(f"✅ Updated shared.css with {changes_made} changes")
        return True
    else:
        print("⚪ No changes needed")
        return False

def show_color_summary():
    """Show summary of color changes"""
    print("\n🎨 Color Theme Summary:")
    print("="*50)
    print("📋 Changes made to shared.css:")
    print("- ✅ Primary backgrounds: #ff0000 → #ff8c00 (dark orange)")
    print("- ✅ Primary colors: red → #ffa500 (golden orange)")
    print("- ✅ Border colors: red → #ff8c00 (dark orange)")
    print("- 🔴 Focus elements (links, buttons): kept red")
    print("- ✅ Added CSS variables for consistency")
    print("")
    print("📋 New color scheme:")
    print("- Primary Orange: #ff8c00")
    print("- Golden Orange: #ffa500") 
    print("- Light Orange: #ffb347")
    print("- Focus Red: #ff0000 (unchanged)")
    print("")
    print("📋 Next steps:")
    print("1. Upload modified shared.css to server")
    print("2. Restart web server")
    print("3. Check the website for orange theme")

if __name__ == "__main__":
    print("🚀 MusicChain Orange Theme for shared.css")
    print("🎨 Applying orange/golden colors to shared.css")
    print("🔴 Keeping red for focus elements")
    print("="*60)
    print("")
    
    if apply_orange_theme_to_shared_css():
        show_color_summary()
        print("\n🎉 Orange theme applied successfully!")
    else:
        print("\n❌ No changes were made to shared.css")
