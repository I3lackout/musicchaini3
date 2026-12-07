#!/usr/bin/env python3
"""
Targeted line fix - rewrite specific problematic line
"""

import os

def targeted_line_fix():
    """Targeted line fix - rewrite specific problematic line"""
    
    print("🎯 Targeted Line Fix")
    print("=" * 50)
    
    # 1. Rewrite the specific problematic line 486
    base_template_path = '/root/MusicChain-iThree/musicchaini3/templates/base.html'
    
    if os.path.exists(base_template_path):
        with open(base_template_path, 'r') as f:
            lines = f.readlines()
        
        print("📋 Targeting specific line 486 in base.html...")
        
        # Find and rewrite line 486 (0-indexed as 485)
        fixed_lines = []
        for i, line in enumerate(lines):
            if i == 485:  # Line 486
                # Replace the problematic line with a safe one
                original_line = line.strip()
                new_line = '        {% if track and track.id %}\n'
                print(f"   🔄 Line {i+1}: {original_line}")
                print(f"   ✅ Becomes: {new_line.strip()}")
                fixed_lines.append(new_line)
            else:
                fixed_lines.append(line)
        
        # Write the fixed template
        with open(base_template_path, 'w') as f:
            f.writelines(fixed_lines)
        
        print(f"   📝 Successfully rewrote line 486")
        
        # 2. Verify the fix
        with open(base_template_path, 'r') as f:
            fixed_content = f.read()
        
        # Check if the problematic pattern is gone
        if '{% if track %}' not in fixed_content:
            print(f"   ✅ Successfully removed problematic track condition")
        else:
            print(f"   ⚠ Track condition still present")
        
        print(f"\n🎉 Targeted line fix completed!")
        print(f"🚀 Next steps:")
        print(f"   1. Restart Flask app: flask run --debug")
        print(f"   2. Test if recursion is fixed: curl http://152.53.122.73:5000/")
        print(f"   3. Verify all pages work correctly")
        
    else:
        print(f"   ❌ base.html not found at {base_template_path}")

def main():
    targeted_line_fix()

if __name__ == "__main__":
    main()
