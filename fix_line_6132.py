#!/usr/bin/env python3
"""
Targeted fix for line 6132 indentation error
"""
import sys
import os

def fix_specific_indentation():
    """Fix the specific indentation error at line 6132"""
    
    print("🔧 Fixing specific indentation error at line 6132...")
    
    app_file = 'app.py'
    
    with open(app_file, 'r') as f:
        lines = f.readlines()
    
    # Check line 6132 specifically
    if len(lines) > 6132:
        problem_line = lines[6132]
        print(f"  🔍 Line 6132: {repr(problem_line)}")
        
        # Count leading spaces/tabs
        if problem_line.strip():
            leading_spaces = len(problem_line) - len(problem_line.lstrip())
            leading_tabs = len(problem_line) - len(problem_line.lstrip('\t'))
            
            print(f"  📏 Leading spaces: {leading_spaces}")
            print(f"  📏 Leading tabs: {leading_tabs}")
            
            # Fix the line - ensure it starts with proper indentation
            if leading_spaces > 0 and leading_spaces < 4:
                # This line needs proper indentation
                fixed_line = '    ' + problem_line.strip()
                lines[6132] = fixed_line
                print(f"  ✅ Fixed line 6132: {repr(fixed_line)}")
            elif leading_tabs > 0:
                # Replace tabs with spaces
                fixed_line = '    ' * leading_tabs + problem_line.lstrip('\t')
                lines[6132] = fixed_line
                print(f"  ✅ Fixed line 6132: {repr(fixed_line)}")
            else:
                print(f"  ⚠️  Line 6132 looks correct: {repr(problem_line)}")
        else:
            print("  ❌ File has fewer than 6133 lines")
            return False
    
    # Also check surrounding lines for context
    print(f"  🔍 Checking context around line 6132...")
    for i in range(max(0, 6132-5), min(len(lines), 6132+5)):
        line = lines[i] if i < len(lines) else ""
        print(f"    Line {i+1}: {repr(line)}")
    
    # Write the fixed file
    with open(app_file, 'w') as f:
        f.writelines(lines)
    
    print("  ✅ File updated")
    return True

def check_python_syntax():
    """Check Python syntax more thoroughly"""
    
    print("\n🔍 Checking Python syntax...")
    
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
        print(f"  ❌ Syntax check failed: {e}")
        return False

def main():
    """Main fix function"""
    
    print("🚀 Targeted fix for line 6132 indentation...")
    
    if fix_specific_indentation():
        if check_python_syntax():
            print("\n🎯 Indentation fix successful!")
            print("\n🔄 Try running the server:")
            print("  python app.py")
        else:
            print("\n❌ Syntax still has issues")
    else:
        print("\n❌ Could not fix line 6132")

if __name__ == "__main__":
    main()
