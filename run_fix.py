#!/usr/bin/env python3
"""
Simple script to run the indentation fix
"""

print("🔧 Running Indentation Fix...")
print("=" * 50)

import subprocess
import sys

try:
    # Run the indentation fix script
    result = subprocess.run([sys.executable, 'fix_indentation_error.py'], 
                          capture_output=True, text=True)
    
    print(result.stdout)
    if result.stderr:
        print("Errors:", result.stderr)
    
    print("🎉 Fix completed!")
    print("🚀 Now run: flask run --debug")
    
except Exception as e:
    print(f"❌ Error: {e}")
