#!/usr/bin/env python3
"""
Script to fix the ActionBlock import issue in cash_claim function.
"""

import re

# Read the file
with open('app.py', 'r') as f:
    content = f.read()

# Find and replace the incorrect import
old_code = """        if freebie_transfers:
            from action_block_factory import create_freebie_transfer
            action_block = create_freebie_transfer(
                user_id=user.id,
                freebie_transfers=freebie_transfers
            )
            success, committed_block, error = ActionBlockFactory.commit_action_block(action_block)
            if not success:
                current_app.logger.warning(f"[CashClaim] Failed to create ActionBlock for freebie transfer: {error}")"""

new_code = """        if freebie_transfers:
            from action_block_factory import ActionBlockFactory
            action_block = ActionBlockFactory.create_freebie_transfer_block(
                user_id=user.id,
                freebie_transfers=freebie_transfers
            )
            success, committed_block, error = ActionBlockFactory.commit_action_block(action_block)
            if not success:
                current_app.logger.warning(f"[CashClaim] Failed to create ActionBlock for freebie transfer: {error}")"""

# Replace the old code with the new code
if old_code in content:
    content = content.replace(old_code, new_code)
    
    # Write the modified content back to the file
    with open('app.py', 'w') as f:
        f.write(content)
    
    print("✅ Successfully fixed ActionBlock import in cash_claim function")
else:
    print("❌ Could not find the target code section in app.py")
