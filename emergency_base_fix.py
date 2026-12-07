#!/usr/bin/env python3
"""
Emergency base.html fix - direct manual fix
"""

import os

def emergency_base_fix():
    """Emergency base.html fix - direct manual fix"""
    
    print("🚨 Emergency Base HTML Fix")
    print("=" * 50)
    
    # 1. Fix the specific recursion error in base.html
    base_template_path = '/root/MusicChain-iThree/musicchaini3/templates/base.html'
    
    if os.path.exists(base_template_path):
        with open(base_template_path, 'r') as f:
            template_content = f.read()
        
        print("📋 Emergency fixing recursion error in base.html...")
        
        # Fix the specific problematic condition
        # Find and replace the problematic pattern
        fixes_applied = 0
        
        # Fix the malformed condition that causes recursion
        original_pattern = '{% if track is not none %} is not none %}'
        fixed_pattern = '{% if track is not none %}'
        
        if original_pattern in template_content:
            template_content = template_content.replace(original_pattern, fixed_pattern)
            fixes_applied += 1
            print(f"   ✅ Fixed recursion pattern: {original_pattern} -> {fixed_pattern}")
        
        # Also fix any other problematic patterns
        template_content = template_content.replace(
            '{% if track %}',
            '{% if track is not none %}'
        )
        fixes_applied += 1
        
        # Write the fixed template
        with open(base_template_path, 'w') as f:
            f.write(template_content)
        
        print(f"   📝 Applied {fixes_applied} emergency fixes")
        
        # 2. Verify the fix
        with open(base_template_path, 'r') as f:
            fixed_content = f.read()
        
        # Check if problematic pattern is gone
        if original_pattern not in fixed_content:
            print(f"   ✅ Successfully fixed recursion error")
        else:
            print(f"   ⚠ Recursion pattern still present")
        
        print(f"\n🎉 Emergency base fix completed!")
        print(f"🚀 Next steps:")
        print(f"   1. Restart Flask app: flask run --debug")
        print(f"   2. Test if recursion is fixed: curl http://152.53.122.73:5000/")
        print(f"   3. Verify all pages work correctly")
    
    else:
        print(f"   ❌ base.html not found at {base_template_path}")

def main():
    emergency_base_fix()

if __name__ == "__main__":
    main()
