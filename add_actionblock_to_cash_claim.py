#!/usr/bin/env python3
"""
Script to add ActionBlock creation to cash_claim function for freebie transfers.
"""

import re

# Read the file
with open('app.py', 'r') as f:
    content = f.read()

# Find the location where we need to add the ActionBlock creation
# This is after db.session.add(user) and before the i3 subblock comment
old_code = """        db.session.add_all(reward_txs)
        db.session.add(user)

        # --- i3 subblock + musicchain log (uses DB block id as canonical pentablock id) ---"""

new_code = """        db.session.add_all(reward_txs)
        db.session.add(user)

        # --- Create ActionBlock for freebie transfer ---
        freebie_transfers = {}
        if daily_claimed:
            for res, amt in daily_rewards_calc.items():
                if amt > 0:
                    # Map resource names to action block expected keys
                    key_map = {
                        "McCC": "mccc",
                        "PIA": "pinteractions",
                        "TIA": "tinteractions",
                        "FUEL": "fuel",
                        "GAS": "gas"
                    }
                    key = key_map.get(res, res.lower())
                    freebie_transfers[key] = float(amt)
        if gen_claimed:
            for res, amt in gen_rewards_calc.items():
                if amt > 0:
                    # Map resource names to action block expected keys
                    key_map = {
                        "McCC": "mccc",
                        "PIA": "pinteractions",
                        "TIA": "tinteractions",
                        "FUEL": "fuel",
                        "GAS": "gas"
                    }
                    key = key_map.get(res, res.lower())
                    freebie_transfers[key] = float(freebie_transfers.get(key, 0) + amt)
        
        if freebie_transfers:
            from action_block_factory import create_freebie_transfer
            action_block = create_freebie_transfer(
                user_id=user.id,
                freebie_transfers=freebie_transfers
            )
            success, committed_block, error = ActionBlockFactory.commit_action_block(action_block)
            if not success:
                current_app.logger.warning(f"[CashClaim] Failed to create ActionBlock for freebie transfer: {error}")

        # --- i3 subblock + musicchain log (uses DB block id as canonical pentablock id) ---"""

# Replace the old code with the new code
if old_code in content:
    content = content.replace(old_code, new_code)
    
    # Write the modified content back to the file
    with open('app.py', 'w') as f:
        f.write(content)
    
    print("✅ Successfully added ActionBlock creation to cash_claim function")
else:
    print("❌ Could not find the target code section in app.py")
    print("The file may have been modified or the pattern doesn't match")
