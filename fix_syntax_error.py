#!/usr/bin/env python3
"""
Fix syntax error in app.py caused by blockchain commit insertion
"""
import sys
import os

def fix_syntax_error():
    """Fix the syntax error in app.py"""
    
    print("🔧 Fixing syntax error in app.py...")
    
    app_file = 'app.py'
    
    with open(app_file, 'r') as f:
        content = f.read()
    
    # Find the problematic line
    error_line = "passreturn jsonify({'success': False, 'error': \"Invalid amount format.\"}), 400"
    
    if error_line in content:
        # Fix the syntax error by adding proper spacing
        fixed_content = content.replace(error_line, "pass\n    return jsonify({'success': False, 'error': \"Invalid amount format.\"}), 400")
        
        # Write back to file
        with open(app_file, 'w') as f:
            f.write(fixed_content)
        
        print("✅ Fixed syntax error")
        return True
    else:
        print("❌ Error line not found, checking for other issues...")
        
        # Look for other potential syntax issues
        lines = content.split('\n')
        for i, line in enumerate(lines, 1):
            if 'passreturn' in line:
                print(f"  🔍 Found syntax issue at line {i}: {line.strip()}")
                # Fix it
                fixed_line = line.replace('passreturn', 'pass\n    return')
                lines[i-1] = fixed_line
                print(f"  ✅ Fixed line {i}")
        
        # Rejoin and write
        fixed_content = '\n'.join(lines)
        with open(app_file, 'w') as f:
            f.write(fixed_content)
        
        print("✅ Fixed syntax issues")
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
    
    print("🚀 Fixing app.py syntax error...")
    
    if fix_syntax_error():
        if validate_syntax():
            print("\n🎯 Syntax error fixed successfully!")
            print("  ✅ Python syntax is valid")
            print("  ✅ Ready to restart server")
            print("\n🔄 Try running server:")
            print("  python app.py")
        else:
            print("\n❌ Syntax still has issues")
    else:
        print("\n❌ Could not fix syntax error")

if __name__ == "__main__":
    main()
