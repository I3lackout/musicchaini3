#!/usr/bin/env python3
"""
Simple fix for Jinja2 filter
"""

import pymysql
import sys
import os

def simple_jinja_fix():
    """Simple fix for Jinja2 filter"""
    
    print("🔧 Simple Jinja2 Filter Fix")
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
            
            print(f"📋 Adding simple format_time filter...")
            
            # 2. Simple approach - just add the filter at the end
            filter_code = '''

# Add format_time filter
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
            
            # 3. Add filter to the end of the file
            fixed_content = app_content + filter_code
            
            # 4. Write the fixed app.py
            with open(app_path, 'w') as f:
                f.write(fixed_content)
            
            print(f"   ✅ Added format_time filter")
            
            print(f"\n🎉 Simple Jinja2 filter fix completed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    simple_jinja_fix()
