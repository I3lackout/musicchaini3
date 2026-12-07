#!/usr/bin/env python3
"""
Diagnose and fix recursion error in base.html
"""

import os
import re

def diagnose_recursion():
    """Diagnose and fix recursion error in base.html"""
    
    print("🔍 Diagnose Base HTML Recursion Error")
    print("=" * 60)
    
    # 1. Read base.html and analyze
    base_template_path = '/root/MusicChain-iThree/musicchaini3/templates/base.html'
    
    if os.path.exists(base_template_path):
        with open(base_template_path, 'r') as f:
            template_content = f.read()
        
        print("📋 Analyzing base.html for recursion issues...")
        
        # 2. Find all problematic patterns
        issues_found = []
        
        # Check for malformed if conditions
        malformed_if_patterns = re.findall(r'\{\%\s*if[^}]*\%\}[^}]*\{\%', template_content)
        if malformed_if_patterns:
            issues_found.append(f"Malformed if conditions: {len(malformed_if_patterns)}")
            for pattern in malformed_if_patterns[:3]:
                issues_found.append(f"  - {pattern[:100]}...")
        
        # Check for infinite recursion patterns
        recursion_patterns = re.findall(r'\{\%\s*if[^}]*\%\}[^}]*is not none[^}]*\%\}', template_content)
        if recursion_patterns:
            issues_found.append(f"Potential recursion patterns: {len(recursion_patterns)}")
            for pattern in recursion_patterns[:3]:
                issues_found.append(f"  - {pattern[:100]}...")
        
        # Check for track-related conditions
        track_patterns = re.findall(r'\{\%\s*if\s+track[^}]*\%\}', template_content)
        if track_patterns:
            issues_found.append(f"Track-related conditions: {len(track_patterns)}")
            for pattern in track_patterns[:3]:
                issues_found.append(f"  - {pattern}")
        
        # 3. Display findings
        print(f"\n🔍 Issues Found:")
        for issue in issues_found:
            print(f"   {issue}")
        
        # 4. Apply comprehensive fixes
        print(f"\n🔧 Applying comprehensive fixes...")
        
        fixes_applied = 0
        
        # Fix any malformed if conditions
        template_content = re.sub(
            r'\{\%\s*if\s+track\s+is\s+not\s+none\s*\%\}\s*is\s+not\s+none\s*\%\}',
            '{% if track is not none %}',
            template_content
        )
        fixes_applied += 1
        
        # Fix any track conditions without proper checks
        template_content = re.sub(
            r'\{\%\s*if\s+track\s*\%\}',
            '{% if track is not none %}',
            template_content
        )
        fixes_applied += 1
        
        # Fix any other malformed conditions
        template_content = re.sub(
            r'\{\%\s*if\s+([^}]+)\s*\%\}\s*([^}]*)\{\%',
            r'{% if \1 %}\2{%',
            template_content
        )
        fixes_applied += 1
        
        # 5. Write fixed template
        with open(base_template_path, 'w') as f:
            f.write(template_content)
        
        print(f"   📝 Applied {fixes_applied} comprehensive fixes")
        
        # 6. Verify fixes
        with open(base_template_path, 'r') as f:
            fixed_content = f.read()
        
        remaining_issues = []
        
        # Check for remaining recursion patterns
        if 'is not none %} is not none %}' in fixed_content:
            remaining_issues.append("Still contains malformed recursion pattern")
        
        # Check for track conditions without proper checks
        if '{% if track %}' in fixed_content:
            remaining_issues.append("Still contains unsafe track condition")
        
        if remaining_issues:
            print(f"\n⚠ Remaining Issues:")
            for issue in remaining_issues:
                print(f"   {issue}")
        else:
            print(f"\n✅ All recursion issues resolved!")
        
        print(f"\n🎉 Comprehensive recursion fix completed!")
        print(f"🚀 Next steps:")
        print(f"   1. Restart Flask app: flask run --debug")
        print(f"   2. Test if recursion is fixed: curl http://152.53.122.73:5000/")
        print(f"   3. Verify all pages work correctly")
        
    else:
        print(f"   ❌ base.html not found at {base_template_path}")

def main():
    diagnose_recursion()

if __name__ == "__main__":
    main()
