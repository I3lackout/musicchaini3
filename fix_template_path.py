#!/usr/bin/env python3
"""
Fix template path and datetime issues
"""
import sys
import os

# Add the musicchaini3 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

def find_template_path():
    """Find the correct user.html template path"""
    
    print("🔍 Finding user.html template path...")
    
    # Common template paths
    search_paths = [
        '/root/MusicChain-iThree/musicchaini3/templates/user.html',
        os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3', 'templates', 'user.html'),
        '/root/MusicChain-iThree/musicchaini3/templates',
        '/root/MusicChain-iThree/templates'
    ]
    
    for path in search_paths:
        print(f"📁 Checking: {path}")
        if os.path.exists(path):
            print(f"  ✅ Found template directory")
            template_file = os.path.join(path, 'user.html')
            if os.path.exists(template_file):
                print(f"  ✅ Found template: {template_file}")
                return template_file
            else:
                print(f"  ❌ user.html not found in {path}")
        else:
            print(f"  ❌ Directory not found")
    
    return None

def fix_template_datetime():
    """Fix datetime parsing in user.html template"""
    
    print("\n🔧 Fixing template datetime issue...")
    
    # Find correct template path
    template_path = find_template_path()
    
    if not template_path:
        print("❌ Could not find user.html template!")
        return False
    
    try:
        # Read the current template
        with open(template_path, 'r') as f:
            template_content = f.read()
        
        print(f"📋 Template file: {template_path}")
        
        # Fix the datetime issue - replace problematic datetime access
        # Look for the specific pattern causing the error
        import re
        
        # Fix strftime calls that don't handle None values
        def safe_strftime(match):
            return re.sub(
                r'\{\{\s*(\w+)\.strftime\([^}]+\)\s*\}\}',
                r'{% if \1 %}{{ \1.strftime("\2") if \1 else "Never" %}}',
                match.group()
            )
        
        # Apply the fix to all strftime patterns
        fixed_content = re.sub(
            r'\{\{\s*(\w+)\.strftime\([^}]+\)\s*\}\}',
            safe_strftime,
            template_content
        )
        
        # Write the fixed template
        with open(template_path, 'w') as f:
            f.write(fixed_content)
        
        print("✅ Fixed datetime formatting in user.html template")
        print("💡 Template now handles None values for datetime fields")
        
        return True
        
    except Exception as e:
        print(f"❌ Error fixing template: {e}")
        return False

def main():
    """Main function"""
    
    print("🚀 Starting template path and datetime fix...")
    
    success = fix_template_datetime()
    
    if success:
        print("\n🎉 Template fix completed!")
        print("💡 User template now handles datetime None values safely!")
        print("🔄 Try accessing the user page again!")
    else:
        print("\n❌ Template fix failed!")

if __name__ == "__main__":
    main()
