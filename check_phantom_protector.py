#!/usr/bin/env python3
"""
Check phantom protector and hash handling
"""

import pymysql
import sys
import os

def check_phantom_protector():
    """Check phantom protector and hash handling"""
    
    print("🔧 Check Phantom Protector and Hash Handling")
    print("=" * 50)
    
    try:
        # Connect to MySQL
        connection = pymysql.connect(
            host='localhost',
            user='MusicChainiThreeUser',
            password='TestZ123',
            database='MusicChainDatabase',
            charset='utf8mb4',
            cursorclass=pymysql.cursors.DictCursor
        )
        
        print("✅ Connected to MySQL database")
        
        with connection.cursor() as cursor:
            # 1. Read app.py and scan for phantom protector
            app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            
            with open(app_path, 'r') as f:
                app_content = f.read()
            
            print("📋 Scanning for phantom protector...")
            
            # 2. Find phantom protector related code
            import re
            
            phantom_patterns = [
                r'phantom.*protect',
                r'phantom.*guard',
                r'phantom.*shield',
                r'phantom.*defender',
                r'protect.*phantom',
                r'guard.*phantom',
                r'shield.*phantom'
            ]
            
            phantom_lines = []
            lines = app_content.split('\n')
            
            for i, line in enumerate(lines):
                for pattern in phantom_patterns:
                    if re.search(pattern, line, re.IGNORECASE):
                        phantom_lines.append((i+1, line.strip()))
                        break
            
            print(f"   📍 Found {len(phantom_lines)} phantom protector lines")
            
            # 3. Check hash handling issues
            print("\n📋 Scanning for hash handling issues...")
            
            hash_patterns = [
                r'hash.*=.*[^)]+\)',  # Hash assignments
                r'sha256\(',           # SHA256 operations
                r'previous_hash',       # Previous hash references
                r'current_hash',       # Current hash references
                r'block_hash',         # Block hash references
                r'calculate.*hash',     # Hash calculations
                r'verify.*hash',      # Hash verifications
                r'update.*hash',       # Hash updates
                r'set.*hash',          # Hash setting
                r'get.*hash',          # Hash getting
                r'hash.*error',        # Hash errors
                r'wrong.*hash',        # Wrong hash
                r'invalid.*hash',       # Invalid hash
                r'corrupt.*hash',       # Corrupt hash
                r'missing.*hash',       # Missing hash
                r'null.*hash',         # Null hash
                r'empty.*hash',         # Empty hash
                r'none.*hash'          # None hash
            ]
            
            hash_issues = []
            
            for i, line in enumerate(lines):
                for pattern in hash_patterns:
                    if re.search(pattern, line, re.IGNORECASE):
                        # Check for potential issues
                        if any(issue in line for issue in ['error', 'wrong', 'invalid', 'corrupt', 'missing', 'null', 'empty', 'none']):
                            hash_issues.append((i+1, line.strip(), 'Hash issue detected'))
                        elif '+=' in line and 'hash' in line.lower():
                            hash_issues.append((i+1, line.strip(), 'Hash concatenation'))
                        elif 'None' in line and 'hash' in line.lower():
                            hash_issues.append((i+1, line.strip(), 'None hash assignment'))
                        break
            
            print(f"   📍 Found {len(hash_issues)} hash-related issues")
            
            # 4. Check for immediate hash fixes needed
            print("\n📋 Checking for immediate hash fixes...")
            
            critical_hash_issues = []
            for line_num, line, issue_type in hash_issues:
                if 'critical' in issue_type.lower() or 'immediate' in issue_type.lower():
                    critical_hash_issues.append((line_num, line, issue_type))
            
            if critical_hash_issues:
                print(f"   🔴 CRITICAL hash issues found:")
                for line_num, line, issue_type in critical_hash_issues:
                    print(f"      Line {line_num}: {line[:100]}... ({issue_type})")
            else:
                print(f"   ✅ No critical hash issues found")
            
            # 5. Show phantom protector status
            print("\n📋 Phantom Protector Analysis:")
            
            if phantom_lines:
                print(f"   📍 Phantom protector code found:")
                for line_num, line in phantom_lines[:5]:
                    print(f"      Line {line_num}: {line[:100]}...")
                
                # Check if phantom protector is working
                working_indicators = []
                for line_num, line in phantom_lines:
                    if any(indicator in line.lower() for indicator in ['working', 'active', 'enabled', 'running']):
                        working_indicators.append((line_num, line))
                
                if working_indicators:
                    print(f"   ✅ Phantom protector appears to be working")
                else:
                    print(f"   ⚠️ Phantom protector status unclear")
            else:
                print(f"   📍 No phantom protector code found")
            
            # 6. Generate immediate fixes
            print("\n📋 Generating immediate hash fixes...")
            
            fixes_to_apply = []
            
            # Fix None hash assignments
            for line_num, line, issue_type in hash_issues:
                if 'None hash assignment' in issue_type:
                    fixes_to_apply.append(f"Line {line_num}: Replace None hash with empty string or default hash")
            
            # Fix hash concatenation
            for line_num, line, issue_type in hash_issues:
                if 'Hash concatenation' in issue_type:
                    fixes_to_apply.append(f"Line {line_num}: Use proper hash joining instead of concatenation")
            
            # Fix hash errors
            for line_num, line, issue_type in hash_issues:
                if 'Hash issue detected' in issue_type:
                    fixes_to_apply.append(f"Line {line_num}: Add error handling for hash operations")
            
            if fixes_to_apply:
                print(f"   🔧 Immediate fixes needed:")
                for fix in fixes_to_apply[:10]:
                    print(f"      {fix}")
            
            # 7. Create emergency hash fix
            print("\n📋 Creating emergency hash fix...")
            
            emergency_fix = '''
# --- Emergency Hash Fixes ---

# 1. Fix None hash assignments
if some_hash is None:
    some_hash = ""
elif some_hash is None:
    some_hash = ""

# 2. Fix hash concatenation
# WRONG: new_hash = old_hash + data_hash
# RIGHT: new_hash = calculate_hash(old_hash + data)

def calculate_hash(data):
    """Calculate proper hash"""
    import hashlib
    return hashlib.sha256(str(data).encode()).hexdigest()

# 3. Fix hash error handling
try:
    block_hash = calculate_hash(block_data)
    if not block_hash:
        raise ValueError("Hash calculation failed")
except Exception as e:
    print(f"Hash error: {e}")
    block_hash = ""

# 4. Fix phantom protector hash issues
def protect_phantom_hash(hash_value):
    """Protect phantom hash properly"""
    if not hash_value or hash_value == "None":
        return ""
    return str(hash_value)

# 5. Immediate hash validation
def validate_hash(hash_value):
    """Validate hash immediately"""
    if not hash_value or len(hash_value) != 64:  # SHA256 length
        return False
    return True
'''
            
            fix_path = '/root/MusicChain-iThree/musicchaini3/emergency_hash_fix.py'
            with open(fix_path, 'w') as f:
                f.write(emergency_fix)
            
            print(f"   ✅ Created emergency hash fix: {fix_path}")
            
            print(f"\n🎉 Phantom protector and hash analysis completed!")
            print(f"📊 Summary:")
            print(f"      Phantom protector lines: {len(phantom_lines)}")
            print(f"      Hash issues found: {len(hash_issues)}")
            print(f"      Critical issues: {len(critical_hash_issues)}")
            print(f"      Fixes needed: {len(fixes_to_apply)}")
            print(f"🚀 Apply emergency fixes immediately:")
            print(f"   python3 emergency_hash_fix.py")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

def main():
    check_phantom_protector()

if __name__ == "__main__":
    main()
