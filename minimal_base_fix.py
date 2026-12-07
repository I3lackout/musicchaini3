#!/usr/bin/env python3
"""
Minimal base.html fix - replace problematic condition
"""

import os

def minimal_base_fix():
    """Minimal base.html fix - replace problematic condition"""
    
    print("🔧 Minimal Base HTML Fix")
    print("=" * 50)
    
    # 1. Replace the problematic condition with a safe one
    base_template_path = '/root/MusicChain-iThree/musicchaini3/templates/base.html'
    
    if os.path.exists(base_template_path):
        with open(base_template_path, 'r') as f:
            content = f.read()
        
        print("📋 Replacing problematic track condition in base.html...")
        
        fixes_applied = 0
        
        # Fix 1: Replace {% if track %} with a safe condition
        content = content.replace(
            '{% if track %}',
            '{% if track and track.id %}'
        )
        fixes_applied += 1
        
        # Fix 2: Replace any remaining problematic track conditions
        content = content.replace(
            '{% if track is not none %}',
            '{% if track and track.id %}'
        )
        fixes_applied += 1
        
        # Write the fixed template
        with open(base_template_path, 'w') as f:
            f.write(content)
        
        print(f"   📝 Applied {fixes_applied} minimal fixes")
        
        # 2. Verify the fix
        with open(base_template_path, 'r') as f:
            fixed_content = f.read()
        
        # Check if problematic patterns are gone
        if '{% if track %}' not in fixed_content and '{% if track is not none %}' not in fixed_content:
            print(f"   ✅ Successfully replaced problematic track conditions")
        else:
            print(f"   ⚠ Some problematic conditions still present")
        
        # Check for comment tag issues
        if '{#' in fixed_content:
            print(f"   ⚠ Comment tags found - this should not happen with minimal fix")
        else:
            print(f"   ✅ No comment tag issues found")
        
        print(f"\n🎉 Minimal base fix completed!")
        print(f"🚀 Next steps:")
        print(f"   1. Restart Flask app: flask run --debug")
        print(f"   2. Test if recursion is fixed: curl http://152.53.122.73:5000/")
        print(f"   3. Verify all pages work correctly")
        
    else:
        print(f"   ❌ base.html not found at {base_template_path}")

def main():
    minimal_base_fix()

if __name__ == "__main__":
    main()
