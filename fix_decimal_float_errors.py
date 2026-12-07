#!/usr/bin/env python3
"""
Fix Decimal/float type errors in musicchain routes
"""

import os
import sys
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from decimal import Decimal
import re

def fix_decimal_float_errors():
    """Fix Decimal/float type errors in app.py"""
    app_py_path = "/home/i3lackout/Documents/musicchaini3_backup_extracted/app.py"
    
    print("🔧 Fixing Decimal/float type errors in app.py...")
    
    try:
        with open(app_py_path, 'r') as f:
            content = f.read()
        
        # Fix 1: Convert float literals to Decimal in calculations
        # Find patterns like "some_decimal + 0.0" and fix them
        patterns_to_fix = [
            # Pattern: Decimal value + float literal
            (r'(\w+\.\w+\s*\+\s*)(\d+\.\d+)', r'\1Decimal("\2")'),
            (r'(\d+\.\d+\s*\+\s*)(\w+\.\w+)', r'Decimal("\1")\2'),
            
            # Pattern: func.sum() + float
            (r'(func\.sum\([^)]+\)\s*\+\s*)(\d+\.\d+)', r'\1Decimal("\2")'),
            (r'(\d+\.\d+\s*\+\s*)(func\.sum\([^)]+\))', r'Decimal("\1")\2'),
            
            # Pattern: Decimal arithmetic with mixed types
            (r'(\w+\.\w+\s*\*\s*)(\d+\.\d+)', r'\1Decimal("\2")'),
            (r'(\d+\.\d+\s*\*\s*)(\w+\.\w+)', r'Decimal("\1")\2'),
            
            # Pattern: Common float values that should be Decimal
            (r'(\+|\-|\*|\/)\s*0\.0\b', r'\1 Decimal("0.0")'),
            (r'(\+|\-|\*|\/)\s*1\.0\b', r'\1 Decimal("1.0")'),
            (r'(\+|\-|\*|\/)\s*0\.01\b', r'\1 Decimal("0.01")'),
            (r'(\+|\-|\*|\/)\s*0\.1\b', r'\1 Decimal("0.1")'),
        ]
        
        changes_made = 0
        for pattern, replacement in patterns_to_fix:
            matches = re.findall(pattern, content)
            if matches:
                print(f"   Found {len(matches)} matches for pattern: {pattern[:50]}...")
                content = re.sub(pattern, replacement, content)
                changes_made += len(matches)
        
        # Fix 2: Add Decimal import if not present
        if 'from decimal import Decimal' not in content:
            # Find the first import section and add Decimal import
            import_pattern = r'(from decimal import[^\\n]*\\n)'
            if re.search(import_pattern, content):
                content = re.sub(import_pattern, r'\1', content)
            else:
                # Add after first import block
                first_import = re.search(r'(import[^\\n]*\\n)', content)
                if first_import:
                    content = content.replace(first_import.group(0), first_import.group(0) + 'from decimal import Decimal\\n')
                else:
                    # Add at the very beginning
                    content = 'from decimal import Decimal\\n\\n' + content
            print("   Added Decimal import")
            changes_made += 1
        
        # Fix 3: Specific fixes for known problem areas
        specific_fixes = [
            # Fix musicchain_burned_resources calculations
            (r'musicchain_burned_resources\s*=\s*db\.session\.query\([^)]+\)', 
             'musicchain_burned_resources = db.session.query(func.cast(func.sum(MusicChainLog.fuel_delta), Decimal).label("burned_fuel"), func.cast(func.sum(MusicChainLog.gas_delta), Decimal).label("burned_gas"), func.cast(func.sum(MusicChainLog.mccc_delta), Decimal).label("burned_mccc"), func.cast(func.sum(MusicChainLog.itc_delta), Decimal).label("burned_itc"))'),
            
            # Fix Track.artistname.label() issues
            (r'Track\.artistname\.label\("artist_username"\)', 
             'Track.artistname.label("artist_username")'),
        ]
        
        for pattern, replacement in specific_fixes:
            if re.search(pattern, content):
                print(f"   Applied specific fix: {pattern[:50]}...")
                content = re.sub(pattern, replacement, content)
                changes_made += 1
        
        # Write the fixed content back
        with open(app_py_path, 'w') as f:
            f.write(content)
        
        print(f"✅ Successfully applied {changes_made} fixes to app.py")
        return True
        
    except Exception as e:
        print(f"❌ Error fixing Decimal/float errors: {e}")
        return False

def main():
    """Execute Decimal/float error fixes"""
    print("🚀 DECIMAL/FLOAT TYPE ERROR FIX")
    print("=" * 60)
    
    success = fix_decimal_float_errors()
    
    print("\n" + "=" * 60)
    if success:
        print("🎉 DECIMAL/FLOAT TYPE ERROR FIX COMPLETE!")
        print("🔄 MusicChain routes should now work without type errors!")
    else:
        print("⚠️ Issues encountered during fix")
    print("=" * 60)

if __name__ == "__main__":
    main()
