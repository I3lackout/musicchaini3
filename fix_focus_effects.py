#!/usr/bin/env python3
"""
Fix focus effects to match mobile app offchain color scheme
Replace all red/orange focus effects with proper offchain colors
"""
import sys
import os

def fix_focus_effects():
    """Fix focus effects to match mobile app colors"""
    
    print("🎨 Fixing focus effects to match mobile app colors...")
    
    # Find all HTML templates with focus effects
    template_dirs = [
        'templates',
        'MusicChainDesktopiThree/musicchaini3/templates'
    ]
    
    focus_fixes = {
        # Replace red/orange focus with offchain colors
        'outline: 2px solid #ff6b6b;': 'outline: 2px solid #4a5568;',  # Offchain green
        'outline: 2px solid #ff8c00;': 'outline: 2px solid #4a5568;',  # Offchain green
        'outline: 2px solid #ff4500;': 'outline: 2px solid #4a5568;',  # Offchain green
        'border-color: #ff6b6b;': 'border-color: #4a5568;',      # Offchain green
        'border-color: #ff8c00;': 'border-color: #4a5568;',      # Offchain green
        'border-color: #ff4500;': 'border-color: #4a5568;',      # Offchain green
        'box-shadow: 0 0 0 3px rgba(255, 107, 107, 0.5);': 'box-shadow: 0 0 0 3px rgba(74, 85, 104, 0.5);',  # Offchain green shadow
        'box-shadow: 0 0 0 3px rgba(255, 140, 0, 0.5);': 'box-shadow: 0 0 0 3px rgba(74, 85, 104, 0.5);',  # Offchain green shadow
        'box-shadow: 0 0 0 3px rgba(255, 69, 0, 0.5);': 'box-shadow: 0 0 0 3px rgba(74, 85, 104, 0.5);',  # Offchain green shadow
        
        # Replace red text with offchain colors
        'color: #ff0000;': 'color: #4a5568;',           # Offchain green
        'color: #ff6b6b;': 'color: #4a5568;',           # Offchain green
        'color: #ff8c00;': 'color: #4a5568;',           # Offchain green
        'color: #ff4500;': 'color: #4a5568;',           # Offchain green
        'color: #dc3545;': 'color: #4a5568;',           # Offchain green
        
        # Replace red backgrounds with offchain colors
        'background-color: #ff0000;': 'background-color: #4a5568;',  # Offchain green
        'background-color: #ff6b6b;': 'background-color: #4a5568;',  # Offchain green
        'background-color: #ff8c00;': 'background-color: #4a5568;',  # Offchain green
        'background-color: #ff4500;': 'background-color: #4a5568;',  # Offchain green
        'background: #ff0000;': 'background: #4a5568;',           # Offchain green
        'background: #ff6b6b;': 'background: #4a5568;',           # Offchain green
        'background: #ff8c00;': 'background: #4a5568;',           # Offchain green
        'background: #ff4500;': 'background: #4a5568;',           # Offchain green
        
        # Replace orange/yellow with offchain colors
        'color: #ffa500;': 'color: #4a5568;',           # Offchain green
        'color: #ff9800;': 'color: #4a5568;',           # Offchain green
        'color: #ffc107;': 'color: #4a5568;',           # Offchain green
        'background-color: #ffa500;': 'background-color: #4a5568;',  # Offchain green
        'background-color: #ff9800;': 'background-color: #4a5568;',  # Offchain green
        'background-color: #ffc107;': 'background-color: #4a5568;',  # Offchain green
    }
    
    templates_fixed = 0
    css_files_fixed = 0
    
    for template_dir in template_dirs:
        if os.path.exists(template_dir):
            print(f"\n📁 Checking templates in: {template_dir}")
            
            # Fix HTML templates
            for filename in os.listdir(template_dir):
                if filename.endswith('.html'):
                    filepath = os.path.join(template_dir, filename)
                    
                    with open(filepath, 'r', encoding='utf-8') as f:
                        content = f.read()
                    
                    original_content = content
                    changes_made = 0
                    
                    # Apply all focus fixes
                    for old_style, new_style in focus_fixes.items():
                        if old_style in content:
                            content = content.replace(old_style, new_style)
                            changes_made += 1
                    
                    if changes_made > 0:
                        with open(filepath, 'w', encoding='utf-8') as f:
                            f.write(content)
                        print(f"  ✅ Fixed {filename}: {changes_made} focus color changes")
                        templates_fixed += 1
            
            # Check for CSS files
            css_dir = os.path.join(template_dir, 'static', 'css')
            if os.path.exists(css_dir):
                print(f"  📁 Checking CSS files in: {css_dir}")
                
                for filename in os.listdir(css_dir):
                    if filename.endswith('.css'):
                        filepath = os.path.join(css_dir, filename)
                        
                        with open(filepath, 'r', encoding='utf-8') as f:
                            content = f.read()
                        
                        original_content = content
                        changes_made = 0
                        
                        # Apply all focus fixes
                        for old_style, new_style in focus_fixes.items():
                            if old_style in content:
                                content = content.replace(old_style, new_style)
                                changes_made += 1
                        
                        if changes_made > 0:
                            with open(filepath, 'w', encoding='utf-8') as f:
                                f.write(content)
                            print(f"  ✅ Fixed {filename}: {changes_made} focus color changes")
                            css_files_fixed += 1
    
    print(f"\n🎯 Focus Effect Fix Summary:")
    print(f"  📄 HTML templates fixed: {templates_fixed}")
    print(f"  🎨 CSS files fixed: {css_files_fixed}")
    print(f"  🎨 Total focus color changes applied: {templates_fixed + css_files_fixed}")
    
    return templates_fixed + css_files_fixed > 0

def create_focus_css_override():
    """Create a CSS override file for focus effects"""
    
    print("\n🎨 Creating focus CSS override...")
    
    css_content = """
/* MusicChain Offchain Focus Effects - Override */
/* Replaces all red/orange focus effects with offchain green theme */

/* Focus outlines - Offchain Green */
:focus {
    outline: 2px solid #4a5568 !important;
    border-color: #4a5568 !important;
    box-shadow: 0 0 0 3px rgba(74, 85, 104, 0.5) !important;
}

/* Focus backgrounds - Offchain Green */
.focus-active {
    background-color: #4a5568 !important;
    color: white !important;
}

/* Button focus states */
button:focus {
    outline: 2px solid #4a5568 !important;
    border-color: #4a5568 !important;
    box-shadow: 0 0 0 3px rgba(74, 85, 104, 0.3) !important;
}

/* Input focus states */
input:focus, textarea:focus, select:focus {
    outline: 2px solid #4a5568 !important;
    border-color: #4a5568 !important;
    box-shadow: 0 0 0 3px rgba(74, 85, 104, 0.3) !important;
}

/* Link focus states */
a:focus {
    outline: 2px solid #4a5568 !important;
    color: #4a5568 !important;
}

/* Custom MusicChain focus classes */
.musicchain-focus {
    outline: 2px solid #4a5568 !important;
    border-color: #4a5568 !important;
}

.offchain-highlight {
    background-color: #4a5568 !important;
    color: white !important;
}

/* Remove all red focus effects */
:focus-visible {
    outline: 2px solid #4a5568 !important;
}
"""
    
    # Create override CSS file
    css_dir = 'static/css'
    if not os.path.exists(css_dir):
        os.makedirs(css_dir)
    
    css_file = os.path.join(css_dir, 'focus-effects.css')
    
    with open(css_file, 'w', encoding='utf-8') as f:
        f.write(css_content)
    
    print(f"  ✅ Created focus override CSS: {css_file}")
    
    # Also create in alternative location
    alt_css_dir = 'MusicChainDesktopiThree/musicchaini3/static/css'
    if os.path.exists(alt_css_dir):
        alt_css_file = os.path.join(alt_css_dir, 'focus-effects.css')
        
        with open(alt_css_file, 'w', encoding='utf-8') as f:
            f.write(css_content)
        
        print(f"  ✅ Created alternative focus CSS: {alt_css_file}")
    
    return True

def main():
    """Main focus fix function"""
    
    print("🚀 Fixing focus effects to match mobile app offchain colors...")
    
    # Fix existing templates and CSS
    files_changed = fix_focus_effects()
    
    # Create override CSS
    css_created = create_focus_css_override()
    
    print(f"\n🎯 Focus Effect Fix Complete!")
    print(f"📝 Files modified: {files_changed}")
    print(f"🎨 CSS override created: {css_created}")
    print(f"\n📱 Mobile app color scheme:")
    print(f"  🎨 Offchain focus: #4a5568 (green)")
    print(f"  🚫 Replaced red/orange focus effects")
    print(f"\n🔄 Restart server and refresh browser to see changes")

if __name__ == "__main__":
    main()
