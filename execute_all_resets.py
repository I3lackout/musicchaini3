#!/usr/bin/env python3
"""
Master Reset Execution Script
Executes all reset scripts in the correct order
"""

import os
import sys
import subprocess
import time

def run_script(script_name, description):
    """Run a Python script and handle errors"""
    print(f"\n🔧 {description}")
    print(f"📂 Executing: {script_name}")
    
    try:
        result = subprocess.run([
            sys.executable, script_name
        ], capture_output=True, text=True, cwd=os.path.dirname(__file__))
        
        if result.returncode == 0:
            print(f"✅ {script_name} completed successfully")
            if result.stdout:
                print(f"📤 Output: {result.stdout.strip()}")
        else:
            print(f"❌ {script_name} failed with code {result.returncode}")
            if result.stderr:
                print(f"📥 Error: {result.stderr.strip()}")
            return False
    except Exception as e:
        print(f"❌ Failed to run {script_name}: {e}")
        return False
    
    return True

def main():
    """Execute all reset scripts in order"""
    print("🚀 Starting Master Reset Execution")
    print("=" * 50)
    
    scripts = [
        ("create_users_and_reset.py", "Create Users 1 & 2 and Clear Most Data"),
        ("complete_db_reset.py", "Complete Database Reset (Preserve Users)"),
        ("truncate_all_tables.py", "Truncate All Tables"),
        ("reset_mariadb_database.py", "Reset MariaDB Database"),
        ("full_reset_and_restore.py", "Full Reset and Restore [FINAL SCRIPT]")
    ]
    
    success_count = 0
    total_count = len(scripts)
    
    for script_name, description in scripts:
        if os.path.exists(script_name):
            if run_script(script_name, description):
                success_count += 1
            print("-" * 40)
            time.sleep(1)  # Brief pause between scripts
        else:
            print(f"⚠️ Script not found: {script_name}")
            print("-" * 40)
    
    print("\n" + "=" * 50)
    print(f"📊 Execution Summary: {success_count}/{total_count} scripts completed")
    
    if success_count == total_count:
        print("🎉 All reset scripts executed successfully!")
        print("🔄 Previous hashes should now be completely fixed!")
    else:
        print("⚠️ Some scripts failed - check logs above")
    
    print("=" * 50)

if __name__ == "__main__":
    main()
