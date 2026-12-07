"""
ActionBlock Factory - Production-Grade System Actions

🔵 Blue Action Blocks - System-level, user-initiated irreversible events

Color Semantics:
🔵 Blue = "the system listened to a human decision"
🔴 Red = Penalties, violations, destructive chain events  
🟣 Purple = Inter-token / value translation logic
🟡 Gold = Creative assets / value generators

This factory ensures consistent ActionBlock creation across the system.
"""

from datetime import datetime, timezone
from flask import request
import hashlib
from extensions import db
from blockchain_models import ActionBlock


class ActionBlockFactory:
    """
    Factory class for creating ActionBlocks with consistent patterns
    and audit trails for system-level user actions.
    """
    
    # Action type constants for consistency
    ACCOUNT_DELETE = 'ACCOUNT_DELETE'
    SESSION_TERMINATE = 'SESSION_TERMINATE'
    ACCEPT_TOS_CHANGE = 'ACCEPT_TOS_CHANGE'
    BURN_ASSETS = 'BURN_ASSETS'
    MIGRATE_IDENTITY = 'MIGRATE_IDENTITY'
    LOCK_WALLET = 'LOCK_WALLET'
    REVOKE_KEYS = 'REVOKE_KEYS'
    PRIVACY_CHANGE = 'PRIVACY_CHANGE'
    DATA_EXPORT = 'DATA_EXPORT'
    CONSENT_WITHDRAW = 'CONSENT_WITHDRAW'
    CANCEL_TRADING_OFFER = 'CANCEL_TRADING_OFFER'
    
    # Gold Economic Actions
    UPLOAD_TRACK = 'UPLOAD_TRACK'
    UPDATE_TRACK = 'UPDATE_TRACK'
    LIVE_SESSION_SAVE = 'LIVE_SESSION_SAVE'
    BOOST_TRACK = 'BOOST_TRACK'
    
    # Purple Governance Actions
    STAKE_ITC = 'STAKE_ITC'
    UNSTAKE_ITC = 'UNSTAKE_ITC'
    VERIFICATION_EVENT = 'VERIFICATION_EVENT'
    MEMBERSHIP_UPGRADE = 'MEMBERSHIP_UPGRADE'
    
    # Green Economic Actions
    FREEBIE_TRANSFER = 'FREEBIE_TRANSFER'
    
    @classmethod
    def create_action_block(cls, action_type, actor_user_id, payload=None, 
                           target_user_id=None, confirmation_data=None):
        """
        Create an ActionBlock with full audit trail and chain effects tracking.
        
        Args:
            action_type: One of the factory constants
            actor_user_id: User initiating the action
            payload: Dictionary with action-specific data
            target_user_id: User affected by action (if different from actor)
            confirmation_data: Data for confirmation hash (e.g., confirmation text)
            
        Returns:
            ActionBlock instance (not yet committed to database)
        """
        # Validate action type
        valid_actions = [
            cls.ACCOUNT_DELETE, cls.SESSION_TERMINATE, cls.ACCEPT_TOS_CHANGE,
            cls.BURN_ASSETS, cls.MIGRATE_IDENTITY, cls.LOCK_WALLET,
            cls.REVOKE_KEYS, cls.PRIVACY_CHANGE, cls.DATA_EXPORT,
            cls.CONSENT_WITHDRAW, cls.CANCEL_TRADING_OFFER,
            # Gold Economic Actions
            cls.UPLOAD_TRACK, cls.UPDATE_TRACK, cls.LIVE_SESSION_SAVE, cls.BOOST_TRACK,
            # Purple Governance Actions
            cls.STAKE_ITC, cls.UNSTAKE_ITC, cls.VERIFICATION_EVENT, cls.MEMBERSHIP_UPGRADE,
            # Green Economic Actions
            cls.FREEBIE_TRANSFER
        ]
        
        if action_type not in valid_actions:
            raise ValueError(f"Invalid action_type: {action_type}. Must be one of {valid_actions}")
        
        # Enrich payload with standard audit data
        if payload is None:
            payload = {}
            
        payload.update({
            'ip_address': cls._get_client_ip(),
            'user_agent': cls._get_user_agent(),
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'action_source': 'web_interface'  # Can be extended for API, mobile, etc.
        })
        
        # Create ActionBlock
        action_block = ActionBlock(
            action_type=action_type,
            actor_user_id=actor_user_id,
            target_user_id=target_user_id or actor_user_id,
            payload=payload
        )
        
        # Add confirmation hash if provided
        if confirmation_data:
            confirmation_string = f"{actor_user_id}{action_type}{confirmation_data}{action_block.created_at.isoformat()}"
            action_block.confirmation_hash = hashlib.sha256(confirmation_string.encode()).hexdigest()
        
                # Generate confirmation hash for linking
        action_block.generate_confirmation_hash()
        
        return action_block
    
    @classmethod
    def create_account_delete_block(cls, user, confirmation_text, positive_balances, 
                                   deleted_track_ids, total_resources):
        """
        Factory method specifically for account deletion actions.
        """
        payload = {
            'username': user.username,
            'email': user.email,
            'confirmation_text': confirmation_text,
            'balances': {
                'money_balance': float(user.money_balance) if user.money_balance else 0.0,
                'money_usd_balance': float(user.money_usd_balance) if user.money_usd_balance else 0.0,
                'mccc_balance': float(user.mccc_balance) if user.mccc_balance else 0.0,
                'itc_balance': float(user.itc_balance) if user.itc_balance else 0.0,
                'mc_balance': float(user.mc_balance) if user.mc_balance else 0.0,
                'fuel_balance': float(user.fuel_balance) if user.fuel_balance else 0.0,
                'gas_balance': float(user.gas_balance) if user.gas_balance else 0.0
            },
            'tracks_count': len(deleted_track_ids),
            'track_ids': deleted_track_ids,
            'total_resources_transferred': float(total_resources)
        }
        
        action_block = cls.create_action_block(
            action_type=cls.ACCOUNT_DELETE,
            actor_user_id=user.id,
            payload=payload,
            confirmation_data=confirmation_text
        )
        
        # Add chain effects for balance transfer
        if positive_balances:
            action_block.add_chain_effect('BALANCE_TRANSFER', {
                'amount': total_resources,
                'positive_balances': positive_balances,
                'transferred_to_chain': True
            })
        
        # Add chain effects for track preservation
        if deleted_track_ids:
            action_block.add_chain_effect('TRACKS_TOMBSTONED', {
                'track_count': len(deleted_track_ids),
                'track_ids': deleted_track_ids,
                'tracks_preserved': True,
                'ids_reserved': True
            })
        
        return action_block
    
    @classmethod
    def create_upload_track_block(cls, user_id, track_id, track_title, cost_breakdown, 
                                 resource_deltas, effects, confirmation_data=None):
        """
        Factory method specifically for track upload economic events.
        
        Args:
            user_id: User uploading the track
            track_id: ID of the uploaded track
            track_title: Title of the uploaded track
            cost_breakdown: Dictionary with costs (pia_paid, tia_paid, fuel_consumed, etc.)
            resource_deltas: Dictionary with resource changes (signed values)
            effects: Dictionary with effects (track_minted, chain_entry_created, etc.)
            confirmation_data: Optional confirmation data
        """
        payload = {
            'track_id': track_id,
            'track_title': track_title,
            'cost_breakdown': cost_breakdown,
            'resource_deltas': resource_deltas,
            'effects': effects,
            'upload_type': 'track_mint',
            'economic_event': True,
            'total_cost': sum(float(v) for v in cost_breakdown.values() if isinstance(v, (int, float))),
            'total_effects': len([k for k, v in effects.items() if v])
        }
        
        action_block = cls.create_action_block(
            action_type=cls.UPLOAD_TRACK,
            actor_user_id=user_id,
            payload=payload,
            confirmation_data=confirmation_data
        )
        
        # Add chain effects for resource consumption
        if resource_deltas:
            action_block.add_chain_effect('RESOURCE_CONSUMPTION', {
                'user_id': user_id,
                'resource_deltas': resource_deltas,
                'total_consumed': sum(abs(v) for k, v in resource_deltas.items() if v < 0),
                'total_produced': sum(v for k, v in resource_deltas.items() if v > 0)
            })
        
        # Add chain effects for track creation
        if effects:
            action_block.add_chain_effect('TRACK_MINTED', {
                'track_id': track_id,
                'track_title': track_title,
                'effects': effects,
                'minted_by': user_id,
                'permanent': True
            })
        
        # Add economic event effect
        action_block.add_chain_effect('ECONOMIC_EVENT', {
            'event_type': 'track_upload',
            'cost_breakdown': cost_breakdown,
            'resource_conservation': True,
            'delta_ledger_balanced': True
        })
        
        return action_block
    
    @classmethod
    def create_freebie_transfer_block(cls, user_id, freebie_transfers):
        """
        Factory method specifically for freebie transfer actions.
        
        Args:
            user_id: User transferring the freebies
            freebie_transfers: Dictionary with transfer details
                {
                    'pinteractions': amount_transferred,
                    'tinteractions': amount_transferred,
                    'fuel': amount_transferred,
                    'gas': amount_transferred,
                    'mccc': amount_transferred
                }
        """
        payload = {
            'freebie_transfers': freebie_transfers,
            'total_transferred': sum(freebie_transfers.values()) if freebie_transfers else 0,
            'transfer_type': 'freebie_to_balance',
            'economic_event': True
        }
        
        action_block = cls.create_action_block(
            action_type=cls.FREEBIE_TRANSFER,
            actor_user_id=user_id,
            payload=payload
        )
        
        # Add chain effects for freebie transfer
        action_block.add_chain_effect('FREEBIE_TRANSFER', {
            'user_id': user_id,
            'transfers': freebie_transfers,
            'total_transferred': sum(freebie_transfers.values()) if freebie_transfers else 0,
            'permanent': True
        })
        
        # Add economic event effect
        action_block.add_chain_effect('ECONOMIC_EVENT', {
            'event_type': 'freebie_transfer',
            'resource_transfers': freebie_transfers,
            'delta_ledger_balanced': True
        })
        
        return action_block
    
    @classmethod
    def create_membership_upgrade_block(cls, user_id, old_tier, new_tier, resource_costs):
        """
        Factory method specifically for membership upgrade actions.
        
        Args:
            user_id: User upgrading membership
            old_tier: Previous tier name
            new_tier: New tier name after upgrade
            resource_costs: Dictionary with resources spent for upgrade
                {
                    'mccc': amount_spent,
                    'fuel': amount_spent,
                    'gas': amount_spent,
                    'money': amount_spent
                }
        """
        payload = {
            'old_tier': old_tier,
            'new_tier': new_tier,
            'resource_costs': resource_costs,
            'total_cost': sum(resource_costs.values()) if resource_costs else 0,
            'upgrade_type': 'membership_tier_upgrade',
            'governance_event': True
        }
        
        action_block = cls.create_action_block(
            action_type=cls.MEMBERSHIP_UPGRADE,
            actor_user_id=user_id,
            payload=payload,
            confirmation_data=f"upgrade_{old_tier}_to_{new_tier}"
        )
        
        # Add chain effects for membership upgrade
        action_block.add_chain_effect('MEMBERSHIP_UPGRADE', {
            'user_id': user_id,
            'old_tier': old_tier,
            'new_tier': new_tier,
            'resource_costs': resource_costs,
            'total_cost': sum(resource_costs.values()) if resource_costs else 0,
            'permanent': True
        })
        
        # Add governance event effect
        action_block.add_chain_effect('GOVERNANCE_EVENT', {
            'event_type': 'membership_upgrade',
            'tier_change': f"{old_tier} -> {new_tier}",
            'resource_spent': resource_costs,
            'delta_ledger_balanced': True
        })
        
        return action_block
    
    @classmethod
    def create_cancel_trading_offer_block(cls, user_id, offer_id, offer_details, 
                                         refund_amounts, fee_burned, confirmation_text=None):
        """
        Factory method specifically for trading offer cancellation actions.
        
        Args:
            user_id: User cancelling the offer
            offer_id: ID of the cancelled offer
            offer_details: Dictionary with offer information (resource_from, amount_from, etc.)
            refund_amounts: Dictionary with amounts refunded to user
            fee_burned: Dictionary with amounts burned as fees
            confirmation_text: Optional confirmation text for verification
        """
        print(f"🔍 create_cancel_trading_offer_block called with:")
        print(f"   user_id: {user_id}")
        print(f"   offer_id: {offer_id}")
        print(f"   offer_details: {offer_details}")
        print(f"   refund_amounts: {refund_amounts}")
        print(f"   fee_burned: {fee_burned}")
        print(f"   confirmation_text: {confirmation_text}")
        
        # Handle None values to prevent "argument of type 'NoneType' is not iterable"
        safe_refund_amounts = refund_amounts or {}
        safe_fee_burned = fee_burned or {}
        
        print(f"🔍 Safe values:")
        print(f"   safe_refund_amounts: {safe_refund_amounts}")
        print(f"   safe_fee_burned: {safe_fee_burned}")
        
        payload = {
            'offer_id': offer_id,
            'offer_details': offer_details,
            'refund_amounts': safe_refund_amounts,
            'fee_burned': safe_fee_burned,
            'cancellation_reason': 'user_initiated',
            'total_refunded': sum(safe_refund_amounts.values()) if safe_refund_amounts else 0,
            'total_fees_burned': sum(safe_fee_burned.values()) if safe_fee_burned else 0
        }
        
        print(f"🔍 About to call create_action_block...")
        action_block = cls.create_action_block(
            action_type=cls.CANCEL_TRADING_OFFER,
            actor_user_id=user_id,
            payload=payload,
            confirmation_data=confirmation_text or f"cancel_offer_{offer_id}"
        )
        print(f"🔍 ActionBlock created: {action_block}")
        
        # Add chain effects for refunds
        if safe_refund_amounts:
            print(f"🔍 Adding TOKENS_REFUNDED effect...")
            action_block.add_chain_effect('TOKENS_REFUNDED', {
                'user_id': user_id,
                'refund_amounts': safe_refund_amounts,
                'total_refunded': sum(safe_refund_amounts.values())
            })
        
        # Add chain effects for fee burning
        if safe_fee_burned:
            print(f"🔍 Adding FEES_BURNED effect...")
            action_block.add_chain_effect('FEES_BURNED', {
                'burned_to_chain': True,
                'fee_amounts': safe_fee_burned,
                'total_burned': sum(safe_fee_burned.values())
            })
        
        # Add offer cancellation effect
        action_block.add_chain_effect('OFFER_CANCELLED', {
            'offer_id': offer_id,
            'status': 'cancelled',
            'irreversible': True
        })
        
        print(f"✅ create_cancel_trading_offer_block completed successfully")
        return action_block
    
    @classmethod
    def create_session_terminate_block(cls, user_id, session_data=None, reason=None):
        """
        Factory method for session termination actions.
        """
        payload = {
            'session_data': session_data or {},
            'termination_reason': reason or 'user_logout'
        }
        
        action_block = cls.create_action_block(
            action_type=cls.SESSION_TERMINATE,
            actor_user_id=user_id,
            payload=payload
        )
        
        action_block.add_chain_effect('SESSION_CLEARED', {
            'user_id': user_id,
            'all_sessions_terminated': True,
            'timestamp': datetime.now(timezone.utc).isoformat()
        })
        
        return action_block
    
    @classmethod
    def create_accept_tos_block(cls, user_id, tos_version, previous_version=None):
        """
        Factory method for Terms of Service acceptance actions.
        """
        payload = {
            'tos_version': tos_version,
            'previous_tos_version': previous_version,
            'acceptance_timestamp': datetime.now(timezone.utc).isoformat()
        }
        
        action_block = cls.create_action_block(
            action_type=cls.ACCEPT_TOS_CHANGE,
            actor_user_id=user_id,
            payload=payload,
            confirmation_data=f"accept_tos_{tos_version}"
        )
        
        action_block.add_chain_effect('TOS_ACCEPTED', {
            'user_id': user_id,
            'tos_version': tos_version,
            'legally_binding': True
        })
        
        return action_block
    
    @classmethod
    def create_burn_assets_block(cls, user_id, asset_type, amount, reason=None):
        """
        Factory method for voluntary asset burning actions.
        """
        payload = {
            'asset_type': asset_type,
            'amount': float(amount),
            'burn_reason': reason or 'voluntary_burn',
            'irreversible': True
        }
        
        action_block = cls.create_action_block(
            action_type=cls.BURN_ASSETS,
            actor_user_id=user_id,
            payload=payload,
            confirmation_data=f"burn_{asset_type}_{amount}"
        )
        
        action_block.add_chain_effect('ASSETS_BURNED', {
            'asset_type': asset_type,
            'amount': amount,
            'removed_from_supply': True
        })
        
        return action_block
    
    @classmethod
    def _get_client_ip(cls):
        """Get client IP address from request context."""
        if not request:
            return 'unknown'
        
        # Check for forwarded IP first (behind proxy/load balancer)
        forwarded_ip = request.environ.get('HTTP_X_FORWARDED_FOR')
        if forwarded_ip:
            return forwarded_ip.split(',')[0].strip()
        
        # Fall back to direct connection IP
        return request.environ.get('REMOTE_ADDR', 'unknown')
    
    @classmethod
    def _get_user_agent(cls):
        """Get user agent string from request context."""
        if not request:
            return 'unknown'
        
        return request.headers.get('User-Agent', 'unknown')
    
    @classmethod
    def commit_action_block(cls, action_block):
        """
        Commit ActionBlock to database with proper error handling
        and align with pentapool for blockchain integration.
        
        Args:
            action_block: ActionBlock instance to commit
            
        Returns:
            tuple: (success: bool, action_block: ActionBlock or None, error: str or None)
        """
        try:
            # Recompute hash before commit to ensure it includes all chain_effects
            action_block.block_hash = action_block._generate_block_hash()
            
            db.session.add(action_block)
            db.session.flush()  # Get ID without committing
            db.session.commit()
            
            # 🔵 Align with pentapool - add action block to blockchain's pentapool
            from flask import current_app
            blockchain = getattr(current_app, "blockchain", None)
            if blockchain and hasattr(blockchain, "pentapool"):
                blockchain.pentapool.setdefault("actions", [])
                blockchain.pentapool["actions"].append({
                    "type": "action_block",
                    "action_type": action_block.action_type,
                    "action_id": action_block.id,
                    "actor_user_id": action_block.actor_user_id,
                    "target_user_id": action_block.target_user_id,
                    "payload": action_block.payload_json,
                    "created_at": action_block.created_at.isoformat() if action_block.created_at else None,
                    "confirmation_hash": action_block.confirmation_hash,
                    "block_hash": action_block.block_hash,
                    "prev_hash": action_block.prev_hash,
                    "block_number": action_block.block_number
                })
            
            return True, action_block, None
            
        except Exception as e:
            db.session.rollback()
            error_msg = f"Failed to commit ActionBlock: {str(e)}"
            return False, None, error_msg


# Convenience functions for common actions
def create_account_deletion(user, confirmation_text, positive_balances, deleted_track_ids, total_resources):
    """Convenience function for account deletion."""
    return ActionBlockFactory.create_account_delete_block(
        user, confirmation_text, positive_balances, deleted_track_ids, total_resources
    )


def create_session_termination(user_id, session_data=None, reason=None):
    """Convenience function for session termination."""
    return ActionBlockFactory.create_session_terminate_block(user_id, session_data, reason)


def create_tos_acceptance(user_id, tos_version, previous_version=None):
    """Convenience function for TOS acceptance."""
    return ActionBlockFactory.create_accept_tos_block(user_id, tos_version, previous_version)


def create_asset_burning(user_id, asset_type, amount, reason=None):
    """Convenience function for asset burning."""
    return ActionBlockFactory.create_burn_assets_block(user_id, asset_type, amount, reason)


def create_trading_offer_cancellation(user_id, offer_id, offer_details, refund_amounts, fee_burned, confirmation_text=None):
    """Convenience function for trading offer cancellation."""
    return ActionBlockFactory.create_cancel_trading_offer_block(
        user_id, offer_id, offer_details, refund_amounts, fee_burned, confirmation_text
    )


def create_track_upload(user_id, track_id, track_title, cost_breakdown, resource_deltas, effects, confirmation_data=None):
    """Convenience function for track upload economic events."""
    return ActionBlockFactory.create_upload_track_block(
        user_id, track_id, track_title, cost_breakdown, resource_deltas, effects, confirmation_data
    )


def create_freebie_transfer(user_id, freebie_transfers):
    """Convenience function for freebie transfer actions."""
    return ActionBlockFactory.create_freebie_transfer_block(user_id, freebie_transfers)


def create_membership_upgrade(user_id, old_tier, new_tier, resource_costs):
    """Convenience function for membership upgrade actions."""
    return ActionBlockFactory.create_membership_upgrade_block(user_id, old_tier, new_tier, resource_costs)


def create_track_boost(user_id, track_id, boost_amount, cost_breakdown, resource_deltas):
    """Convenience function for track boost actions."""
    return ActionBlockFactory.create_action_block(
        action_type=ActionBlockFactory.BOOST_TRACK,
        actor_user_id=user_id,
        payload={
            'track_id': track_id,
            'boost_amount': boost_amount,
            'cost_breakdown': cost_breakdown,
            'resource_deltas': resource_deltas,
            'boost_type': 'economic_boost'
        }
    )


def create_itc_stake(user_id, stake_amount, lock_period, resource_deltas):
    """Convenience function for ITC staking."""
    return ActionBlockFactory.create_action_block(
        action_type=ActionBlockFactory.STAKE_ITC,
        actor_user_id=user_id,
        payload={
            'stake_amount': stake_amount,
            'lock_period': lock_period,
            'resource_deltas': resource_deltas,
            'staking_event': True
        }
    )
