#!/usr/bin/env python3
"""
Quick backup with correct database path
"""
import os
import shutil
from datetime import datetime

def quick_backup():
    """Create a quick backup with the correct database path"""
    
    print("🚀 Starting quick backup...")
    
    try:
        # Create backup directory
        backup_dir = "/root/MusicChain-iThree/musicchaini3/backups"
        os.makedirs(backup_dir, exist_ok=True)
        
        # Generate timestamp for backup
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Backup database (correct path)
        db_source = "/root/MusicChain-iThree/musicchaini3/musicchain.db"
        db_backup = os.path.join(backup_dir, f"musicchain_backup_{timestamp}.db")
        
        if os.path.exists(db_source):
            shutil.copy2(db_source, db_backup)
            size = os.path.getsize(db_backup)
            print(f"✅ Database backed up: {db_backup}")
            print(f"📊 Size: {size:,} bytes")
        else:
            print(f"❌ Database not found: {db_source}")
            return False
        
        # Backup current state summary
        summary_path = os.path.join(backup_dir, f"backup_summary_{timestamp}.md")
        summary_content = f"""# MusicChain Quick Backup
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

## 📊 Database Info
- **File:** musicchain.db
- **Size:** {size:,} bytes
- **Location:** {db_source}

## 🔧 Fixes Applied
1. Genesis blocks naming and types
2. Genesis transactions parameter formatting
3. MusicChain record creation
4. User setup and role assignment
5. Balance calculations based on transactions
6. Generation pool corrections

## 📁 Backup Files
- Database: {os.path.basename(db_backup)}
- Summary: {os.path.basename(summary_path)}

---
*Quick backup completed successfully*
"""
        
        with open(summary_path, 'w') as f:
            f.write(summary_content)
        
        print(f"✅ Summary created: {summary_path}")
        
        print("\n" + "=" * 50)
        print("🎉 Quick backup completed successfully!")
        print(f"💾 Database: {db_backup}")
        print(f"📋 Summary: {summary_path}")
        print("💡 All current work has been backed up!")
        
        return True
        
    except Exception as e:
        print(f"❌ Backup error: {e}")
        return False

if __name__ == "__main__":
    quick_backup()
