#!/usr/bin/env python3
"""
Quick fix for BlockModel conflicts on remote server
Copy this file to remote server and run: python3 quick_fix.py
"""

import os
import re

def fix_blockmodel_conflicts():
    """Fix BlockModel conflicts in key files"""
    base_dir = "/root/MusicChain-iThree/musicchaini3"
    
    # Files that commonly have conflicts
    files = [
        "app.py",
        "blockchain_base.py", 
        "blockchain_logger.py",
        "phantom_detector.py",
        "itc_block_helper.py"
    ]
    
    for filename in files:
        filepath = os.path.join(base_dir, filename)
        if not os.path.exists(filepath):
            print(f"File not found: {filepath}")
            continue
            
        print(f"Checking {filename}...")
        
        with open(filepath, 'r') as f:
            content = f.read()
        
        original = content
        
        # Remove conflicting alias lines
        content = re.sub(r'BlockModel = _BlockModel\s*\n', '', content)
        content = re.sub(r'# Use aliased BlockModel to avoid conflicts\s*\nBlockModel = _BlockModel\s*\n', '', content)
        
        # Fix any remaining BlockModel references (except imports)
        content = re.sub(r'\bsession\.query\(BlockModel\b', 'session.query(_BlockModel', content)
        content = re.sub(r'\bdb\.session\.query\(BlockModel\b', 'db.session.query(_BlockModel', content)
        content = re.sub(r'\bBlockModel\.query\b', '_BlockModel.query', content)
        content = re.sub(r'\bBlockModel\(', '_BlockModel(', content)
        
        if content != original:
            with open(filepath, 'w') as f:
                f.write(content)
            print(f"  Fixed {filename}")
        else:
            print(f"  No changes needed for {filename}")
    
    print("\nChecking for remaining conflicts...")
    os.system(f"grep -r 'BlockModel = _BlockModel' {base_dir} --include='*.py' 2>/dev/null || echo 'No conflicts found'")
    
    print("\nFix complete! Restart service with:")
    print("systemctl restart musicchaini3.service")

if __name__ == "__main__":
    fix_blockmodel_conflicts()
