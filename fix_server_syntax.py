#!/usr/bin/env python3
"""
Fix syntax error in server app.py - missing except/finally block
"""
import sys
import os
import ast

def find_and_fix_syntax_error(file_path):
    """Find and fix the specific syntax error"""
    
    print(f"🔧 Checking {file_path}...")
    
    try:
        with open(file_path, 'r') as f:
            content = f.read()
        
        # Try to parse to find the exact error
        try:
            ast.parse(content)
            print(f"✅ {file_path}: Syntax already valid")
            return False
        except SyntaxError as e:
            print(f"❌ {file_path}: Syntax Error at line {e.lineno}")
            print(f"   Error: {e.msg}")
            
            if e.text:
                print(f"   Context: {e.text.strip()}")
            
            # Look for the specific error pattern
            lines = content.split('\n')
            error_line = e.lineno - 1  # Convert to 0-based
            
            if error_line < len(lines):
                # Look backwards to find the try block
                for i in range(error_line, max(0, error_line - 50), -1):
                    line = lines[i].strip()
                    if line.startswith('try:'):
                        print(f"   Found try block at line {i+1}")
                        
                        # Check if this try block has a corresponding except
                        try_indent = len(lines[i]) - len(lines[i].lstrip())
                        found_except = False
                        
                        for j in range(i + 1, min(len(lines), i + 200)):
                            check_line = lines[j].strip()
                            if (check_line.startswith('except') or check_line.startswith('finally')):
                                check_indent = len(lines[j]) - len(lines[j].lstrip())
                                if check_indent == try_indent:
                                    found_except = True
                                    print(f"   Found corresponding except/finally at line {j+1}")
                                    break
                        
                        if not found_except:
                            print(f"   🚨 Missing except block for try at line {i+1}")
                            
                            # Find where to insert the except block
                            # Look for the end of the function or next function definition
                            insert_pos = -1
                            for j in range(i + 1, min(len(lines), i + 100)):
                                line_check = lines[j].strip()
                                if line_check.startswith('@app.route') or line_check.startswith('def ') or line_check.startswith('return'):
                                    insert_pos = j
                                    break
                            
                            if insert_pos == -1:
                                insert_pos = len(lines) - 1
                            
                            # Insert except block
                            except_block = "    except Exception as e:\n        app.logger.error(f'Exchange error: {e}')\n        return jsonify({'success': False, 'error': f'Exchange failed: {str(e)}'}), 500\n"
                            
                            lines.insert(insert_pos, except_block)
                            print(f"   ✅ Added except block at line {insert_pos+1}")
                            
                            # Write fixed content
                            fixed_content = '\n'.join(lines)
                            with open(file_path, 'w') as f:
                                f.write(fixed_content)
                            
                            print(f"   ✅ Fixed {file_path}")
                            return True
                        break
            
            return False
            
    except FileNotFoundError:
        print(f"⚠️  {file_path}: File not found")
        return False
    except Exception as e:
        print(f"❌ {file_path}: Unexpected error - {e}")
        return False

def main():
    """Main fix function"""
    
    print("🚀 Fixing syntax error in server app.py...")
    
    # Possible locations where the server might be running from
    possible_paths = [
        '/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3/app.py',
        '/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3 (2)/app.py',
        '/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3/app.py',
        'app.py'  # Current directory
    ]
    
    fixed_any = False
    for path in possible_paths:
        if find_and_fix_syntax_error(path):
            fixed_any = True
    
    if fixed_any:
        print("\n🎯 Syntax error fixed successfully!")
        print("  ✅ Ready to restart server")
    else:
        print("\n❌ No syntax errors found or could not fix")
        print("  💡 The error might be in a different location")
        print("  💡 Check if you're running the server from the correct directory")

if __name__ == "__main__":
    main()
