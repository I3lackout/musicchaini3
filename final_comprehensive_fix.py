#!/usr/bin/env python3
"""
Final comprehensive fix for safe_commit and passive_generated
"""

import pymysql
import sys
import os

def final_comprehensive_fix():
    """Final comprehensive fix for safe_commit and passive_generated"""
    
    print("🔧 Final Comprehensive Fix")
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
            # 1. Fix the app.py - add safe_commit function
            app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            
            with open(app_path, 'r') as f:
                app_content = f.read()
            
            print(f"📋 Adding safe_commit function...")
            
            # 2. Add safe_commit function at the beginning
            if 'def safe_commit(session):' not in app_content:
                # Find where to add the function (after imports)
                lines = app_content.split('\n')
                fixed_lines = []
                
                for line in lines:
                    fixed_lines.append(line)
                    
                    # Add safe_commit function after Flask imports
                    if 'from flask import Flask' in line:
                        fixed_lines.extend([
                            '',
                            '# Database utility functions',
                            'def safe_commit(session):',
                            '    """Safe commit for database sessions"""',
                            '    try:',
                            '        session.commit()',
                            '        return True',
                            '    except Exception as e:',
                            '        session.rollback()',
                            '        return False',
                            ''
                        ])
                        print(f"   ✅ Added safe_commit function")
                        break
                
                # Write the fixed app.py
                with open(app_path, 'w') as f:
                    f.write('\n'.join(fixed_lines))
            
            # 3. Fix the template
            template_path = '/root/MusicChain-iThree/musicchaini3/templates/musicchainiThree.html'
            
            with open(template_path, 'r') as f:
                template_content = f.read()
            
            print(f"📋 Removing passive_generated line...")
            
            # 4. Remove the problematic line completely
            if '<!-- <span class="passive-span">🏆' in template_content:
                lines = template_content.split('\n')
                fixed_lines = []
                
                for line in lines:
                    # Skip the problematic line
                    if '<!-- <span class="passive-span">🏆' in line:
                        print(f"   ✅ Removed passive_generated line")
                        continue
                    fixed_lines.append(line)
                
                # Write the fixed template
                with open(template_path, 'w') as f:
                    f.write('\n'.join(fixed_lines))
            
            print(f"\n🎉 Final comprehensive fix completed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/musicchainiThree")
            print(f"🌐 Test: http://152.53.122.73:5000/ix3")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    final_comprehensive_fix()
