#!/usr/bin/env python3
"""
Simple MusicChain record creation using ORM
"""
import sys
import os

# Add the musicchaini3 directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from app import app
from extensions import db
from blockchain_models import MusicChain
from sqlalchemy import text
from datetime import datetime
import traceback

def create_musicchain_orm():
    """Create MusicChain record using ORM"""
    
    print("🔧 Creating MusicChain record using ORM...")
    
    with app.app_context():
        try:
            # Check if MusicChain record exists
            musicchain = db.session.query(MusicChain).first()
            if musicchain:
                print("✅ MusicChain record already exists")
                print(f"📊 Current state:")
                print(f"  - ID: {musicchain.id}")
                print(f"  - McCC Balance: {musicchain.musicchain_balance_mccc}")
                print(f"  - Fuel Balance: {musicchain.musicchain_balance_fuel}")
                print(f"  - Gas Balance: {musicchain.musicchain_balance_gas}")
                print(f"  - ITC Balance: {musicchain.musicchain_balance_itc}")
                return musicchain
            
            # Create new MusicChain record
            print("📝 Creating new MusicChain record...")
            musicchain = MusicChain(
                id=1,
                musicchain_balance_mccc=53.0,
                musicchain_balance_fuel=31.0,
                musicchain_balance_gas=93.0,
                musicchain_balance_itc=223.0,
                musicchain_generation_mccc=52.0,
                musicchain_generation_fuel=31.0,
                musicchain_generation_gas=93.0,
                musicchain_generation_itc=0.0,
                burned_mccc=404.0,
                burned_total=404.0,
                musicchain_interaction=0.0,
                last_updated=datetime.utcnow(),
                musicchain_genesis_rewarded=False
            )
            
            db.session.add(musicchain)
            db.session.commit()
            
            print("✅ MusicChain record created successfully!")
            print(f"📊 Created state:")
            print(f"  - ID: {musicchain.id}")
            print(f"  - McCC Balance: {musicchain.musicchain_balance_mccc}")
            print(f"  - Fuel Balance: {musicchain.musicchain_balance_fuel}")
            print(f"  - Gas Balance: {musicchain.musicchain_balance_gas}")
            print(f"  - ITC Balance: {musicchain.musicchain_balance_itc}")
            
            return musicchain
            
        except Exception as e:
            print(f"❌ Error creating MusicChain record: {e}")
            traceback.print_exc()
            db.session.rollback()
            return None

def main():
    """Main function"""
    
    print("🚀 Starting simple MusicChain creation...")
    
    # Create MusicChain record
    musicchain = create_musicchain_orm()
    
    if musicchain:
        print("\n🎉 MusicChain creation completed successfully!")
        print("💡 Ready for admin user setup!")
    else:
        print("\n❌ Failed to create MusicChain record!")

if __name__ == "__main__":
    main()
