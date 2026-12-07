#!/usr/bin/env python3
"""
Fix indentation error in app.py
Quick fix for the unexpected indent issue
"""
import sys
import os

def fix_indentation_error():
    """Fix indentation error in app.py"""
    
    print("🔧 Fixing indentation error in app.py...")
    
    app_file = 'app.py'
    
    # Read the file and fix indentation
    with open(app_file, 'r') as f:
        lines = f.readlines()
    
    # Find the problematic area around line 6132
    problem_line = 6132
    start_line = max(0, problem_line - 10)
    end_line = min(len(lines), problem_line + 10)
    
    print(f"  🔍 Checking lines {start_line} to {end_line}...")
    
    fixed_lines = lines.copy()
    indent_fixed = 0
    
    for i in range(start_line, end_line):
        line = lines[i]
        
        # Fix common indentation issues
        if line.strip() == '' and (i < len(lines) - 1):
            # Check if next line has wrong indentation
            if i + 1 < len(lines):
                next_line = lines[i + 1]
                if next_line.strip() and not next_line.startswith('    '):
                    # Fix indentation
                    if next_line.startswith('\t'):
                        lines[i + 1] = '    ' + next_line[1:]  # Replace tab with spaces
                    elif next_line.startswith(' '):
                        lines[i + 1] = '    ' + next_line.lstrip()  # Ensure proper indentation
                    indent_fixed += 1
                    print(f"    ✅ Fixed line {i + 1}: {repr(lines[i + 1])}")
        
        # Fix try/except indentation
        if 'try:' in line and not line.startswith('    '):
            if i > 0 and lines[i-1].strip() == '':
                lines[i] = '    ' + line  # Add proper indentation
                indent_fixed += 1
                print(f"    ✅ Fixed line {i}: {repr(lines[i])}")
    
    if indent_fixed > 0:
        # Write the fixed file
        with open(app_file, 'w') as f:
            f.writelines(fixed_lines)
        
        print(f"  ✅ Fixed {indent_fixed} indentation issues")
        return True
    else:
        print("  ⚠️  No obvious indentation issues found")
        return False

def quick_python_syntax_check():
    """Quick Python syntax check"""
    
    print("\n🔍 Running quick Python syntax check...")
    
    try:
        import subprocess
        result = subprocess.run([
            'python3', '-m', 'py_compile', 'app.py'
        ], capture_output=True, text=True, cwd='.')
        
        if result.returncode == 0:
            print("  ✅ Python syntax is valid")
            return True
        else:
            print(f"  ❌ Python syntax error: {result.stderr}")
            return False
    except Exception as e:
        print(f"  ❌ Syntax check failed: {e}")
        return False

def main():
    """Main fix function"""
    
    print("🚀 Fixing app.py indentation error...")
    
    if fix_indentation_error():
        if quick_python_syntax_check():
            print("\n🎯 Indentation fix successful!")
            print("  ✅ Python syntax is now valid")
            print("\n🔄 Try running the server again:")
            print("  python app.py")
        else:
            print("\n❌ Syntax still has issues")
    else:
        print("\n⚠️  No indentation fixes applied")

if __name__ == "__main__":
    main()
