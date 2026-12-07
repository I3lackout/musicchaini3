#!/usr/bin/env python3
"""
Fix datetime parsing issue in Jinja2 template
"""
import sys
import os

# Add the musicchaini3 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

def fix_user_template():
    """Fix datetime parsing in user.html template"""
    
    print("🔧 Fixing user.html template datetime issue...")
    
    try:
        # Read the current template
        template_path = os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3', 'templates', 'user.html')
        
        with open(template_path, 'r') as f:
            template_content = f.read()
        
        print(f"📋 Template file: {template_path}")
        
        # Fix the datetime issue - replace problematic datetime access
        # The issue is likely in line 225 where it accesses user attributes with datetime
        fixed_content = template_content.replace(
            '{{ p.sender_user.last_seen.strftime("%d-%m-%Y") }}',
            '{{ p.sender_user.last_seen.strftime("%d-%m-%Y") if p.sender_user.last_seen else "Never" }}'
        )
        
        # Also fix any other similar datetime formatting issues
        fixed_content = fixed_content.replace(
            '{{ p.sender_user.created_at.strftime("%d-%m-%Y") }}',
            '{{ p.sender_user.created_at.strftime("%d-%m-%Y") if p.sender_user.created_at else "Unknown" }}'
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
    
    print("🚀 Starting datetime template fix...")
    
    success = fix_user_template()
    
    if success:
        print("\n🎉 Template fix completed!")
        print("💡 User template now handles datetime None values safely!")
        print("🔄 Try accessing the user page again!")
    else:
        print("\n❌ Template fix failed!")

if __name__ == "__main__":
    main()
