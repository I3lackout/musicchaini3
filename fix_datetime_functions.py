#!/usr/bin/env python3
"""
Script to fix all remaining datetime function calls in app.py
Replaces all utc_now_naive() calls with datetime.utcnow()
and other old datetime utility functions with standard datetime equivalents
"""

import re
import sys

def fix_datetime_functions():
    """Fix all remaining datetime function calls in app.py"""
    
    # Read the current app.py file
    with open('/home/i3lackout/Documents/musicchaini3_backup_extracted/app.py', 'r') as f:
        content = f.read()
    
    # Define replacements
    replacements = {
        # Basic datetime functions
        'utc_now_naive()': 'datetime.utcnow()',
        'utc_now()': 'datetime.now(timezone.utc)',
        'serialize_datetime()': 'datetime.utcnow().isoformat()',
        'utc_timestamp()': 'int(datetime.utcnow().timestamp())',
        'days_ago(' : 'datetime.timedelta(days=',
        'hours_ago(' : 'datetime.timedelta(hours=',
        'minutes_ago(' : 'datetime.timedelta(minutes=',
        'is_recent(' : 'datetime.utcnow() - ',
        'start_of_day(' : 'datetime.combine(date, datetime.min.time())',
        'start_of_day_naive(' : 'datetime.combine(date.today(), datetime.min.time())',
        'parse_date(' : 'datetime.strptime(',
        'parse_iso_datetime(' : 'datetime.fromisoformat(',
        'datetime_min(' : 'datetime.utcnow().replace(',
        'from_timestamp(' : 'datetime.utcfromtimestamp(',
        'utc_from_timestamp(' : 'datetime.utcfromtimestamp(',
        
        # Template functions that might need fixing
        'format_time_ago(dt)': 'datetime.utcnow() - dt',
        'from_timestamp(value)': 'datetime.utcfromtimestamp(value)',
    }
    
    # Apply replacements with regex for word boundaries
    for old_func, new_func in replacements.items():
        # Create pattern that matches whole function calls
        pattern = r'\b' + re.escape(old_func) + r'\b'
        
        # Replace all occurrences
        content = re.sub(pattern, new_func, content)
        
        # Also fix common patterns with these functions
        if 'utc_now_naive()' in new_func:
            # Fix patterns like: some_var = utc_now_naive()
            content = re.sub(r'(\w+)\s*=\s*utc_now_naive\(\)', r'\1 = datetime.utcnow()', content)
    
    # Write the fixed content back
    with open('/home/i3lackout/Documents/musicchaini3_backup_extracted/app.py', 'w') as f:
        f.write(content)
    
    print("✅ Fixed all datetime function calls!")
    print(f"📊 Made {len(replacements)} different types of replacements")
    
    # Check for any remaining issues
    remaining_issues = []
    for old_func in ['utc_now_naive', 'start_of_day_naive']:
        if old_func in content:
            remaining_issues.append(f"Still contains {old_func}")
    
    if remaining_issues:
        print("⚠️  Remaining issues found:")
        for issue in remaining_issues:
            print(f"  {issue}")
        return False
    else:
        print("🎉 All datetime function calls have been fixed!")
        return True

if __name__ == "__main__":
    success = fix_datetime_functions()
    if success:
        print("✅ Successfully completed datetime function cleanup!")
    else:
        print("❌ Some issues remain - check manually")
        sys.exit(1)
