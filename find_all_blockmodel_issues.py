#!/usr/bin/env python3
"""
Find all BlockModel-related issues on remote server
Copy this to remote server and run: python3 find_all_blockmodel_issues.py
"""

import os
import re

def find_blockmodel_issues():
    """Find all BlockModel issues"""
    base_dir = "/root/MusicChain-iThree/musicchaini3"
    
    print("=== Checking for conflicting aliases ===")
    os.system(f"grep -r 'BlockModel = _BlockModel' {base_dir} --include='*.py'")
    
    print("\n=== Checking for direct BlockModel imports (without alias) ===")
    os.system(f"grep -r 'from blockchain_models import.*BlockModel[^_]' {base_dir} --include='*.py'")
    
    print("\n=== Checking for any BlockModel class definitions ===")
    os.system(f"grep -r 'class BlockModel' {base_dir} --include='*.py'")
    
    print("\n=== Checking files that import blockchain_models ===")
    os.system(f"grep -r 'import blockchain_models' {base_dir} --include='*.py'")
    
    print("\n=== Checking temp_disabled directory specifically ===")
    if os.path.exists(f"{base_dir}/temp_disabled"):
        os.system(f"find {base_dir}/temp_disabled -name '*.py' -exec grep -l 'BlockModel' {{}} \\;")
    
    print("\n=== Checking for any Python files that might be auto-imported ===")
    os.system(f"find {base_dir} -name '*.py' -exec grep -l 'BlockModel' {{}} \\; | head -20")

if __name__ == "__main__":
    find_blockmodel_issues()
