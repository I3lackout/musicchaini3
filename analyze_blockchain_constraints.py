#!/usr/bin/env python3
"""
Fix null constraints for blockchain models - SQLite version
"""

import sys
import os
sys.path.append('/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3')

from sqlalchemy import text, inspect
from extensions import db

def check_sqlite_constraints():
    """Check constraints in SQLite database"""
    
    print("🔍 Checking SQLite blockchain model constraints...")
    
    # Get table info
    inspector = inspect(db.engine)
    
    critical_tables = [
        'blockchain_transaction',
        'music_chain_log', 
        'user_active_chain_block',
        'user_passive_chain_block',
        'musicchain_global_chain_block',
        'musicchain'
    ]
    
    for table_name in critical_tables:
        if table_name in inspector.get_table_names():
            print(f"\n📋 {table_name}:")
            
            columns = inspector.get_columns(table_name)
            for col in columns:
                # SQLite doesn't store nullable info the same way, check from model
                nullable = col.get('nullable', True)
                status = "✅" if not nullable else "⚠️"
                print(f"   {status} {col['name']}: nullable={nullable}")
        else:
            print(f"\n❌ Table {table_name} not found")

def analyze_blockchain_models():
    """Analyze blockchain model definitions for null constraints"""
    
    print("\n🔍 Analyzing blockchain model definitions...")
    
    # Read model files
    model_files = [
        '/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3/blockchain_models.py',
        '/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3/blockchain_models_onchain.py',
        '/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3/blockchain_transaction.py'
    ]
    
    issues = []
    
    for file_path in model_files:
        print(f"\n📄 {os.path.basename(file_path)}:")
        
        with open(file_path, 'r') as f:
            content = f.read()
            lines = content.split('\n')
            
        for i, line in enumerate(lines, 1):
            if 'db.Column' in line and 'nullable=' not in line and 'primary_key' not in line:
                # Check if this should have nullable=False
                if any(keyword in line for keyword in ['user_id', 'amount', 'tx_type', 'from_user', 'to_user']):
                    issues.append(f"{os.path.basename(file_path)}:{i} - {line.strip()}")
                    print(f"   ❌ Line {i}: {line.strip()}")
    
    if issues:
        print(f"\n🚨 Found {len(issues)} potential null constraint issues:")
        for issue in issues:
            print(f"   - {issue}")
    else:
        print("\n✅ No obvious null constraint issues found in model definitions")

def check_user_model_duplicates():
    """Check User model for duplicate fields"""
    
    print("\n🔍 Checking User model for duplicate fields...")
    
    user_model_path = '/home/i3lackout/Documents/MusicChainAppiThree/MusicChainDesktopiThree/musicchaini3/blockchain_models.py'
    
    with open(user_model_path, 'r') as f:
        content = f.read()
    
    # Find all field definitions
    import re
    fields = re.findall(r'(\w+)\s*=\s*db\.Column', content)
    
    duplicates = []
    seen = set()
    for field in fields:
        if field in seen and field not in ['id']:  # id can appear multiple times legitimately
            duplicates.append(field)
        seen.add(field)
    
    if duplicates:
        print(f"❌ Found duplicate fields: {duplicates}")
    else:
        print("✅ No duplicate fields found")

def generate_fix_suggestions():
    """Generate SQL fix suggestions for common issues"""
    
    print("\n💡 Suggested fixes for BlockchainTransaction model:")
    
    fixes = [
        "from_user = db.Column(db.String(255), nullable=False)",
        "to_user = db.Column(db.String(255), nullable=False)", 
        "amount = db.Column(db.Float, nullable=False)",
        "tx_type = db.Column(db.String(64), nullable=False)",
        "user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)",
        "timestamp = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)"
    ]
    
    for fix in fixes:
        print(f"   - {fix}")

if __name__ == "__main__":
    print("🚀 Starting blockchain null constraint analysis (SQLite version)...")
    
    try:
        # Import app context for SQLite
        from app import app
        with app.app_context():
            # Check current constraints
            check_sqlite_constraints()
            
            # Analyze model definitions
            analyze_blockchain_models()
            
            # Check for duplicates
            check_user_model_duplicates()
            
            # Generate fix suggestions
            generate_fix_suggestions()
            
            print("\n🎯 Blockchain null constraint analysis complete!")
            
    except Exception as e:
        print(f"❌ Error during analysis: {e}")
        # Try model-only analysis if database fails
        print("\n🔄 Trying model-only analysis...")
        analyze_blockchain_models()
        check_user_model_duplicates()
        generate_fix_suggestions()
