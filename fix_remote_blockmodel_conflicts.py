#!/usr/bin/env python3
"""
Fix BlockModel conflicts on remote server
Run this script on the remote server: python3 fix_remote_blockmodel_conflicts.py
"""

import os
import re

def fix_file(filepath):
    """Fix BlockModel conflicts in a file"""
    if not os.path.exists(filepath):
        print(f"File not found: {filepath}")
        return False
    
    print(f"Fixing {filepath}...")
    
    with open(filepath, 'r') as f:
        content = f.read()
    
    original_content = content
    
    # Remove conflicting BlockModel alias lines
    content = re.sub(r'# Use aliased BlockModel to avoid conflicts\s*\nBlockModel = _BlockModel\s*\n', '', content)
    content = re.sub(r'BlockModel = _BlockModel\s*\n', '', content)
    
    # Update any remaining BlockModel references to _BlockModel
    # Be careful not to change the import statement
    content = re.sub(r'\bBlockModel\.query\b', '_BlockModel.query', content)
    content = re.sub(r'\bBlockModel\(', '_BlockModel(', content)
    content = re.sub(r'\bsession\.query\(BlockModel\b', 'session.query(_BlockModel', content)
    content = re.sub(r'\bdb\.session\.query\(BlockModel\b', 'db.session.query(_BlockModel', content)
    
    if content != original_content:
        with open(filepath, 'w') as f:
            f.write(content)
        print(f"  Updated {filepath}")
        return True
    else:
        print(f"  No changes needed for {filepath}")
        return False

def main():
    """Main fix function"""
    base_dir = "/root/MusicChain-iThree/musicchaini3"
    
    # Files that need fixing
    files_to_fix = [
        os.path.join(base_dir, "app.py"),
        os.path.join(base_dir, "blockchain_base.py"),
        os.path.join(base_dir, "blockchain_logger.py"),
        os.path.join(base_dir, "phantom_detector.py"),
        os.path.join(base_dir, "itc_block_helper.py"),
        os.path.join(base_dir, "i3_blockchain_pipeline.py"),
        os.path.join(base_dir, "tx_blockchain.py"),
        os.path.join(base_dir, "blockchain_utyls.py"),
    ]
    
    print("Starting BlockModel conflict fixes...")
    
    fixed_count = 0
    for filepath in files_to_fix:
        if fix_file(filepath):
            fixed_count += 1
    
    print(f"\nFixed {fixed_count} files")
    
    # Check for any remaining conflicts
    print("\nChecking for remaining BlockModel conflicts...")
    os.system(f"grep -r 'BlockModel = _BlockModel' {base_dir} --include='*.py' 2>/dev/null || echo 'No conflicting aliases found'")
    
    print("\nDone! Please restart the service:")
    print("systemctl restart musicchaini3.service")

if __name__ == "__main__":
    main()
