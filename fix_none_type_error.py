#!/usr/bin/env python3
"""
Fix NoneType error in format_time filter
"""

import pymysql
import sys
import os

def fix_none_type_error():
    """Fix NoneType error in format_time filter"""
    
    print("🔧 Fixing NoneType Error in Format Time")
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
            
            print(f"📋 Fixing NoneType error in format_time...")
            
            # 2. Fix the NoneType issue
            if 'total_seconds = int(seconds[0] if hasattr(seconds, \'__getitem__\') else seconds)' in app_content:
                fixed_content = app_content.replace(
                    'total_seconds = int(seconds[0] if hasattr(seconds, \'__getitem__\') else seconds)',
                    'total_seconds = int(seconds[0] if hasattr(seconds, \'__getitem__\') and seconds[0] is not None else seconds) if seconds is not None else 0'
                )
                
                with open(app_path, 'w') as f:
                    f.write(fixed_content)
                
                print(f"   ✅ Fixed NoneType error")
            
            print(f"\n🎉 NoneType error fix completed!")
            print(f"🚀 Restart Flask app to apply fixes:")
            print(f"   flask run --debug")
            print(f"🌐 Test: http://152.53.122.73:5000/")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    fix_none_type_error()
