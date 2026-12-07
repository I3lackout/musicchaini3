#!/usr/bin/env python3
"""
Fix missing blueprint endpoint
"""

import pymysql
import sys
import os

def fix_missing_blueprint():
    """Fix missing blueprint endpoint"""
    
    print("🔧 Fixing Missing Blueprint Endpoint")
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
            
            print(f"📋 Fixing missing blueprint endpoint...")
            
            # 2. Add missing on_chain route
            if '@app.route(\'/on_chain\')' not in app_content:
                # Find where to add the route (after other routes)
                lines = app_content.split('\n')
                fixed_lines = []
                
                for line in lines:
                    fixed_lines.append(line)
                    
                    # Add on_chain route after other routes
                    if '@app.route(\'/musicchainiThree\')' in line:
                        fixed_lines.extend([
                            '',
                            '@app.route(\'/on_chain\')',
                            '@login_required',
                            'def on_chain():',
                            '    """On-Chain page"""',
                            '    from flask import render_template',
                            '    return render_template(\'on_chain.html\')',
                            ''
                        ])
                        print(f"   ✅ Added on_chain route")
                        break
                
                # Write the fixed app.py
                with open(app_path, 'w') as f:
                    f.write('\n'.join(fixed_lines))
            
            print(f"   ✅ Added on_chain route")
            
            # 3. Fix template reference
            template_path = '/root/MusicChain-iThree/musicchaini3/templates/base.html'
            
            with open(template_path, 'r') as f:
                template_content = f.read()
            
            # Fix the template reference
            if "url_for('on_chain_bp.on_chain')" in template_content:
                fixed_template = template_content.replace(
                    "url_for('on_chain_bp.on_chain')",
                    "url_for('on_chain')"
                )
                
                with open(template_path, 'w') as f:
                    f.write(fixed_template)
                
                print(f"   ✅ Fixed template reference")
            
            print(f"\n🎉 Missing blueprint endpoint fixed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_missing_blueprint()
