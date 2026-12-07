#!/usr/bin/env python3
"""
Check app.py timeline around 11.06.2026
"""

import pymysql
import sys
import os

def check_app_timeline():
    """Check app.py timeline around 11.06.2026"""
    
    print("🔧 Checking App.py Timeline")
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
            
            print(f"📋 Checking app.py around 11.06.2026...")
            
            # 2. Look for any references to that date
            lines = app_content.split('\n')
            
            # Search for date references
            date_references = []
            for i, line in enumerate(lines):
                if '11.06.2026' in line or '2026-06-11' in line or '06-11-2026' in line:
                    date_references.append((i+1, line.strip()))
                    print(f"   📅 Found date reference at line {i+1}: {line.strip()}")
            
            # 3. Look for backup-related code
            backup_references = []
            for i, line in enumerate(lines):
                if 'backup' in line.lower() or 'restore' in line.lower():
                    backup_references.append((i+1, line.strip()))
                    print(f"   📦 Found backup reference at line {i+1}: {line.strip()}")
            
            # 4. Show context around key areas
            print(f"\n📊 Summary:")
            print(f"   Date references found: {len(date_references)}")
            print(f"   Backup references found: {len(backup_references)}")
            
            # 5. Show lines around potential issues
            print(f"\n📄 App.py structure check:")
            
            # Look for the main Flask app creation
            for i in range(max(0, len(lines)-10), len(lines)):
                line = lines[i]
                if 'app = Flask(' in line:
                    print(f"   Line {i+1}: Flask app created")
                    
                    # Show next few lines
                    for j in range(i+1, min(i+6, len(lines))):
                        if j < len(lines):
                            print(f"   Line {j+1}: {lines[j]}")
            
            # 6. Check for any blueprint-related issues
            blueprint_issues = []
            for i, line in enumerate(lines):
                if 'blueprint' in line.lower() or 'register_blueprint' in line.lower():
                    blueprint_issues.append((i+1, line.strip()))
                    print(f"   🔧 Blueprint issue at line {i+1}: {line.strip()}")
            
            if blueprint_issues:
                print(f"\n⚠️  Blueprint issues found: {len(blueprint_issues)}")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    check_app_timeline()
