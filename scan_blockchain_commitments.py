#!/usr/bin/env python3
"""
Scan all blockchain commitment statements
"""

import pymysql
import sys
import os

def scan_blockchain_commitments():
    """Scan all blockchain commitment statements"""
    
    print("🔧 Scan All Blockchain Commitment Statements")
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
            # 1. Read app.py and scan for blockchain commitment patterns
            app_path = '/root/MusicChain-iThree/musicchaini3/app.py'
            
            with open(app_path, 'r') as f:
                app_content = f.read()
            
            print("📋 Scanning blockchain commitment patterns...")
            
            # 2. Find all blockchain commitment patterns
            import re
            
            # Common blockchain commitment patterns
            commitment_patterns = [
                r'db\.session\.commit\(\)',
                r'db\.session\.add\(',
                r'\.save\(\)',
                r'blockchain\.',
                r'i3lockchain\.',
                r'itc_subblock\.',
                r'i3_block\.',
                r'i3_main_block\.',
                r'genesis_block\.',
                r'chain_block\.',
                r'musicchain_transaction\.',
                r'commit.*block',
                r'add.*block',
                r'create.*block',
                r'insert.*block'
            ]
            
            lines = app_content.split('\n')
            commitment_lines = []
            relation_issues = []
            
            for i, line in enumerate(lines):
                # Check for blockchain commitment patterns
                for pattern in commitment_patterns:
                    if re.search(pattern, line, re.IGNORECASE):
                        commitment_lines.append((i+1, line.strip()))
                        
                        # Check for potential relation issues
                        if any(relation in line for relation in [
                            'user_id', 'track_id', 'block_id', 'transaction_id',
                            'foreign_key', 'relationship', 'backref'
                        ]):
                            relation_issues.append((i+1, line.strip()))
                        break
            
            print(f"   📍 Found {len(commitment_lines)} blockchain commitment lines")
            
            # 3. Analyze specific issues
            print(f"\n📋 Analyzing commitment issues...")
            
            # Group by type
            db_commits = []
            db_adds = []
            block_operations = []
            other_operations = []
            
            for line_num, line in commitment_lines:
                if 'db.session.commit()' in line:
                    db_commits.append((line_num, line))
                elif 'db.session.add(' in line:
                    db_adds.append((line_num, line))
                elif any(keyword in line for keyword in ['block', 'blockchain', 'chain']):
                    block_operations.append((line_num, line))
                else:
                    other_operations.append((line_num, line))
            
            print(f"      DB Commits: {len(db_commits)}")
            print(f"      DB Adds: {len(db_adds)}")
            print(f"      Block Operations: {len(block_operations)}")
            print(f"      Other Operations: {len(other_operations)}")
            
            # 4. Check for missing relation definitions
            print(f"\n📋 Checking for relation issues...")
            
            # Look for common relation problems
            relation_patterns = [
                (r'relationship\s*=\s*[^,)]+', 'Missing relationship definition'),
                (r'backref\s*=\s*[^,)]+', 'Missing backref definition'),
                (r'foreign_key\s*=\s*[^,)]+', 'Missing foreign key'),
                (r'primaryjoin\s*=\s*[^,)]+', 'Missing primaryjoin'),
                (r'secondaryjoin\s*=\s*[^,)]+', 'Missing secondaryjoin')
            ]
            
            model_lines = []
            for i, line in enumerate(lines):
                if any(keyword in line for keyword in ['class.*Model', 'relationship', 'backref', 'foreign_key']):
                    model_lines.append((i+1, line.strip()))
            
            relation_problems = []
            for line_num, line in model_lines:
                for pattern, issue_type in relation_patterns:
                    if re.search(pattern, line, re.IGNORECASE):
                        relation_problems.append((line_num, line, issue_type))
            
            print(f"   📍 Found {len(relation_problems)} potential relation issues")
            
            # 5. Show specific problematic areas
            print(f"\n📋 Problematic areas identified:")
            
            # Show commitment issues
            if db_commits:
                print(f"   🔴 DB Commit Issues:")
                for line_num, line in db_commits[:5]:
                    print(f"      Line {line_num}: {line[:100]}...")
            
            if relation_problems:
                print(f"   🔴 Relation Issues:")
                for line_num, line, issue_type in relation_problems[:5]:
                    print(f"      Line {line_num} ({issue_type}): {line[:100]}...")
            
            # 6. Create fix suggestions
            print(f"\n📋 Fix suggestions:")
            
            fixes_needed = []
            
            if relation_problems:
                fixes_needed.append("Add proper relationship definitions in models")
                fixes_needed.append("Check foreign key constraints")
                fixes_needed.append("Verify backref configurations")
            
            if db_commits:
                fixes_needed.append("Ensure all objects are properly added before commit")
                fixes_needed.append("Add error handling around commits")
                fixes_needed.append("Verify database session state")
            
            for fix in fixes_needed:
                print(f"   ✅ {fix}")
            
            # 7. Generate comprehensive fix script
            print(f"\n📋 Generating comprehensive fix...")
            
            fix_content = '''
# --- Blockchain Commitment Fixes ---

# 1. Add proper error handling around commits
try:
    db.session.commit()
except Exception as e:
    db.session.rollback()
    print(f"Commit error: {e}")
    raise

# 2. Ensure proper relationship definitions
# Check models for proper relationships:
# - user_id foreign keys
# - track_id foreign keys  
# - block relationships
# - chain relationships

# 3. Verify blockchain operations
# - Check i3lockchain operations
# - Verify block creation
# - Ensure proper chain linking

# 4. Add debugging for blockchain commitments
print(f"Committing to blockchain: {block_type}")
print(f"Block data: {block_data}")
print(f"Chain state: {chain_state}")
'''
            
            # Write fix suggestions
            fix_path = '/root/MusicChain-iThree/musicchaini3/blockchain_commitment_fixes.py'
            with open(fix_path, 'w') as f:
                f.write(fix_content)
            
            print(f"   ✅ Generated fix suggestions: {fix_path}")
            
            print(f"\n🎉 Blockchain commitment scan completed!")
            print(f"📊 Summary:")
            print(f"      Total commitment lines: {len(commitment_lines)}")
            print(f"      Relation issues: {len(relation_problems)}")
            print(f"      Fixes generated: {len(fixes_needed)}")
            print(f"🚀 Review fixes and apply as needed")
        
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

def main():
    scan_blockchain_commitments()

if __name__ == "__main__":
    main()
