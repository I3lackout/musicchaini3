#!/usr/bin/env python3
"""
Fix script for remote server issues
"""

import os
import sys

def create_logs_directory():
    """Create the missing logs directory"""
    logs_dir = "/root/MusicChain-iThree/musicchaini3/logs"
    try:
        os.makedirs(logs_dir, exist_ok=True)
        print(f"✅ Created logs directory: {logs_dir}")
        return True
    except PermissionError:
        print(f"❌ Permission denied creating: {logs_dir}")
        return False
    except Exception as e:
        print(f"❌ Error creating logs directory: {e}")
        return False

def check_kai_api_imports():
    """Check if kai_api.py has correct imports"""
    kai_api_path = "/root/MusicChain-iThree/musicchaini3/kai_api.py"
    try:
        with open(kai_api_path, 'r') as f:
            content = f.read()
        
        if "from models import" in content:
            print("❌ Found incorrect import in kai_api.py")
            return False
        elif "from blockchain_models import" in content:
            print("✅ kai_api.py has correct imports")
            return True
        else:
            print("⚠️  Could not determine import status in kai_api.py")
            return None
    except FileNotFoundError:
        print(f"❌ kai_api.py not found at: {kai_api_path}")
        return False
    except Exception as e:
        print(f"❌ Error checking kai_api.py: {e}")
        return False

if __name__ == "__main__":
    print("🔧 Fixing remote server issues...")
    
    # Fix 1: Create logs directory
    logs_ok = create_logs_directory()
    
    # Fix 2: Check kai_api imports
    imports_ok = check_kai_api_imports()
    
    if logs_ok and imports_ok:
        print("✅ All issues should be fixed!")
        sys.exit(0)
    else:
        print("❌ Some issues remain. Manual intervention may be required.")
        sys.exit(1)
