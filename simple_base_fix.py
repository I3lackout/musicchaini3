#!/usr/bin/env python3
"""
Simple base.html fix - remove problematic line
"""

import os

def simple_base_fix():
    """Simple base.html fix - remove problematic line"""
    
    print("🔧 Simple Base HTML Fix")
    print("=" * 50)
    
    # 1. Remove the problematic line 486 entirely
    base_template_path = '/root/MusicChain-iThree/musicchaini3/templates/base.html'
    
    if os.path.exists(base_template_path):
        with open(base_template_path, 'r') as f:
            lines = f.readlines()
        
        print("📋 Removing problematic line 486 from base.html...")
        
        # Find and remove the problematic line
        fixed_lines = []
        for i, line in enumerate(lines):
            # Skip the problematic line 486 (0-indexed, so line 485)
            if i == 485 and '{% if track is not none %}' in line:
                print(f"   🗑️ Removing line {i+1}: {line.strip()}")
                continue
            # Also skip any similar problematic lines
            elif '{% if track' in line and 'is not none' in line:
                print(f"   🗑️ Removing similar line {i+1}: {line.strip()}")
                continue
            else:
                fixed_lines.append(line)
        
        # Write the fixed template
        with open(base_template_path, 'w') as f:
            f.writelines(fixed_lines)
        
        print(f"   📝 Removed problematic lines from base.html")
        
        # 2. Verify the fix
        with open(base_template_path, 'r') as f:
            fixed_content = f.read()
        
        # Check if problematic patterns are gone
        if '{% if track is not none %}' not in fixed_content:
            print(f"   ✅ Successfully removed problematic track conditions")
        else:
            print(f"   ⚠ Some problematic conditions still present")
        
        # Check for comment tag issues
        if '{#' in fixed_content:
            print(f"   ⚠ Comment tags found - may need manual review")
        
        print(f"\n🎉 Simple base fix completed!")
        print(f"🚀 Next steps:")
        print(f"   1. Restart Flask app: flask run --debug")
        print(f"   2. Test if recursion is fixed: curl http://152.53.122.73:5000/")
        print(f"   3. Verify all pages work correctly")
        
    else:
        print(f"   ❌ base.html not found at {base_template_path}")

def main():
    simple_base_fix()

if __name__ == "__main__":
    main()
