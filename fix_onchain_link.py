#!/usr/bin/env python3
"""
Fix on-chain link redirect issue
"""

import pymysql
import sys
import os

def fix_onchain_link():
    """Fix on-chain link redirect issue"""
    
    print("🔧 Fixing On-Chain Link Redirect Issue")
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
            # 1. Check all templates for on-chain references
            templates_dir = '/root/MusicChain-iThree/musicchaini3/templates'
            
            print(f"📋 Fixing on-chain link in all templates...")
            
            for filename in os.listdir(templates_dir):
                if filename.endswith('.html'):
                    template_file = os.path.join(templates_dir, filename)
                    
                    with open(template_file, 'r') as f:
                        template_content = f.read()
                    
                    # Look for any on-chain references that point to wrong URL
                    fixed_content = template_content
                    
                    # Fix various on-chain references
                    if "url_for('on_chain')" in template_content:
                        fixed_content = template_content.replace(
                            "url_for('on_chain')",
                            "'/on_chain'"
                        )
                        print(f"   ✅ Fixed url_for('on_chain') in {filename}")
                    
                    if "url_for('onchain')" in template_content:
                        fixed_content = fixed_content.replace(
                            "url_for('onchain')",
                            "'/on_chain'"
                        )
                        print(f"   ✅ Fixed url_for('onchain') in {filename}")
                    
                    if "'/musicchainiThree'" in template_content and 'on-chain' in template_content.lower():
                        # This might be an on-chain link pointing to wrong place
                        lines = template_content.split('\n')
                        fixed_lines = []
                        
                        for line in lines:
                            if 'on-chain' in line.lower() and "'/musicchainiThree'" in line:
                                fixed_line = line.replace("'/musicchainiThree'", "'/on_chain'")
                                fixed_lines.append(fixed_line)
                                print(f"   ✅ Fixed on-chain link in {filename}")
                            else:
                                fixed_lines.append(line)
                        
                        fixed_content = '\n'.join(fixed_lines)
                    
                    # Write the fixed template if changes were made
                    if fixed_content != template_content:
                        with open(template_file, 'w') as f:
                            f.write(fixed_content)
            
            # 2. Also check app.py for any redirect issues
            app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            
            with open(app_path, 'r') as f:
                app_content = f.read()
            
            print(f"📋 Checking app.py for redirect issues...")
            
            # Make sure on_chain route exists and doesn't redirect
            if '@app.route(\'/on_chain\')' not in app_content:
                lines = app_content.split('\n')
                fixed_lines = []
                
                for line in lines:
                    fixed_lines.append(line)
                    
                    # Add on-chain route after other routes
                    if '@app.route(\'/ix3\')' in line:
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
                        print(f"   ✅ Added on_chain route to app.py")
                        break
                
                # Write the fixed app.py
                with open(app_path, 'w') as f:
                    f.write('\n'.join(fixed_lines))
            
            print(f"\n🎉 On-chain link fix completed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/on_chain")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_onchain_link()
