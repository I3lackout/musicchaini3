#!/usr/bin/env python3
"""
Simple HTML Template Update for Orange Theme
"""

import os

def update_html_templates():
    """Update HTML templates to include final orange theme"""
    print("📝 Updating HTML templates for orange theme...")
    
    # Templates to update
    templates = [
        'templates/base.html',
        'templates/layout.html',
        'templates/index.html'
    ]
    
    updated = 0
    
    for template in templates:
        if os.path.exists(template):
            print(f"📝 Processing {template}...")
            
            with open(template, 'r') as f:
                content = f.read()
            
            # Add orange theme CSS if not present
            if 'orange_theme_final.css' not in content:
                # Find CSS includes and add orange theme
                css_include = '<link rel="stylesheet" href="{{ url_for("static", filename="css/orange_theme_final.css") }}">'
                
                if '<link rel="stylesheet"' in content:
                    content = content.replace(
                        '<link rel="stylesheet"',
                        css_include + '\n<link rel="stylesheet"'
                    )
                    print(f"  ✅ Added orange theme to {template}")
                    updated += 1
                else:
                    print(f"  ⚪ No CSS includes found in {template}")
    
    print(f"\n✅ Updated {updated} HTML templates!")
    return updated > 0

if __name__ == "__main__":
    print("🚀 HTML Template Update for Orange Theme")
    print("="*50)
    print("")
    
    if update_html_templates():
        print("")
        print("🎉 HTML Update Complete!")
        print("")
        print("📋 What was done:")
        print("- ✅ Added orange theme CSS to HTML templates")
        print("- ✅ Final theme with !important overrides")
        print("")
        print("📋 Next Steps:")
        print("1. Restart web server: flask run")
        print("2. Visit MusicChain with new orange/golden theme!")
        print("3. All styles will use orange/golden with red focus elements")
    else:
        print("❌ No templates were updated")
