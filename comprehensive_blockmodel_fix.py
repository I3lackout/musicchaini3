#!/usr/bin/env python3
"""
Comprehensive fix for all BlockModel conflicts
"""
import subprocess
import sys

def run_ssh_command(command):
    """Run SSH command and return result"""
    try:
        result = subprocess.run(['ssh', 'root@152.53.122.73', command], 
                              capture_output=True, text=True, timeout=30)
        return result.returncode == 0, result.stdout, result.stderr
    except Exception as e:
        print(f"SSH command failed: {e}")
        return False, "", str(e)

def fix_blockmodel_imports():
    """Fix all BlockModel imports systematically"""
    print("🔧 Starting comprehensive BlockModel conflict fix...")
    
    # Step 1: Find all files with direct BlockModel imports
    print("\n📋 Step 1: Finding all files with direct BlockModel imports...")
    success, output, error = run_ssh_command(
        "find ~/MusicChain-iThree/musicchaini3/ -name '*.py' -exec grep -l 'from blockchain_models import.*BlockModel' {} \\; 2>/dev/null"
    )
    
    if not success:
        print(f"❌ Failed to find files: {error}")
        return False
    
    files_with_blockmodel = [f.strip() for f in output.strip().split('\n') if f.strip()]
    print(f"Found {len(files_with_blockmodel)} files with BlockModel imports")
    
    # Step 2: Filter out files that are already aliased
    print("\n🔍 Step 2: Filtering files that need fixing...")
    problematic_files = []
    
    for filepath in files_with_blockmodel:
        success, output, error = run_ssh_command(
            f"grep 'from blockchain_models import.*BlockModel' {filepath} | grep -v 'as.*BlockModel'"
        )
        if success and output.strip():
            problematic_files.append(filepath)
            print(f"❌ Needs fixing: {filepath}")
        else:
            print(f"✅ Already aliased: {filepath}")
    
    print(f"\n📊 Summary:")
    print(f"Total files with BlockModel: {len(files_with_blockmodel)}")
    print(f"Files needing fixes: {len(problematic_files)}")
    
    if not problematic_files:
        print("✅ All files are already properly aliased!")
        return True
    
    # Step 3: Fix each problematic file
    print(f"\n🔧 Step 3: Fixing {len(problematic_files)} problematic files...")
    
    for filepath in problematic_files:
        print(f"\n🔧 Fixing: {filepath}")
        
        # Download file
        success, output, error = run_ssh_command(f"cat {filepath}")
        if not success:
            print(f"❌ Failed to read {filepath}: {error}")
            continue
        
        file_content = output
        
        # Fix the import
        lines = file_content.split('\n')
        fixed_lines = []
        import_fixed = False
        
        for line in lines:
            if 'from blockchain_models import' in line and 'BlockModel' in line and 'as _BlockModel' not in line:
                # Fix the import line
                if 'BlockModel' in line and 'as' not in line:
                    # Simple case: from blockchain_models import BlockModel
                    line = line.replace('BlockModel', 'BlockModel as _BlockModel')
                    fixed_lines.append(line)
                    fixed_lines.append('# Use aliased BlockModel to avoid conflicts')
                    fixed_lines.append('BlockModel = _BlockModel')
                    import_fixed = True
                elif 'BlockModel' in line and 'as' in line:
                    # Complex case: multiple imports with BlockModel
                    parts = line.split('import')
                    if len(parts) == 2:
                        imports = parts[1].strip()
                        if 'BlockModel' in imports:
                            # Replace BlockModel with BlockModel as _BlockModel
                            imports = imports.replace('BlockModel', 'BlockModel as _BlockModel')
                            line = f"{parts[0]}import {imports}"
                            fixed_lines.append(line)
                            fixed_lines.append('# Use aliased BlockModel to avoid conflicts')
                            fixed_lines.append('BlockModel = _BlockModel')
                            import_fixed = True
                        else:
                            fixed_lines.append(line)
                    else:
                        fixed_lines.append(line)
                else:
                    fixed_lines.append(line)
            else:
                fixed_lines.append(line)
        
        if import_fixed:
            fixed_content = '\n'.join(fixed_lines)
            
            # Write back to server
            success, output, error = run_ssh_command(
                f"cat > {filepath} << 'EOF'\n{fixed_content}\nEOF"
            )
            if success:
                print(f"✅ Fixed: {filepath}")
            else:
                print(f"❌ Failed to write {filepath}: {error}")
        else:
            print(f"⚠️ No BlockModel import found to fix in {filepath}")
    
    print(f"\n🎉 BlockModel conflict fix completed!")
    print(f"🚀 Restarting service...")
    
    # Step 4: Clear cache and restart
    run_ssh_command("find ~/MusicChain-iThree/musicchaini3/ -name '*.pyc' -delete && find ~/MusicChain-iThree/musicchaini3/ -name '__pycache__' -type d -exec rm -rf {} + 2>/dev/null")
    run_ssh_command("systemctl restart musicchaini3.service")
    
    print(f"🌐 Testing application...")
    success, output, error = run_ssh_command("sleep 10 && curl -s -o /dev/null -w '%{http_code}' http://localhost:5000/dashboard/live")
    
    if success and output.strip() == '200':
        print(f"✅ SUCCESS! Application is now working (HTTP 200)")
        return True
    else:
        print(f"❌ Still failing (HTTP {output.strip() if success else 'ERROR'})")
        return False

if __name__ == "__main__":
    success = fix_blockmodel_imports()
    sys.exit(0 if success else 1)
