#!/usr/bin/env python3
"""
Remove problematic line - completely remove the recursion cause
"""

import os

def remove_problematic_line():
    """Remove problematic line - completely remove the recursion cause"""
    
    print("🗑️ Remove Problematic Line")
    print("=" * 50)
    
    # 1. Completely remove the problematic line 486
    base_template_path = '/root/MusicChain-iThree/musicchaini3/templates/base.html'
    
    if os.path.exists(base_template_path):
        with open(base_template_path, 'r') as f:
            lines = f.readlines()
        
        print("📋 Removing problematic line 486 from base.html...")
        
        # Find and completely remove line 486 (0-indexed as 485)
        fixed_lines = []
        for i, line in enumerate(lines):
            if i == 485:  # Line 486
                original_line = line.strip()
                print(f"   🗑️ Removing line {i+1}: {original_line}")
                # Replace with empty line - completely remove the condition
                fixed_lines.append('        \n')  # Empty line with proper indentation
                continue
            else:
                fixed_lines.append(line)
        
        # Write the fixed template
        with open(base_template_path, 'w') as f:
            f.writelines(fixed_lines)
        
        print(f"   📝 Completely removed problematic line 486")
        
        # 2. Verify the fix
        with open(base_template_path, 'r') as f:
            fixed_content = f.read()
        
        # Check if the problematic pattern is gone
        if '{% if track %}' not in fixed_content and '{% if track is not none %}' not in fixed_content:
            print(f"   ✅ Successfully removed all track conditions")
        else:
            print(f"   ⚠ Some track conditions still present")
        
        print(f"\n🎉 Problematic line removal completed!")
        print(f"🚀 Next steps:")
        print(f"   1. Restart Flask app: flask run --debug")
        print(f"   2. Test if recursion is fixed: curl http://152.53.122.73:5000/")
        print(f"   3. Verify all pages work correctly")
        
    else:
        print(f"   ❌ base.html not found at {base_template_path}")

def main():
    remove_problematic_line()

if __name__ == "__main__":
    main()
