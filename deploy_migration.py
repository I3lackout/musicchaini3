#!/usr/bin/env python3
"""
Quick deployment script for stream interaction migration
"""

import os
import sys
import subprocess

def run_migration():
    """Run the migration with server-specific settings"""
    print("🚀 Deploying Stream Interaction Migration to Server")
    print("=" * 60)
    
    # Set database path for server environment
    server_db_path = "/root/MusicChain-iThree/musicchaini3/MusicChainDatabase.db"
    
    # Check if we're on the server
    if os.path.exists(server_db_path):
        print(f"✅ Server database found: {server_db_path}")
        db_path = server_db_path
    else:
        # Local development
        db_path = "/home/michael/CascadeProjects/MusicChain-iThree/musicchaini3/MusicChainDatabase.db"
        print(f"🔧 Using local database: {db_path}")
    
    # Run migration
    cmd = [
        "python3", 
        "migrate_stream_interaction.py",
        "--db-path", db_path
    ]
    
    print(f"📋 Running command: {' '.join(cmd)}")
    print("-" * 60)
    
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, cwd=os.path.dirname(__file__))
        
        print(result.stdout)
        if result.stderr:
            print("STDERR:", result.stderr)
        
        if result.returncode == 0:
            print("✅ Migration completed successfully!")
            
            # Restart services if on server
            if os.path.exists(server_db_path):
                print("🔄 Restarting services...")
                try:
                    subprocess.run(["systemctl", "restart", "musicchaini3.service"], check=True)
                    subprocess.run(["systemctl", "restart", "waitress"], check=True) 
                    subprocess.run(["systemctl", "restart", "caddy"], check=True)
                    print("✅ Services restarted successfully!")
                except subprocess.CalledProcessError as e:
                    print(f"⚠️ Warning: Could not restart services: {e}")
        else:
            print(f"❌ Migration failed with exit code: {result.returncode}")
            return False
            
    except Exception as e:
        print(f"❌ Error running migration: {e}")
        return False
    
    return True

if __name__ == "__main__":
    success = run_migration()
    if not success:
        sys.exit(1)
