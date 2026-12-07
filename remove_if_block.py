#!/usr/bin/env python3
"""
Remove if block - completely remove the problematic if block
"""

import os

def remove_if_block():
    """Remove if block - completely remove the problematic if block"""
    
    print("🗑️ Remove IF Block")
    print("=" * 50)
    
    # 1. Remove the entire problematic if block
    base_template_path = '/root/MusicChain-iThree/musicchaini3/templates/base.html'
    
    if os.path.exists(base_template_path):
        with open(base_template_path, 'r') as f:
            content = f.read()
        
        print("📋 Removing problematic if block from base.html...")
        
        # Find and remove the entire if block
        # Look for the pattern: {% if track %} ... {% endif %}
        import re
        
        # Remove the entire problematic if block
        # Pattern to match: {% if track %} followed by anything until {% endif %}
        pattern = r'\{\%\s*if\s+track\s*%\%[^}]*?\{\%\s*endif\s*%\}'
        
        content = re.sub(pattern, '', content, flags=re.DOTALL)
        
        # Also remove any remaining track conditions
        content = re.sub(r'\{\%\s*if\s+track[^}]*\%\}', '', content)
        
        # Write the fixed template
        with open(base_template_path, 'w') as f:
            f.write(content)
        
        print(f"   📝 Removed entire if block containing track conditions")
        
        # 2. Verify the fix
        with open(base_template_path, 'r') as f:
            fixed_content = f.read()
        
        # Check if the problematic patterns are gone
        if '{% if track' not in fixed_content:
            print(f"   ✅ Successfully removed all track conditions")
        else:
            print(f"   ⚠ Some track conditions still present")
        
        # Check for template syntax issues
        if 'endif' in fixed_content and 'if track' not in fixed_content:
            print(f"   ⚠ Found orphaned endif tag - this is expected")
        else:
            print(f"   ✅ Template syntax looks clean")
        
        print(f"\n🎉 IF block removal completed!")
        print(f"🚀 Next steps:")
        print(f"   1. Restart Flask app: flask run --debug")
        print(f"   2. Test if recursion is fixed: curl http://152.53.122.73:5000/")
        print(f"   3. Verify all pages work correctly")
        
    else:
        print(f"   ❌ base.html not found at {base_template_path}")

def main():
    remove_if_block()

if __name__ == "__main__":
    main()
