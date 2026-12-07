#!/usr/bin/env python3
"""
Fix missing Jinja2 format_time filter
"""

import pymysql
import sys
import os

def fix_jinja_filter():
    """Fix missing Jinja2 format_time filter"""
    
    print("🔧 Fixing Missing Jinja2 Filter")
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
            
            print(f"📋 Adding format_time filter to Flask app...")
            
            # 2. Add format_time filter to Flask app
            filter_code = '''

# Add custom Jinja2 filters
@app.template_filter('format_time')
def format_time(seconds):
    """Format seconds as time display"""
    if not seconds:
        return "0:00"
    
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"
'''
            
            # 3. Add the filter before the routes
            if '@app.template_filter('format_time')' not in app_content:
                # Find where to insert the filter (after Flask app creation)
                lines = app_content.split('\n')
                fixed_lines = []
                
                for line in lines:
                    fixed_lines.append(line)
                    
                    # Add filter after Flask app creation
                    if 'app = Flask(__name__)' in line:
                        fixed_lines.append(filter_code)
                        print(f"   ✅ Added format_time filter")
                        break
                
                # Write the fixed app.py
                with open(app_path, 'w') as f:
                    f.write('\n'.join(fixed_lines))
            
            print(f"   ✅ Added format_time filter to app.py")
            
            print(f"\n🎉 Jinja2 filter fixed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_jinja_filter()
