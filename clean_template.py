#!/usr/bin/env python3
"""
Clean template - remove all track conditions and fix syntax
"""

import os
import re

def clean_template():
    """Clean template - remove all track conditions and fix syntax"""
    
    print("🧹 Clean Template")
    print("=" * 50)
    
    # 1. Clean the entire template
    base_template_path = '/root/MusicChain-iThree/musicchaini3/templates/base.html'
    
    if os.path.exists(base_template_path):
        with open(base_template_path, 'r') as f:
            content = f.read()
        
        print("📋 Cleaning base.html template...")
        
        # Remove ALL track-related conditions
        content = re.sub(r'\{\%\s*if\s+track[^}]*\%\}', '', content)
        
        # Remove any remaining track references
        content = re.sub(r'\{\%\s*if\s+track[^}]*\%\}', '', content)
        
        # Fix orphaned endif tags
        content = re.sub(r'\{\%\s*endif\s*\%\}', '', content)
        
        # Fix any double braces
        content = re.sub(r'\{\{\s*\{\s*', '{', content)
        content = re.sub(r'\}\}\s*\}', '}', content)
        
        # Write the cleaned template
        with open(base_template_path, 'w') as f:
            f.write(content)
        
        print(f"   📝 Cleaned all track conditions and fixed syntax")
        
        # 2. Verify the fix
        with open(base_template_path, 'r') as f:
            cleaned_content = f.read()
        
        # Check for remaining issues
        issues = []
        
        if '{% if track' in cleaned_content:
            issues.append("Track conditions still present")
        
        if 'endif' in cleaned_content and 'if track' not in cleaned_content:
            issues.append("Orphaned endif tag found")
        
        if '{{' in cleaned_content or '}}' in cleaned_content:
            issues.append("Double braces found")
        
        if issues:
            print(f"\n⚠ Remaining Issues:")
            for issue in issues:
                print(f"   {issue}")
        else:
            print(f"\n✅ Template successfully cleaned!")
        
        print(f"\n🎉 Template cleaning completed!")
        print(f"🚀 Next steps:")
        print(f"   1. Restart Flask app: flask run --debug")
        print(f"   2. Test if recursion is fixed: curl http://152.53.122.73:5000/")
        print(f"   3. Verify all pages work correctly")
        
    else:
        print(f"   ❌ base.html not found at {base_template_path}")

def main():
    clean_template()

if __name__ == "__main__":
    main()
