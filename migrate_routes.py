"""
Route Migration Script
Migrates interaction routes from app.py to the new modular structure.

This script helps transition from monolithic app.py routes to organized
modular route structure while maintaining functionality.
"""

import os
import sys
import re
from datetime import datetime

def backup_app_py():
    """Create a backup of the original app.py file."""
    backup_path = f"app.py.backup_routes_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    
    try:
        with open('app.py', 'r') as original:
            with open(backup_path, 'w') as backup:
                backup.write(original.read())
        
        print(f"✅ Created backup: {backup_path}")
        return backup_path
    
    except Exception as e:
        print(f"❌ Failed to create backup: {e}")
        return None


def extract_interaction_routes():
    """Extract interaction route functions from app.py."""
    
    interaction_routes = []
    current_route = None
    in_route = False
    route_content = []
    route_indent = 0
    
    try:
        with open('app.py', 'r') as f:
            lines = f.readlines()
        
        for i, line in enumerate(lines):
            # Check for interaction route decorators
            if '@app.route' in line and ('interact' in line or 'pinteraction' in line):
                if in_route:
                    # Save previous route
                    interaction_routes.append({
                        'start_line': current_route['start_line'],
                        'end_line': i - 1,
                        'content': ''.join(route_content),
                        'route': current_route['route']
                    })
                
                # Start new route
                current_route = {
                    'start_line': i,
                    'route': line.strip()
                }
                route_content = [line]
                route_indent = len(line) - len(line.lstrip())
                in_route = True
            
            elif in_route:
                route_content.append(line)
                
                # Check if we've reached the end of the function
                if line.strip() and not line.startswith(' ' * (route_indent + 1)) and not line.strip().startswith('@'):
                    # End of function
                    interaction_routes.append({
                        'start_line': current_route['start_line'],
                        'end_line': i - 1,
                        'content': ''.join(route_content[:-1]),  # Exclude the line that ended the function
                        'route': current_route['route']
                    })
                    in_route = False
                    current_route = None
                    route_content = []
        
        # Handle last route if file ends while in a route
        if in_route and current_route:
            interaction_routes.append({
                'start_line': current_route['start_line'],
                'end_line': len(lines) - 1,
                'content': ''.join(route_content),
                'route': current_route['route']
            })
        
        print(f"✅ Extracted {len(interaction_routes)} interaction routes")
        return interaction_routes
    
    except Exception as e:
        print(f"❌ Failed to extract routes: {e}")
        return []


def create_route_imports():
    """Create import statements for new route modules."""
    
    imports = [
        "# Import modular interaction routes",
        "from routes import register_all_routes",
        "",
        "# Remove old interaction route imports",
        "# from routes.interactions import register_profile_interaction_routes",
        "# from routes.interactions import register_track_interaction_routes", 
        "# from routes.interactions import register_session_interaction_routes",
        "",
    ]
    
    return '\n'.join(imports)


def create_route_registration():
    """Create route registration call."""
    
    registration = [
        "",
        "# Register all modular routes",
        "register_all_routes(app)",
        "",
        "# TODO: Remove old interaction routes after migration",
        "# The following routes have been moved to routes/interactions/:",
        "# - /interact/* (profile interactions)",
        "# - /pinteraction/* (track interactions)", 
        "# - /api/live-sessions/*/interactions (session interactions)",
        ""
    ]
    
    return '\n'.join(registration)


def generate_migration_plan():
    """Generate a migration plan for the user."""
    
    plan = {
        'backup_required': True,
        'files_to_create': [
            'routes/__init__.py',
            'routes/interactions/__init__.py',
            'routes/interactions/profile_interactions.py',
            'routes/interactions/track_interactions.py',
            'routes/interactions/session_interactions.py'
        ],
        'files_to_modify': [
            'app.py'
        ],
        'steps': [
            '1. Create backup of app.py',
            '2. Create routes directory structure',
            '3. Create interaction route modules',
            '4. Add route imports to app.py',
            '5. Add route registration to app.py',
            '6. Test the application',
            '7. Remove old routes from app.py',
            '8. Final testing'
        ],
        'benefits': [
            'Better code organization',
            'Easier maintenance',
            'Improved testability',
            'Modular architecture',
            'Economic VM integration ready'
        ]
    }
    
    return plan


def create_app_py_modification():
    """Generate the modifications needed for app.py."""
    
    modifications = {
        'imports_to_add': [
            "from routes import register_all_routes"
        ],
        'code_to_add': [
            "    # Register all modular routes",
            "    register_all_routes(app)"
        ],
        'routes_to_remove': [
            '@app.route("/interact/',
            '@app.route("/pinteraction/',
            '@app.route("/api/live-sessions/',
            'def send_hugg(',
            'def send_boost(',
            'def send_peek(',
            'def send_mindblown(',
            'def send_collabwish(',
            'def interact_with_user(',
            'def pinteraction_user_route(',
            'def api_live_session_interaction(',
            'def api_live_session_interact('
        ]
    }
    
    return modifications


def main():
    """Main migration function."""
    
    print("🚀 MusicChain Route Migration")
    print("=" * 50)
    
    # Generate migration plan
    plan = generate_migration_plan()
    
    print("📋 Migration Plan:")
    print("=" * 50)
    
    print("\n📁 Files to Create:")
    for file_path in plan['files_to_create']:
        print(f"   ✅ {file_path}")
    
    print("\n📝 Files to Modify:")
    for file_path in plan['files_to_modify']:
        print(f"   ✏️  {file_path}")
    
    print("\n🔄 Migration Steps:")
    for step in plan['steps']:
        print(f"   {step}")
    
    print("\n💡 Benefits:")
    for benefit in plan['benefits']:
        print(f"   ✨ {benefit}")
    
    # Check if app.py exists
    if not os.path.exists('app.py'):
        print(f"\n❌ Error: app.py not found in current directory")
        return False
    
    # Extract current interaction routes
    print(f"\n🔍 Analyzing current app.py...")
    routes = extract_interaction_routes()
    
    if routes:
        print(f"📊 Found {len(routes)} interaction routes to migrate:")
        for route in routes[:5]:  # Show first 5
            print(f"   📍 Line {route['start_line']}: {route['route']}")
        if len(routes) > 5:
            print(f"   ... and {len(routes) - 5} more")
    
    # Create backup
    print(f"\n💾 Creating backup...")
    backup_path = backup_app_py()
    
    if backup_path:
        print(f"✅ Migration plan ready!")
        print(f"📝 Next steps:")
        print(f"   1. Review the created route files")
        print(f"   2. Test the application with new routes")
        print(f"   3. Remove old routes from app.py")
        print(f"   4. Final testing")
        
        return True
    else:
        print(f"❌ Migration failed - could not create backup")
        return False


if __name__ == "__main__":
    main()
