#!/usr/bin/env python3
"""
Update Existing ActionBlock #3 prev_hash to Link to Block 2
- Sets ActionBlock #3 prev_hash to genesis ITCBlock hash (Block 2)
"""

import sys
sys.path.insert(0, '/root/MusicChain-iThree/musicchaini3')

import os
os.environ['FLASK_ENV'] = 'production'

from extensions import db
from blockchain_models import ActionBlock, BlockModel as _BlockModel
from flask import Flask

# Create minimal Flask app
app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///musicchain.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db.init_app(app)

def update_actionblock_prev_hash():
    """Update ActionBlock #3 prev_hash to Block 2 hash"""
    with app.app_context():
        print("=" * 60)
        print("UPDATING ACTIONBLOCK #3 PREV_HASH")
        print("=" * 60)
        
        # Get Block 2 (genesis ITCBlock)
        genesis_itcblock = _BlockModel.query.filter_by(index=2).first()
        
        if not genesis_itcblock:
            print("\n❌ Block 2 (genesis ITCBlock) not found!")
            return
        
        print(f"\nBlock 2 (genesis ITCBlock):")
        print(f"  Hash: {genesis_itcblock.hash}")
        
        # Get ActionBlock #3 (block_number=1 since it's the first ActionBlock)
        actionblock = ActionBlock.query.filter_by(block_number=1).first()
        
        if not actionblock:
            print("\n❌ ActionBlock #3 not found!")
            return
        
        print(f"\nCurrent ActionBlock #3:")
        print(f"  ID: {actionblock.id}")
        print(f"  Block Number: {actionblock.block_number}")
        print(f"  Action Type: {actionblock.action_type}")
        print(f"  Current prev_hash: {actionblock.prev_hash}")
        print(f"  Block hash: {actionblock.block_hash}")
        
        # Update prev_hash
        print(f"\nUpdating prev_hash to Block 2 hash: {genesis_itcblock.hash}")
        actionblock.prev_hash = genesis_itcblock.hash
        db.session.add(actionblock)
        db.session.commit()
        
        print("\n✅ ActionBlock #3 prev_hash updated successfully!")
        print(f"  New prev_hash: {actionblock.prev_hash}")

if __name__ == "__main__":
    update_actionblock_prev_hash()
