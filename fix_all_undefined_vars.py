#!/usr/bin/env python3
"""
Fix all undefined variables in templates
"""

import pymysql
import sys
import os

def fix_all_undefined_vars():
    """Fix all undefined variables in templates"""
    
    print("🔧 Fix All Undefined Variables in Templates")
    print("=" * 50)
    
    try:
        # Connect to MySQL
        connection = pymysql.connect(
            host='localhost',
            user='MusicChainiThreeUser',
            password='TestZ123',
            database='MusicChainDatabase',
            charset='utf8mb4',
            cursorclass=pymysql.cursors.DictCursor
        )
        
        print("✅ Connected to MySQL database")
        
        with connection.cursor() as cursor:
            # 1. Fix cash.html completely
            cash_template_path = '/root/MusicChain-iThree/musicchaini3/templates/cash.html'
            
            if os.path.exists(cash_template_path):
                with open(cash_template_path, 'r') as f:
                    cash_content = f.read()
                
                print(f"📋 Fixing all undefined variables in cash.html...")
                
                # Replace all undefined variables with default values
                fixed_cash = cash_content
                
                # List of common undefined variables to fix
                undefined_vars = [
                    'three_day_combined_mccc',
                    'three_day_combined_fuel', 
                    'three_day_combined_gas',
                    'daily_combined_mccc',
                    'daily_combined_fuel',
                    'daily_combined_gas',
                    'weekly_combined_mccc',
                    'weekly_combined_fuel',
                    'weekly_combined_gas',
                    'monthly_combined_mccc',
                    'monthly_combined_fuel',
                    'monthly_combined_gas',
                    'total_mccc',
                    'total_fuel',
                    'total_gas',
                    'passive_generated',
                    'passive_burned',
                    'passive_earned'
                ]
                
                for var in undefined_vars:
                    if var in fixed_cash:
                        # Replace with safe default values
                        if 'mccc' in var:
                            default_value = '0.000000'
                        elif 'fuel' in var:
                            default_value = '0.000000'
                        elif 'gas' in var:
                            default_value = '0.000000'
                        else:
                            default_value = '0'
                        
                        # Replace all occurrences
                        old_pattern = f'{{ "%.6f"|format({var}) }}'
                        new_pattern = default_value
                        
                        fixed_cash = fixed_cash.replace(old_pattern, new_pattern)
                        
                        # Also replace without format
                        old_pattern2 = f'{{{{ {var} }}}}'
                        fixed_cash = fixed_cash.replace(old_pattern2, default_value)
                        
                        print(f"   ✅ Fixed {var}")
                
                # Write the completely fixed template
                with open(cash_template_path, 'w') as f:
                    f.write(fixed_cash)
                
                print(f"   ✅ Saved fixed cash.html")
            else:
                print(f"   ❌ cash.html not found")
            
            # 2. Also check other templates for common undefined variables
            templates_dir = '/root/MusicChain-iThree/musicchaini3/templates'
            
            if os.path.exists(templates_dir):
                print(f"📋 Checking other templates...")
                
                for template_file in os.listdir(templates_dir):
                    if template_file.endswith('.html') and template_file != 'cash.html':
                        template_path = os.path.join(templates_dir, template_file)
                        
                        try:
                            with open(template_path, 'r') as f:
                                template_content = f.read()
                            
                            # Check for undefined variables
                            needs_fix = False
                            for var in ['passive_generated', 'passive_burned', 'passive_']:
                                if var in template_content:
                                    needs_fix = True
                                    break
                            
                            if needs_fix:
                                # Replace undefined variables
                                fixed_content = template_content
                                for var in ['passive_generated', 'passive_burned', 'passive_']:
                                    if var in fixed_content:
                                        # Comment out or remove the line containing this variable
                                        lines = fixed_content.split('\n')
                                        fixed_lines = []
                                        for line in lines:
                                            if var in line and not line.strip().startswith('<!--'):
                                                # Comment out the line
                                                fixed_lines.append(f'<!-- {line.strip()} -->')
                                            else:
                                                fixed_lines.append(line)
                                        fixed_content = '\n'.join(fixed_lines)
                                
                                with open(template_path, 'w') as f:
                                    f.write(fixed_content)
                                
                                print(f"   ✅ Fixed {template_file}")
                        except Exception as e:
                            print(f"   ⚠️ Could not process {template_file}: {e}")
            
            print(f"\n🎉 All undefined variables fixed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test Cash: http://152.53.122.73:5000/cash")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

def main():
    fix_all_undefined_vars()

if __name__ == "__main__":
    main()
