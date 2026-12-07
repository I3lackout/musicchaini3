#!/usr/bin/env python3
"""
Fix all BlockModel conflicts in the MusicChain application
This script will find and fix all direct imports of BlockModel
"""

import os
import re
import subprocess

def fix_file(filepath):
    """Fix BlockModel imports in a single file"""
    try:
        with open(filepath, 'r') as f:
            content = f.read()
        
        # Skip if already fixed
        if 'BlockModel as _BlockModel' in content:
            print(f"✅ Already fixed: {filepath}")
            return True
        
        # Pattern to find direct BlockModel imports
        patterns = [
            r'from blockchain_models import ([^,\n]*BlockModel[^,\n]*)',
            r'from blockchain_models import \(\s*([^)]*BlockModel[^)]*)\s*\)',
        ]
        
        modified = False
        for pattern in patterns:
            matches = re.findall(pattern, content)
            if matches:
                for match in matches:
                    # Replace BlockModel with BlockModel as _BlockModel
                    if 'BlockModel' in match:
                        new_import = match.replace('BlockModel', 'BlockModel as _BlockModel')
                        content = content.replace(match, new_import)
                        
                        # Add BlockModel assignment after imports
                        if 'BlockModel = _BlockModel' not in content:
                            # Find the end of imports and add assignment
                            import_end = content.find('\n\n', content.find('from blockchain_models import'))
                            if import_end != -1:
                                content = content[:import_end] + '\n\n# Use aliased BlockModel to avoid conflicts\nBlockModel = _BlockModel' + content[import_end:]
                            else:
                                content += '\n\n# Use aliased BlockModel to avoid conflicts\nBlockModel = _BlockModel'
                        
                        modified = True
                        print(f"🔧 Fixed: {filepath}")
        
        # Write back if modified
        if modified:
            with open(filepath, 'w') as f:
                f.write(content)
            return True
        else:
            print(f"⚪ No changes needed: {filepath}")
            return True
            
    except Exception as e:
        print(f"❌ Error fixing {filepath}: {e}")
        return False

def main():
    """Main function to fix all files"""
    # Find all Python files with BlockModel imports
    result = subprocess.run([
        'ssh', 'root@152.53.122.73',
        'find ~/MusicChain-iThree/musicchaini3/ -name "*.py" -exec grep -l "from blockchain_models import.*BlockModel" {} \\;'
    ], capture_output=True, text=True)
    
    if result.returncode != 0:
        print(f"❌ Error finding files: {result.stderr}")
        return
    
    files = result.stdout.strip().split('\n')
    files = [f for f in files if f.strip()]
    
    print(f"Found {len(files)} files with BlockModel imports:")
    for f in files:
        print(f"  - {f}")
    
    # Download and fix each file
    for filepath in files:
        local_path = f"/tmp/{os.path.basename(filepath)}"
        
        # Download file
        download_result = subprocess.run([
            'scp', f'root@152.53.122.73:{filepath}', local_path
        ], capture_output=True)
        
        if download_result.returncode != 0:
            print(f"❌ Failed to download {filepath}")
            continue
        
        # Fix file
        if fix_file(local_path):
            # Upload fixed file
            upload_result = subprocess.run([
                'scp', local_path, f'root@152.53.122.73:{filepath}'
            ], capture_output=True)
            
            if upload_result.returncode != 0:
                print(f"❌ Failed to upload {filepath}")
            else:
                print(f"✅ Fixed and uploaded: {filepath}")
        
        # Clean up
        os.remove(local_path)

if __name__ == "__main__":
    main()
