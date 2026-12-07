#!/usr/bin/env python3
"""
Find all BlockModel imports in the actual import chain
"""
import os
import sys
import subprocess

def find_all_blockmodel_files():
    """Find all files that have BlockModel imports"""
    result = subprocess.run([
        'ssh', 'root@152.53.122.73',
        'find ~/MusicChain-iThree/musicchaini3/ -name "*.py" -exec grep -l "BlockModel" {} \\;'
    ], capture_output=True, text=True)
    
    if result.returncode != 0:
        print(f"Error finding files: {result.stderr}")
        return []
    
    files = result.stdout.strip().split('\n')
    return [f for f in files if f.strip()]

def check_file_imports(filepath):
    """Check if a file has direct BlockModel imports"""
    result = subprocess.run([
        'ssh', 'root@152.53.122.73',
        f'grep -n "from blockchain_models import.*BlockModel" {filepath} | grep -v "as.*BlockModel"'
    ], capture_output=True, text=True)
    
    return result.returncode == 0 and result.stdout.strip()

def main():
    print("🔍 Finding all BlockModel conflicts...")
    
    # Get all files with BlockModel
    all_files = find_all_blockmodel_files()
    print(f"Found {len(all_files)} files with BlockModel references:")
    
    # Check each file for direct imports
    problematic_files = []
    for filepath in all_files:
        if not filepath.strip():
            continue
            
        has_direct_import = check_file_imports(filepath)
        if has_direct_import:
            problematic_files.append(filepath)
            print(f"❌ Direct import: {filepath}")
        else:
            print(f"✅ Aliased or no direct import: {filepath}")
    
    print(f"\n📊 Summary:")
    print(f"Total files with BlockModel: {len(all_files)}")
    print(f"Files with direct imports: {len(problematic_files)}")
    
    if problematic_files:
        print(f"\n🔧 Files that need fixing:")
        for f in problematic_files:
            print(f"  - {f}")
    else:
        print(f"\n✅ All files are properly aliased!")

if __name__ == "__main__":
    main()
