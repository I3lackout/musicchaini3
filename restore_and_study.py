#!/usr/bin/env python3
"""
Restore from last backup and study app structure
"""

import pymysql
import sys
import os

def restore_from_backup():
    """Restore from last backup and study app structure"""
    
    print("🔧 Restore from Last Backup and Study App")
    print("=" * 60)
    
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
            # 1. Find the latest backup
            backup_dir = '/root/MusicChain-iThree/musicchaini3/backups'
            
            if os.path.exists(backup_dir):
                backups = [d for d in os.listdir(backup_dir) if d.startswith('2025-') and os.path.isdir(os.path.join(backup_dir, d))]
                
                if backups:
                    # Sort backups by date/time
                    backups.sort(reverse=True)
                    latest_backup = backups[0]
                    backup_path = os.path.join(backup_path, latest_backup)
                    
                    print(f"📋 Found latest backup: {latest_backup}")
                    
                    # 2. Restore app.py from backup
                    app_backup_path = os.path.join(backup_path, 'app.py')
                    current_app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
                    
                    if os.path.exists(app_backup_path):
                        # Backup current app.py first
                        os.system(f"cp {current_app_path} {current_app_path}.backup")
                        print(f"   📝 Backed up current app.py to {current_app_path}.backup")
                        
                        # Restore from backup
                        os.system(f"cp {app_backup_path} {current_app_path}")
                        print(f"   ✅ Restored app.py from {latest_backup}")
                        
                        # 3. Study app structure
                        print(f"\n📋 Studying app structure...")
                        
                        # Read the restored app
                        with open(current_app_path, 'r') as f:
                            app_content = f.read()
                        
                        # Analyze app structure
                        print(f"   📊 App structure analysis:")
                        
                        # Count routes
                        import re
                        route_pattern = r"@app\.route\(['\"]([^'\"]+)['\"]"
                        routes = re.findall(route_pattern, app_content)
                        print(f"      Total routes: {len(routes)}")
                        
                        # Count blueprint imports
                        import_pattern = r"import.*blueprint"
                        blueprint_imports = re.findall(import_pattern, app_content)
                        print(f"      Blueprint imports: {len(blueprint_imports)}")
                        
                        # Count template issues
                        template_issues = []
                        templates_dir = '/root/MusicChain-iThree/musicchaini3/templates'
                        if os.path.exists(templates_dir):
                            for template_file in os.listdir(templates_dir):
                                if template_file.endswith('.html'):
                                    template_path = os.path.join(templates_dir, template_file)
                                    with open(template_path, 'r') as f:
                                        template_content = f.read()
                                        
                                        # Check for common issues
                                        if 'RecursionError' in template_content:
                                            template_issues.append(f"{template_file}: RecursionError")
                                        elif 'url_for(' in template_content and 'track' in template_content:
                                            template_issues.append(f"{template_file}: url_for track variable")
                                        elif '{% if track %}' in template_content:
                                            template_issues.append(f"{template_file}: track recursion")
                                        elif 'UndefinedError' in template_content:
                                            template_issues.append(f"{template_file}: UndefinedError")
                        
                        print(f"      Template issues found: {len(template_issues)}")
                        for issue in template_issues[:10]:
                            print(f"         - {issue}")
                        
                        # Check for database issues
                        db_issues = []
                        if 'sqlalchemy.exc' in app_content:
                            db_issues.append("SQLAlchemy exceptions")
                        elif 'RecursionError' in app_content:
                            db_issues.append("Recursion errors")
                        
                        print(f"      Database issues found: {len(db_issues)}")
                        for issue in db_issues[:5]:
                            print(f"         - {issue}")
                        
                        # Check for Flask-Login issues
                        if 'flask_login' in app_content:
                            print(f"      Flask-Login integration found")
                        
                        # Check for blockchain issues
                        if 'blockchain' in app_content:
                            print(f"      Blockchain integration found")
                        
                        # Check for template rendering issues
                        if 'render_template' in app_content:
                            render_count = app_content.count('render_template')
                            print(f"      Template rendering calls: {render_count}")
                        
                        # Check for route definitions
                        route_funcs = re.findall(r"def\s+(\w+)\s*\([^:]+)\s*\(", app_content)
                        print(f"      Route functions: {len(route_funcs)}")
                        
                        # Check for error handling
                        error_handling = re.findall(r"except\s+.*:", app_content)
                        print(f"      Error handling blocks: {len(error_handling)}")
                        
                        print(f"\n🎉 App structure study completed!")
                        print(f"📊 Summary:")
                        print(f"      Routes: {len(routes)}")
                        print(f"      Blueprint imports: {len(blueprint_imports)}")
                        print(f"      Template issues: {len(template_issues)}")
                        print(f"      Database issues: {len(db_issues)}")
                        print(f"🚀 App restored from backup and ready for analysis")
                        print(f"🌐 Test app: http://152.53.122.73:5000/")
                        
                        # 4. Create analysis report
                        report_content = f"""
# App Structure Analysis Report
# Generated: {sys.argv[0] if len(sys.argv) > 1 else 'restore_and_study'}
# Date: {sys.argv[1] if len(sys.argv) > 1 else 'restore_and_study'}

## Backup Used: {latest_backup}

## App Structure Analysis

### Routes Found: {len(routes)}
{routes[:10]}

### Blueprint Imports: {len(blueprint_imports)}
{blueprint_imports[:5]}

### Template Issues: {len(template_issues)}
{template_issues[:10]}

### Database Issues: {len(db_issues)}
{db_issues[:5]}

### Integration Components:
- Flask-Login: {'flask_login' in app_content}
- Blockchain: {'blockchain' in app_content}
- Template Rendering: {render_count} render_template calls

### Route Functions: {len(route_funcs)}
{route_funcs[:10]}

### Error Handling: {len(error_handling)}
error_handling[:5] error handling blocks found

## Recommendations:
1. Fix template recursion issues in base.html
2. Ensure all blueprint imports are correct
3. Add proper error handling for database operations
4. Validate template variables before rendering
5. Check for infinite loops in template logic

## Next Steps:
1. Test app: flask run --debug
2. Check routes: curl http://152.53.122.73:5000/
3. Fix issues as needed
4. Review analysis report: cat {report_path}
"""
                        
                        # Write analysis report
                        report_path = '/root/MusicChain-iThree/musicchaini3/app_structure_analysis.txt'
                        with open(report_path, 'w') as f:
                            f.write(report_content)
                        
                        print(f"   📝 Analysis report saved to: {report_path}")
            
            else:
                print(f"   ❌ No backups found in {backup_dir}")
            
            print(f"\n🎉 Restore and study completed!")
            print(f"🚀 Next steps:")
            print(f"   1. Test app: flask run --debug")
            print(f"   2. Check routes: curl http://152.53.122.73:5000/")
            print(f"   3. Fix issues as needed")
            print(f"   4. Review analysis report: cat {report_path}")
        
        connection.close()
        
    except Exception as e:
        print("❌ Error: " + str(e))
        import traceback
        traceback.print_exc()

def main():
    restore_from_backup()

if __name__ == "__main__":
    main()
