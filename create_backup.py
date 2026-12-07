#!/usr/bin/env python3
"""
Create a comprehensive backup of the current MusicChain blockchain state
"""
import sys
import os
import shutil
from datetime import datetime

# Add the musicchaini3 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

def create_database_backup():
    """Create a backup of the database"""
    
    print("💾 Creating database backup...")
    
    try:
        # Create backup directory
        backup_dir = os.path.join(os.path.dirname(__file__), 'backups')
        os.makedirs(backup_dir, exist_ok=True)
        
        # Generate timestamp for backup
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_name = f"musicchain_backup_{timestamp}"
        backup_path = os.path.join(backup_dir, backup_name)
        
        # Copy database file
        db_source = os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3', 'musicchain.db')
        
        if os.path.exists(db_source):
            shutil.copy2(db_source, backup_path)
            print(f"✅ Database backed up to: {backup_path}")
            return backup_path
        else:
            print(f"❌ Database file not found at: {db_source}")
            return None
            
    except Exception as e:
        print(f"❌ Error creating database backup: {e}")
        return None

def create_code_backup():
    """Create a backup of important code files"""
    
    print("\n📁 Creating code backup...")
    
    try:
        # Create backup directory
        backup_dir = os.path.join(os.path.dirname(__file__), 'backups', 'code')
        os.makedirs(backup_dir, exist_ok=True)
        
        # Generate timestamp for backup
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        code_backup_path = os.path.join(backup_dir, f"code_backup_{timestamp}")
        os.makedirs(code_backup_path, exist_ok=True)
        
        # Files to backup
        files_to_backup = [
            'MusicChainDesktopiThree/musicchaini3/app.py',
            'MusicChainDesktopiThree/musicchaini3/blockchain_models.py',
            'MusicChainDesktopiThree/musicchaini3/tx_blockchain.py',
            'MusicChainDesktopiThree/musicchaini3/templates/I3lockchain_view.html'
        ]
        
        # Scripts we created
        scripts_to_backup = [
            'fix_genesis_transactions_final.py',
            'create_and_process_musicchain.py',
            'create_musicchain_fixed.py',
            'simple_musicchain_create.py',
            'setup_admin_user_fixed.py',
            'update_existing_admin.py',
            'setup_users_correctly.py',
            'setup_users_simple.py',
            'fix_musicchain_balances.py',
            'verify_and_fix_balances.py',
            'fix_musicchain_generation.py',
            'fix_generation_ambiguous.py'
        ]
        
        # Backup code files
        for file_path in files_to_backup:
            source = os.path.join(os.path.dirname(__file__), file_path)
            if os.path.exists(source):
                dest = os.path.join(code_backup_path, os.path.basename(file_path))
                shutil.copy2(source, dest)
                print(f"  ✅ Backed up: {file_path}")
        
        # Backup our scripts
        scripts_backup_path = os.path.join(code_backup_path, 'scripts')
        os.makedirs(scripts_backup_path, exist_ok=True)
        
        for script in scripts_to_backup:
            source = os.path.join(os.path.dirname(__file__), script)
            if os.path.exists(source):
                dest = os.path.join(scripts_backup_path, script)
                shutil.copy2(source, dest)
                print(f"  ✅ Backed up script: {script}")
        
        print(f"✅ Code backed up to: {code_backup_path}")
        return code_backup_path
        
    except Exception as e:
        print(f"❌ Error creating code backup: {e}")
        return None

def create_state_summary():
    """Create a summary of the current state"""
    
    print("\n📋 Creating state summary...")
    
    try:
        # Create backup directory
        backup_dir = os.path.join(os.path.dirname(__file__), 'backups')
        os.makedirs(backup_dir, exist_ok=True)
        
        # Generate timestamp for backup
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        summary_path = os.path.join(backup_dir, f"state_summary_{timestamp}.md")
        
        summary_content = f"""# MusicChain Backup Summary
**Created:** {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

## 🎯 Current Status
- ✅ Genesis blocks created and named correctly
- ✅ Block #0 named 'ithree-genesis'
- ✅ Genesis transactions inserted (9 total)
- ✅ MusicChain record created with proper balances
- ✅ User ID 0: MusicChain system user
- ✅ User ID 1: I3LACKOUT admin user
- ✅ MusicChain connected to correct users
- ✅ Admin balances set for testing
- ✅ Generation pools calculated correctly

## 📊 Expected Balances
- **ITC Balance:** From genesis rewards only
- **McCC Balance:** (rewards - costs + penta seed)
- **Fuel Balance:** From penta seed (31.0)
- **Gas Balance:** From penta seed (93.0)

## 🔧 Fixes Applied
1. **Genesis Blocks:** Fixed naming and types
2. **Genesis Transactions:** Fixed parameter formatting
3. **MusicChain Record:** Created with correct schema
4. **User Setup:** Corrected IDs and roles
5. **Balance Calculations:** Fixed based on actual transactions
6. **Generation Pools:** Included ITC generation

## 📁 Backup Files Created
- Database backup: musicchain_backup_{timestamp}.db
- Code backup: code_backup_{timestamp}/
- State summary: state_summary_{timestamp}.md

## 🚀 Next Steps
- Verify all balances are correct
- Test admin functionality
- Add real transactions if needed
- Test blockchain operations

---
*Backup created automatically by MusicChain backup script*
"""
        
        with open(summary_path, 'w') as f:
            f.write(summary_content)
        
        print(f"✅ State summary created: {summary_path}")
        return summary_path
        
    except Exception as e:
        print(f"❌ Error creating state summary: {e}")
        return None

def main():
    """Main backup function"""
    
    print("🚀 Starting comprehensive MusicChain backup...")
    print("=" * 60)
    
    # Create database backup
    db_backup = create_database_backup()
    
    # Create code backup
    code_backup = create_code_backup()
    
    # Create state summary
    summary = create_state_summary()
    
    print("\n" + "=" * 60)
    
    if db_backup and code_backup and summary:
        print("🎉 Comprehensive backup completed successfully!")
        print(f"💾 Database: {db_backup}")
        print(f"📁 Code: {code_backup}")
        print(f"📋 Summary: {summary}")
        print("\n💡 All current work has been safely backed up!")
        print("🔒 You can now proceed with confidence!")
    else:
        print("\n⚠️  Some backup components failed. Check the logs above.")

if __name__ == "__main__":
    main()
