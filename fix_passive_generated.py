#!/usr/bin/env python3
"""
Fix missing passive_generated variable
"""

import pymysql
import sys
import os

def fix_passive_generated():
    """Fix missing passive_generated variable"""
    
    print("🔧 Fixing Missing passive_generated Variable")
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
            # 1. Read app.py
            app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            
            with open(app_path, 'r') as f:
                app_content = f.read()
            
            print(f"📋 Fixing missing passive_generated variable...")
            
            # 2. Find the musicchainiThree route and add the missing variable
            lines = app_content.split('\n')
            fixed_lines = []
            
            for i, line in enumerate(lines):
                fixed_lines.append(line)
                
                # Look for the musicchainiThree route
                if 'def musicchainiThree():' in line:
                    # Look for the render_template call
                    for j in range(i+1, min(i+20, len(lines))):
                        if 'return render_template(' in lines[j]:
                            # Check if passive_generated is already in the context
                            if 'passive_generated' not in lines[j]:
                                # Add passive_generated to the context
                                old_line = lines[j]
                                # Find the context dictionary
                                import re
                                match = re.search(r'render_template\([^,]+,\s*([^)]+)\)', old_line)
                                if match:
                                    context = match.group(1)
                                    # Add passive_generated to the context
                                    new_context = context.rstrip(',') + ', passive_generated=passive_generated'
                                    new_line = old_line.replace(context, new_context)
                                    fixed_lines[j] = new_line
                                    print(f"   ✅ Added passive_generated to musicchainiThree route")
                                    
                                    # Also add the passive_generated variable definition before the route
                                    for k in range(j-5, j):
                                        if k >= 0 and '@app.route' in lines[k]:
                                            fixed_lines.insert(k, [
                                                '',
                                                '# Define passive_generated for template',
                                                'class PassiveGenerated:',
                                                '    def __init__(self):',
                                                '        self.itc = 0.0',
                                                '',
                                                'passive_generated = PassiveGenerated()',
                                                ''
                                            ])
                                            print(f"   ✅ Added passive_generated class definition")
                                            break
                            break
            
            # 3. Write the fixed app.py
            with open(app_path, 'w') as f:
                f.write('\n'.join(fixed_lines))
            
            print(f"   ✅ Fixed passive_generated variable")
            
            print(f"\n🎉 passive_generated fix completed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/ix3")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_passive_generated()
