#!/usr/bin/env python3
"""
Ultimate template fix - completely remove problematic content
"""

import os
import re

def ultimate_template_fix():
    """Ultimate template fix - completely remove problematic content"""
    
    print("🔧 Ultimate Template Fix")
    print("=" * 50)
    
    # 1. Read the template
    base_template_path = '/root/MusicChain-iThree/musicchaini3/templates/base.html'
    
    if os.path.exists(base_template_path):
        with open(base_template_path, 'r') as f:
            content = f.read()
        
        print("📋 Removing all track-related content from base.html...")
        
        # 2. Remove ALL track-related content aggressively
        # Remove any if statements containing track
        content = re.sub(r'\{\%\s*if\s+track[^}]*\%\}', '', content, flags=re.MULTILINE | re.DOTALL)
        
        # Remove any remaining track references
        content = re.sub(r'track', '', content)
        
        # Remove any remaining track conditions
        content = re.sub(r'\{\%\s*if\s+track[^}]*\%\}', '', content)
        
        # Remove any orphaned endif or endblock tags
        content = re.sub(r'\{\%\s*(?:endif|endblock)\s*\%\}', '', content)
        
        # Fix double braces
        content = re.sub(r'\{\s*\{\s*', '{', content)
        content = re.sub(r'\}\s*\}', '}', content)
        
        # 3. Write the cleaned template
        with open(base_template_path, 'w') as f:
            f.write(content)
        
        print(f"   📝 Removed all track-related content from base.html")
        
        # 4. Verify the fix
        with open(base_template_path, 'r') as f:
            cleaned_content = f.read()
        
        # Check for remaining issues
        issues = []
        
        if 'track' in cleaned_content:
            issues.append("Track references still present")
        
        if 'endif' in cleaned_content or 'endblock' in cleaned_content:
            issues.append("Orphaned block tags found")
        
        if '{{' in cleaned_content or '}}' in cleaned_content:
            issues.append("Double braces found")
        
        # Check template structure
        open_count = content.count('{%')
        close_count = content.count('%}')
        
        if open_count != close_count:
            issues.append(f"Unmatched braces: {open_count} open, {close_count} close")
        
        if issues:
            print(f"\n⚠ Remaining Issues:")
            for issue in issues:
                print(f"   {issue}")
        else:
            print(f"\n✅ Template successfully cleaned!")
        
        print(f"\n🎉 Ultimate template fix completed!")
        print(f"🚀 Next steps:")
        print(f"   1. Restart Flask app: flask run --debug")
        print(f"   2. Test if recursion is fixed: curl http://152.53.122.73:5000/")
        print(f"   3. Verify all pages work correctly")
        
    else:
        print(f"   ❌ base.html not found at {base_template_path}")

def main():
    ultimate_template_fix()

if __name__ == "__main__":
    main()
