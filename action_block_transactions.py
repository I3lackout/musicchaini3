"""
ActionBlock Transaction Enrichment System

This module bridges the gap between ActionBlocks and the transaction system,
populating ActionBlocks with real transaction data and chain effects similar to pentablocks.

Key Features:
- Populates ActionBlocks with actual transaction data
- Creates detailed chain effects for economic events
- Bridges pentablock transaction patterns to ActionBlocks
- Provides real-time transaction enrichment
"""

from datetime import datetime, timezone
from decimal import Decimal
from collections import defaultdict
from blockchain_models import (
    ActionBlock, BlockchainTransaction, User, Track, TradeOffer, 
    PInteraction, TInteraction, Generation, Trade, ShopPurchase,
    MusicChain, db
)
from blockchain_transaction import BlockchainTransaction
import json
import uuid


def _format_tx_timestamp(dt):
    """Safely format timestamp to '%Y-%m-%d %H:%M:%S' without failing on naive or aware datetimes."""
    if isinstance(dt, datetime):
        return dt.strftime('%Y-%m-%d %H:%M:%S')
    if isinstance(dt, str):
        try:
            return datetime.fromisoformat(dt.replace('Z', '+00:00')).strftime('%Y-%m-%d %H:%M:%S')
        except Exception:
            return dt[:19].replace('T', ' ')
    return datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')


class ActionBlockTransactionEnricher:
    """
    Enriches ActionBlocks with real transaction data and chain effects
    similar to how pentablocks handle transactions.
    """
    
    # Value weights matching pentablock system
    VALUE_WEIGHTS = {
        'listenings': {
            'listener_reward': 0.00031,
            'artist_reward': 0.00013,
            'musicchain_fee': 0.000076,
        },
        'interactions': {
            'tia_value': 0.0035,
            'pia_value': 0.0017,
        },
        'generations': {
            'mccc_per_user': 0.00031,
            'pia_per_user': 0.00015,
            'tia_per_user': 0.00018,
            'fuel_per_user': 0.00019,
            'gas_per_user': 0.00016,
        },
        'trades': {
            'energy_per_trade_unit': 0.0066,
            'money_per_trade_unit': 0.0067,
        },
        'shop': {
            'mccc_per_purchase': 0.0081,
            'pia_per_purchase': 0.0052,
            'tia_per_purchase': 0.0057,
            'fuel_per_purchase': 0.0081,
            'gas_per_purchase': 0.0081,
        }
    }
    
    def __init__(self, action_block):
        self.action_block = action_block
        self.transactions = []
        self.chain_effects = []
        self.economic_impact = defaultdict(Decimal)
        
    def enrich_upload_track_action(self, track_data):
        """
        Enrich UPLOAD_TRACK ActionBlock with real transaction data
        """
        try:
            # Create the main track minting transaction
            track_mint_tx = BlockchainTransaction(
                from_user="0xMusicChainSystem",
                to_user=f"user:{self.action_block.actor_user_id}",
                track_id=track_data.get('track_id'),
                amount=0,  # Track minting doesn't have direct monetary value
                tx_type="track_mint",
                user_id=self.action_block.actor_user_id,
                data={
                    "track_id": track_data.get('track_id'),
                    "track_title": track_data.get('track_title'),
                    "track_type": track_data.get('track_type', 'song'),
                    "upload_timestamp": self.action_block.created_at.isoformat() if hasattr(self.action_block.created_at, 'isoformat') else str(self.action_block.created_at),
                    "block_number": self.action_block.block_number,
                    "action_block_hash": self.action_block.block_hash
                },
                timestamp=_format_tx_timestamp(self.action_block.created_at),
                tx_id=f"track_mint-{self.action_block.id}-{self.action_block.actor_user_id}-{uuid.uuid4().hex[:8]}"
            )
            self.transactions.append(track_mint_tx)
            
            # Add chain effect for track creation
            self.action_block.add_chain_effect('TRACK_MINTED', {
                'track_id': track_data.get('track_id'),
                'track_title': track_data.get('track_title'),
                'artist_id': self.action_block.actor_user_id,
                'timestamp': self.action_block.created_at.isoformat() if hasattr(self.action_block.created_at, 'isoformat') else str(self.action_block.created_at)
            })
            
            # Process economic transactions from payload
            payload = self.action_block.payload_json or {}
            cost_breakdown = payload.get('cost_breakdown', {})
            resource_deltas = payload.get('resource_deltas', {})
            
            # Create resource consumption transactions
            for resource, amount in resource_deltas.items():
                if amount < 0:  # Consumption
                    consumption_tx = BlockchainTransaction(
                        from_user=f"user:{self.action_block.actor_user_id}",
                        to_user="0xMusicChainTreasury",
                        track_id=track_data.get('track_id'),
                        amount=abs(amount),
                        tx_type=f"{resource}_consumption",
                        user_id=self.action_block.actor_user_id,
                        data={
                            "resource": resource,
                            "amount_consumed": abs(amount),
                            "purpose": "track_upload",
                            "track_id": track_data.get('track_id'),
                            "action_block_id": self.action_block.id
                        },
                        timestamp=_format_tx_timestamp(self.action_block.created_at),
                        tx_id=f"{resource}_consumption-{self.action_block.id}-{self.action_block.actor_user_id}-{uuid.uuid4().hex[:8]}"
                    )
                    self.transactions.append(consumption_tx)
                    
                    # Add chain effect for resource consumption
                    self.action_block.add_chain_effect('RESOURCE_CONSUMED', {
                        'resource': resource,
                        'amount': abs(amount),
                        'user_id': self.action_block.actor_user_id,
                        'purpose': 'track_upload'
                    })
            
            # Create reward/generation transactions for positive deltas
            for resource, amount in resource_deltas.items():
                if amount > 0:  # Generation/Reward
                    reward_tx = BlockchainTransaction(
                        from_user="0xMusicChainTreasury",
                        to_user=f"user:{self.action_block.actor_user_id}",
                        track_id=track_data.get('track_id'),
                        amount=amount,
                        tx_type=f"{resource}_reward",
                        user_id=self.action_block.actor_user_id,
                        data={
                            "resource": resource,
                            "amount_rewarded": amount,
                            "source": "track_upload_completion",
                            "track_id": track_data.get('track_id'),
                            "action_block_id": self.action_block.id
                        },
                        timestamp=_format_tx_timestamp(self.action_block.created_at),
                        tx_id=f"{resource}_reward-{self.action_block.id}-{self.action_block.actor_user_id}-{uuid.uuid4().hex[:8]}"
                    )
                    self.transactions.append(reward_tx)
                    
                    # Add chain effect for reward
                    self.action_block.add_chain_effect('RESOURCE_REWARDED', {
                        'resource': resource,
                        'amount': amount,
                        'user_id': self.action_block.actor_user_id,
                        'source': 'track_upload'
                    })
            
            # Add economic summary chain effect
            self.action_block.add_chain_effect('ECONOMIC_SUMMARY', {
                'total_cost': cost_breakdown.get('total_cost', 0),
                'resources_consumed': {k: abs(v) for k, v in resource_deltas.items() if v < 0},
                'resources_generated': {k: v for k, v in resource_deltas.items() if v > 0},
                'tier_applied': cost_breakdown.get('tier'),
                'transaction_count': len(self.transactions)
            })
            
            return True
            
        except Exception as e:
            print(f"❌ Error enriching upload track action: {e}")
            return False
    
    def enrich_cancel_trading_offer_action(self, offer_data):
        """
        Enrich CANCEL_TRADING_OFFER ActionBlock with real transaction data
        """
        try:
            payload = self.action_block.payload_json or {}
            refund_amounts = payload.get('refund_amounts', {})
            fee_burned = payload.get('fee_burned', {})
            
            # Create refund transactions
            for resource, amount in refund_amounts.items():
                refund_tx = BlockchainTransaction(
                    from_user="0xMusicChainTreasury",
                    to_user=f"user:{self.action_block.actor_user_id}",
                    amount=Decimal(str(amount)),
                    tx_type=f"{resource}_refund",
                    user_id=self.action_block.actor_user_id,
                    data={
                        "resource": resource,
                        "refund_amount": amount,
                        "source": "trading_offer_cancellation",
                        "offer_id": payload.get('offer_id'),
                        "action_block_id": self.action_block.id
                    },
                    timestamp=_format_tx_timestamp(self.action_block.created_at),
                    tx_id=f"{resource}_refund-{self.action_block.id}-{self.action_block.actor_user_id}-{uuid.uuid4().hex[:8]}"
                )
                self.transactions.append(refund_tx)
                
                # Add chain effect for refund
                self.action_block.add_chain_effect('TOKENS_REFUNDED', {
                    'resource': resource,
                    'amount': amount,
                    'user_id': self.action_block.actor_user_id,
                    'source': 'trading_cancellation'
                })
            
            # Create fee burn transactions
            for resource, amount in fee_burned.items():
                burn_tx = BlockchainTransaction(
                    from_user=f"user:{self.action_block.actor_user_id}",
                    to_user="0xMusicChainBurn",
                    amount=Decimal(str(amount)),
                    tx_type=f"{resource}_burn",
                    user_id=self.action_block.actor_user_id,
                    data={
                        "resource": resource,
                        "burn_amount": amount,
                        "source": "trading_offer_cancellation_fee",
                        "offer_id": payload.get('offer_id'),
                        "action_block_id": self.action_block.id
                    },
                    timestamp=_format_tx_timestamp(self.action_block.created_at),
                    tx_id=f"{resource}_burn-{self.action_block.id}-{self.action_block.actor_user_id}-{uuid.uuid4().hex[:8]}"
                )
                self.transactions.append(burn_tx)
                
                # Add chain effect for fee burn
                self.action_block.add_chain_effect('FEES_BURNED', {
                    'resource': resource,
                    'amount': amount,
                    'user_id': self.action_block.actor_user_id,
                    'source': 'trading_cancellation_fee'
                })
            
            # Add economic summary
            self.action_block.add_chain_effect('ECONOMIC_SUMMARY', {
                'total_refunded': sum(refund_amounts.values()),
                'total_fees_burned': sum(fee_burned.values()),
                'offer_id': payload.get('offer_id'),
                'transaction_count': len(self.transactions)
            })
            
            return True
            
        except Exception as e:
            print(f"❌ Error enriching cancel trading offer action: {e}")
            return False
    
    def enrich_account_delete_action(self, account_data):
        """
        Enrich ACCOUNT_DELETE ActionBlock with real transaction data
        """
        try:
            payload = self.action_block.payload_json or {}
            positive_balances = payload.get('balances', {})
            deleted_track_ids = payload.get('track_ids', [])
            total_resources = payload.get('total_resources_transferred', 0)
            
            # Create balance transfer transactions for positive balances
            for resource, amount in positive_balances.items():
                if amount > 0:  # Only transfer positive balances
                    transfer_tx = BlockchainTransaction(
                        from_user=f"user:{self.action_block.actor_user_id}",
                        to_user="0xMusicChainTreasury",
                        track_id=None,  # Account deletion doesn't involve a specific track
                        amount=Decimal(str(amount)),
                        tx_type=f"{resource}_transfer_on_delete",
                        user_id=self.action_block.actor_user_id,
                        data={
                            "resource": resource,
                            "transfer_amount": amount,
                            "source": "account_deletion",
                            "reason": "positive_balance_transfer",
                            "action_block_id": self.action_block.id
                        },
                        timestamp=_format_tx_timestamp(self.action_block.created_at),
                        tx_id=f"{resource}_transfer-{self.action_block.id}-{self.action_block.actor_user_id}-{uuid.uuid4().hex[:8]}"
                    )
                    self.transactions.append(transfer_tx)
                    
                    # Add chain effect for balance transfer
                    self.action_block.add_chain_effect('BALANCE_TRANSFERRED', {
                        'resource': resource,
                        'amount': amount,
                        'user_id': self.action_block.actor_user_id,
                        'transferred_to': 'MusicChainTreasury',
                        'reason': 'account_deletion'
                    })
            
            # Create track tombstone transactions for deleted tracks
            for track_id in deleted_track_ids:
                tombstone_tx = BlockchainTransaction(
                    from_user=f"user:{self.action_block.actor_user_id}",
                    to_user="0xMusicChainSystem",
                    track_id=track_id,  # This transaction is for a specific track
                    amount=0,  # Track tombstoning doesn't have monetary value
                    tx_type="track_tombstone_on_delete",
                    user_id=self.action_block.actor_user_id,
                    data={
                        "track_id": track_id,
                        "tombstone_reason": "account_deletion",
                        "preserved_in_blockchain": True,
                        "action_block_id": self.action_block.id
                    },
                    timestamp=_format_tx_timestamp(self.action_block.created_at),
                    tx_id=f"track_tombstone-{self.action_block.id}-{track_id}-{uuid.uuid4().hex[:8]}"
                )
                self.transactions.append(tombstone_tx)
                
                # Add chain effect for track preservation
                self.action_block.add_chain_effect('TRACK_PRESERVED', {
                    'track_id': track_id,
                    'preservation_status': 'tombstoned',
                    'reason': 'account_deletion',
                    'permanent': True
                })
            
            # Add account deletion summary chain effect
            self.action_block.add_chain_effect('ACCOUNT_DELETION_SUMMARY', {
                'user_id': self.action_block.actor_user_id,
                'username': payload.get('username', 'unknown'),
                'tracks_preserved': len(deleted_track_ids),
                'balances_transferred': total_resources,
                'positive_balances': positive_balances,
                'deletion_timestamp': self.action_block.created_at.isoformat(),
                'irreversible': True
            })
            
            return True
            
        except Exception as e:
            print(f"❌ Error enriching account delete action: {e}")
            return False
    
    def save_transactions(self, commit=True):
        try:
            for tx in self.transactions:
                db.session.add(tx)
            if commit:
                db.session.commit()
            print(f"✅ Saved {len(self.transactions)} transactions for ActionBlock {self.action_block.block_number}")
            return True
        except Exception as e:
            print(f"❌ Error saving transactions: {e}")
            if commit:
                db.session.rollback()
            return False
    
    def get_transaction_summary(self):
        """
        Get a summary of all transactions added to this ActionBlock
        """
        summary = {
            'total_transactions': len(self.transactions),
            'transaction_types': defaultdict(int),
            'total_value_flow': defaultdict(Decimal),
            'chain_effects_count': len(self.action_block.chain_effects_json.get('effects', [])) if self.action_block.chain_effects_json else 0
        }
        
        for tx in self.transactions:
            summary['transaction_types'][tx.tx_type] += 1
            summary['total_value_flow'][tx.to_user] += Decimal(str(tx.amount))
        
        return dict(summary)


def enrich_action_block_with_transactions(action_block, additional_data=None, commit=True):
    """
    Main function to enrich an ActionBlock with real transaction data
    
    Args:
        action_block: The ActionBlock to enrich
        additional_data: Additional data for enrichment (track data, offer data, etc.)
        commit: Whether to commit immediately or leave to caller's transaction
    
    Returns:
        bool: Success status
    """
    try:
        enricher = ActionBlockTransactionEnricher(action_block)
        
        # Route to appropriate enrichment method based on action type
        if action_block.action_type == 'UPLOAD_TRACK':
            success = enricher.enrich_upload_track_action(additional_data or {})
        elif action_block.action_type == 'CANCEL_TRADING_OFFER':
            success = enricher.enrich_cancel_trading_offer_action(additional_data or {})
        elif action_block.action_type == 'ACCOUNT_DELETE':
            success = enricher.enrich_account_delete_action(additional_data or {})
        else:
            # Generic enrichment for other action types
            enricher.action_block.add_chain_effect('ACTION_PROCESSED', {
                'action_type': action_block.action_type,
                'user_id': action_block.actor_user_id,
                'timestamp': action_block.created_at.isoformat() if hasattr(action_block.created_at, 'isoformat') else str(action_block.created_at)
            })
            success = True
        
        if success:
            # Save all transactions
            saved = enricher.save_transactions(commit=commit)
            if not saved:
                return False
            
            # Print summary
            summary = enricher.get_transaction_summary()
            print(f"🔵 ActionBlock {action_block.block_number} enriched:")
            print(f"   Transactions: {summary['total_transactions']}")
            print(f"   Chain Effects: {summary['chain_effects_count']}")
            print(f"   Types: {dict(summary['transaction_types'])}")
        
        return success
        
    except Exception as e:
        print(f"❌ Error enriching ActionBlock: {e}")
        return False
