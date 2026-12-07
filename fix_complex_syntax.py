#!/usr/bin/env python3
"""
Fix complex syntax error in app.py - missing except/finally block
"""
import sys
import os

def fix_complex_syntax_error():
    """Fix complex syntax error with missing except block"""
    
    print("🔧 Fixing complex syntax error in app.py...")
    
    app_file = 'app.py'
    
    with open(app_file, 'r') as f:
        content = f.read()
    
    # Find the problematic area around line 23982
    lines = content.split('\n')
    
    # Look for the issue - likely a try block without except
    for i, line in enumerate(lines):
        if i > 23970 and i < 23990:  # Around the error area
            print(f"  🔍 Line {i+1}: {line.strip()}")
    
    # Find the try block that's causing issues
    # Look for incomplete try-except structure
    try_block_count = 0
    except_block_count = 0
    
    for i, line in enumerate(lines):
        if 'try:' in line.strip():
            try_block_count += 1
            print(f"  📋 Found try block at line {i+1}")
        if 'except' in line.strip():
            except_block_count += 1
            print(f"  📋 Found except block at line {i+1}")
    
    print(f"  📊 Try blocks: {try_block_count}")
    print(f"  📊 Except blocks: {except_block_count}")
    
    if try_block_count > except_block_count:
        print("  🔧 Found missing except block - fixing...")
        
        # Find the problematic try block and add except
        for i, line in enumerate(lines):
            if i > 23970 and i < 23990 and 'try:' in line:
                # Look for the end of this try block
                j = i + 1
                while j < len(lines) and not (lines[j].strip().startswith('except') or lines[j].strip().startswith('finally')):
                    j += 1
                
                if j >= len(lines) or not (lines[j].strip().startswith('except') or lines[j].strip().startswith('finally')):
                    # Insert except block before the return statement
                    for k in range(i, min(i+20, len(lines))):
                        if 'return jsonify' in lines[k] and 'Invalid amount format' in lines[k]:
                            # Insert except block before this return
                            except_block = "    except Exception as e:\n        app.logger.error(f'Amount validation error: {e}')\n        return jsonify({'success': False, 'error': 'Amount validation failed'}), 500\n"
                            lines.insert(k, except_block)
                            print(f"  ✅ Added except block at line {k+1}")
                            break
                    break
    
    # Rejoin content
    fixed_content = '\n'.join(lines)
    
    # Write back to file
    with open(app_file, 'w') as f:
        f.write(fixed_content)
    
    print("✅ Fixed complex syntax error")
    return True

def validate_syntax():
    """Validate Python syntax"""
    
    print("\n🔍 Validating Python syntax...")
    
    try:
        import subprocess
        result = subprocess.run([
            'python3', '-c', 
            'import ast; ast.parse(open("app.py").read()); print("Syntax OK")'
        ], capture_output=True, text=True, cwd='.')
        
        if result.returncode == 0 and "Syntax OK" in result.stdout:
            print("  ✅ Python syntax is valid")
            return True
        else:
            print(f"  ❌ Syntax error: {result.stderr or result.stdout}")
            return False
    except Exception as e:
        print(f"  ❌ Syntax validation failed: {e}")
        return False

def main():
    """Main fix function"""
    
    print("🚀 Fixing complex syntax error in app.py...")
    
    if fix_complex_syntax_error():
        if validate_syntax():
            print("\n🎯 Complex syntax error fixed successfully!")
            print("  ✅ Python syntax is valid")
            print("  ✅ Ready to restart server")
            print("\n🔄 Try running server:")
            print("  python app.py")
        else:
            print("\n❌ Syntax still has issues - manual review needed")
    else:
        print("\n❌ Could not fix syntax error")

if __name__ == "__main__":
    main()
