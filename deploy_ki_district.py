#!/usr/bin/env python3
"""
KI District Deployment Script
Registers the KI District blueprint and sets up necessary components
"""

import os
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

def create_theater_icon():
    """Create a placeholder theater icon if it doesn't exist"""
    icon_path = project_root / "static" / "img" / "theater.png"
    
    if not icon_path.exists():
        print("📁 Creating placeholder theater icon...")
        # Create a simple SVG-based PNG placeholder
        # For now, we'll copy an existing icon as placeholder
        existing_icons = [
            "insight.png", "diary.png", "visionary_aspiration.png"
        ]
        
        for icon in existing_icons:
            src_path = project_root / "static" / "img" / icon
            if src_path.exists():
                import shutil
                shutil.copy2(src_path, icon_path)
                print(f"✅ Copied {icon} as theater.png placeholder")
                break
        else:
            print("⚠️  No existing icons found to copy. Please create theater.png manually")

def register_ki_district_blueprint():
    """Add KI District blueprint registration to app.py"""
    app_py_path = project_root / "app.py"
    
    if not app_py_path.exists():
        print("❌ app.py not found!")
        return False
    
    # Read current app.py
    with open(app_py_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Check if KI District is already registered
    if 'ki_district_bp' in content:
        print("✅ KI District blueprint already registered")
        return True
    
    # Find the import section and add KI District import
    import_line = "from musicchaini3.blueprints.ki_district import ki_district_bp"
    
    # Find blueprint registration section
    blueprint_section_start = content.find("# --- Register blueprints ---")
    if blueprint_section_start == -1:
        blueprint_section_start = content.find("app.register_blueprint(")
        if blueprint_section_start == -1:
            print("❌ Could not find blueprint registration section")
            return False
    
    # Insert import before blueprint registration
    insert_pos = blueprint_section_start
    import_insert = f"{import_line}\n\n    "
    
    # Insert blueprint registration
    registration_line = "app.register_blueprint(ki_district_bp)"
    
    # Find a good place to insert the registration
    lines = content.split('\n')
    new_lines = []
    added_import = False
    added_registration = False
    
    for i, line in enumerate(lines):
        # Add import before blueprint registration
        if not added_import and 'register_blueprint' in line and 'from' not in line:
            new_lines.append(import_line)
            new_lines.append('')
            added_import = True
        
        new_lines.append(line)
        
        # Add registration after first blueprint registration
        if not added_registration and 'app.register_blueprint(' in line and added_import:
            new_lines.append(f"    app.register_blueprint(ki_district_bp)")
            added_registration = True
            break
    
    # If we didn't find a good spot, add at the end
    if not added_registration:
        new_lines.append('')
        new_lines.append('# KI District Blueprint')
        new_lines.append('app.register_blueprint(ki_district_bp)')
    
    # Write back to app.py
    with open(app_py_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(new_lines))
    
    print("✅ KI District blueprint registered in app.py")
    return True

def verify_files():
    """Verify all KI District files exist"""
    required_files = [
        "blueprints/ki_district.py",
        "blueprints/templates/ki_district/home.html",
        "blueprints/templates/ki_district/ring.html", 
        "blueprints/templates/ki_district/theater.html",
        "static/css/ki_district.css"
    ]
    
    missing_files = []
    for file_path in required_files:
        full_path = project_root / file_path
        if not full_path.exists():
            missing_files.append(file_path)
    
    if missing_files:
        print("❌ Missing files:")
        for file in missing_files:
            print(f"   - {file}")
        return False
    
    print("✅ All KI District files found")
    return True

def update_insights_templates():
    """Update insights templates with theater link if not already done"""
    insights_files = [
        "templates/insights.html",
        "templates/insights_diary.html"
    ]
    
    for template_file in insights_files:
        template_path = project_root / template_file
        if not template_path.exists():
            continue
            
        with open(template_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        if 'ki_district' in content:
            print(f"✅ {template_file} already has theater link")
            continue
        
        print(f"⚠️  {template_file} needs theater link added")

def main():
    """Main deployment function"""
    print("🚀 KI District Deployment Script")
    print("=" * 40)
    
    # Verify files exist
    if not verify_files():
        print("❌ Deployment failed: Missing files")
        return False
    
    # Create theater icon
    create_theater_icon()
    
    # Register blueprint
    if not register_ki_district_blueprint():
        print("❌ Failed to register blueprint")
        return False
    
    # Check insights templates
    update_insights_templates()
    
    print("\n✅ KI District deployment complete!")
    print("\n📋 Next steps:")
    print("1. Restart your Flask application")
    print("2. Visit /ki-musicchain-district/home")
    print("3. Test the Theater functionality")
    print("4. Create a proper theater.png icon if needed")
    
    return True

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
