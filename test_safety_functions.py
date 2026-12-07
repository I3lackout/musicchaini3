#!/usr/bin/env python3
"""
Comprehensive test suite for safety functions in app.py
Tests all the new safety mechanisms to prevent negative balances and orphaned records.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from critical_fixes import (
    safe_decimal, validate_balance_sufficient,
    deduct_user_balance_safely, add_musicchain_balance_safely
)
from app import (
    validate_blockmodel_relationships,
    create_transaction_safely, validate_pending_models
)
from blockchain_models import Advertiser, AdvertisingCampaign, AdvertisingView, CampaignRating, AIAExchange, CreatorsFastTrackContract, create_notification, notify_creator_watchers, ReservoirEvent, ActionBlock, Notification, TrackBlock, TrackSubBlock
import blockchain_models

# Use aliased blockchain_models._BlockModel to avoid conflicts
from decimal import Decimal, InvalidOperation
import unittest
from unittest.mock import Mock, patch

class TestSafetyFunctions(unittest.TestCase):
    """Test all safety functions for robustness and correctness."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.mock_user = Mock(spec=User)
        self.mock_musicchain = Mock(spec=MusicChain)
        self.mock_block = Mock(spec=blockchain_models._BlockModel)
        self.mock_transaction = Mock(spec=blockchain_models.TransactionModel)
    
    # Test safe_decimal
    def test_safe_decimal_valid_inputs(self):
        """Test safe_decimal with valid inputs."""
        self.assertEqual(safe_decimal("123.45"), Decimal("123.45"))
        self.assertEqual(safe_decimal(123.45), Decimal("123.45"))
        self.assertEqual(safe_decimal(Decimal("123.45")), Decimal("123.45"))
        self.assertEqual(safe_decimal(None), Decimal("0"))
        self.assertEqual(safe_decimal(""), Decimal("0"))
        self.assertEqual(safe_decimal("invalid"), Decimal("0"))
    
    def test_safe_decimal_edge_cases(self):
        """Test safe_decimal with edge cases."""
        # Very large numbers
        large_num = "999999999999999999.9999999999"
        self.assertEqual(safe_decimal(large_num), Decimal(large_num))
        
        # Scientific notation
        self.assertEqual(safe_decimal("1.23e-4"), Decimal("0.000123"))
        
        # Negative numbers
        self.assertEqual(safe_decimal("-123.45"), Decimal("-123.45"))
    
    def test_safe_decimal_invalid_operations(self):
        """Test safe_decimal handles invalid operations gracefully."""
        # Test with objects that can't be converted
        self.assertEqual(safe_decimal(object()), Decimal("0"))
        self.assertEqual(safe_decimal([]), Decimal("0"))
    
    # Test validate_balance_sufficient
    def test_validate_balance_sufficient_valid(self):
        """Test balance validation with sufficient funds."""
        mock_user = Mock()
        mock_user.mccc_balance = 100.0
        
        is_valid, msg = validate_balance_sufficient(mock_user, 'mccc', 50.0)
        self.assertTrue(is_valid)
        self.assertEqual(msg, "Sufficient balance")
    
    def test_validate_balance_sufficient_insufficient(self):
        """Test balance validation with insufficient funds."""
        mock_user = Mock()
        mock_user.mccc_balance = 25.0
        
        is_valid, msg = validate_balance_sufficient(mock_user, 'mccc', 50.0)
        self.assertFalse(is_valid)
        self.assertIn("Insufficient", msg)
    
    def test_validate_balance_sufficient_invalid_amount(self):
        """Test balance validation with invalid amount."""
        mock_user = Mock()
        mock_user.mccc_balance = 100.0
        
        is_valid, msg = validate_balance_sufficient(mock_user, 'mccc', -10.0)
        self.assertFalse(is_valid)
        self.assertIn("must be positive", msg)
    
    # Test deduct_user_balance_safely
    def test_deduct_user_balance_safely_valid(self):
        """Test safe balance deduction with valid inputs."""
        mock_user = Mock()
        mock_user.mccc_balance = 100.0
        
        success, msg, old_bal, new_bal = deduct_user_balance_safely(mock_user, 'mccc', 25.0)
        
        self.assertTrue(success)
        self.assertEqual(old_bal, 100.0)
        self.assertEqual(new_bal, 75.0)
        self.assertEqual(mock_user.mccc_balance, 75.0)
    
    def test_deduct_user_balance_safely_insufficient(self):
        """Test safe balance deduction with insufficient funds."""
        mock_user = Mock()
        mock_user.mccc_balance = 25.0
        
        success, msg, old_bal, new_bal = deduct_user_balance_safely(mock_user, 'mccc', 50.0)
        
        self.assertFalse(success)
        self.assertIsNone(old_bal)
        self.assertIsNone(new_bal)
        self.assertIn("Insufficient", msg)
        self.assertEqual(mock_user.mccc_balance, 25.0)  # Unchanged
    
    def test_deduct_user_balance_safely_invalid_amount(self):
        """Test safe balance deduction with invalid amount."""
        mock_user = Mock()
        mock_user.mccc_balance = 100.0
        
        success, msg, old_bal, new_bal = deduct_user_balance_safely(mock_user, 'mccc', -10.0)
        
        self.assertFalse(success)
        self.assertIsNone(old_bal)
        self.assertIsNone(new_bal)
        self.assertIn("Invalid amount", msg)
    
    # Test validate_blockmodel_relationships
    def test_validate_blockmodel_relationships_valid(self):
        """Test validation with valid blockchain_models._BlockModel relationships."""
        # Mock a valid block
        self.mock_block.id = 1
        self.mock_block.hash = "valid_hash_123"
        self.mock_block.previous_hash = "prev_hash_456"
        
        is_valid, errors = validate_blockmodel_relationships(self.mock_block)
        self.assertTrue(is_valid)
        self.assertEqual(errors, [])
    
    def test_validate_blockmodel_relationships_invalid(self):
        """Test validation with invalid blockchain_models._BlockModel relationships."""
        # Mock an invalid block with None hash
        self.mock_block.id = 1
        self.mock_block.hash = None
        self.mock_block.previous_hash = "prev_hash_456"
        
        is_valid, errors = validate_blockmodel_relationships(self.mock_block)
        self.assertFalse(is_valid)
        self.assertIn("Block hash cannot be None", errors)
    
    def test_validate_transaction_relationships_valid(self):
        """Test validation with valid Transaction relationships."""
        # Mock a valid transaction
        self.mock_transaction.id = 1
        self.mock_transaction.tx_id = "valid_tx_123"
        self.mock_transaction.amount = 10.5
        self.mock_transaction.from_user = "user1"
        self.mock_transaction.to_user = "user2"
        self.mock_transaction.tx_type = "transfer"
        
        is_valid, errors = validate_blockmodel_relationships(self.mock_transaction)
        self.assertTrue(is_valid)
        self.assertEqual(errors, [])
    
    def test_validate_transaction_relationships_invalid(self):
        """Test validation with invalid Transaction relationships."""
        # Mock an invalid transaction
        self.mock_transaction.id = 1
        self.mock_transaction.tx_id = None  # Invalid
        self.mock_transaction.amount = -10.5  # Invalid negative amount
        self.mock_transaction.from_user = ""
        self.mock_transaction.to_user = "user2"
        self.mock_transaction.tx_type = "transfer"
        
        is_valid, errors = validate_blockmodel_relationships(self.mock_transaction)
        self.assertFalse(is_valid)
        self.assertTrue(any("Transaction ID cannot be None" in error for error in errors))
        self.assertTrue(any("Transaction amount cannot be negative" in error for error in errors))
    
    # Test create_transaction_safely
    @patch('app.blockchain_models.TransactionModel')
    @patch('app.db')
    def test_create_transaction_safely_valid(self, mock_db, mock_tx_model):
        """Test safe transaction creation with valid data."""
        # Mock successful transaction creation
        mock_tx = Mock()
        mock_tx.id = 1
        mock_tx.tx_id = "test_tx_123"
        mock_tx_model.return_value = mock_tx
        
        tx_data = {
            'from_user': 'user1',
            'to_user': 'user2',
            'amount': 10.5,
            'tx_type': 'transfer',
            'user_id': 1,
            'data': {'memo': 'test'}
        }
        
        success, msg, transaction = create_transaction_safely(tx_data, block_id=1)
        
        self.assertTrue(success)
        self.assertEqual(transaction, mock_tx)
        mock_db.session.add.assert_called_once_with(mock_tx)
    
    @patch('app.blockchain_models.TransactionModel')
    @patch('app.db')
    def test_create_transaction_safely_invalid_data(self, mock_db, mock_tx_model):
        """Test safe transaction creation with invalid data."""
        # Invalid data - negative amount
        tx_data = {
            'from_user': 'user1',
            'to_user': 'user2',
            'amount': -10.5,  # Invalid negative amount
            'tx_type': 'transfer',
            'user_id': 1,
            'data': {}
        }
        
        success, msg, transaction = create_transaction_safely(tx_data, block_id=1)
        
        self.assertFalse(success)
        self.assertIsNone(transaction)
        self.assertIn("Transaction amount cannot be negative", msg)
        mock_db.session.add.assert_not_called()
    
    # Test add_musicchain_balance_safely
    @patch('app.MusicChain')
    @patch('app.db')
    def test_add_musicchain_balance_safely_valid(self, mock_db, mock_musicchain_model):
        """Test safe MusicChain balance addition with valid data."""
        # Mock existing MusicChain with current balance
        mock_mc = Mock()
        mock_mc.musicchain_balance_mccc = 100.0
        mock_mc.musicchain_balance_fuel = 50.0
        mock_mc.musicchain_balance_gas = 25.0
        mock_mc.musicchain_balance_itc = 10.0
        mock_musicchain_model.query.first.return_value = mock_mc
        
        success, msg, old_bal, new_bal = add_musicchain_balance_safely('mccc', 25.5)
        
        self.assertTrue(success)
        self.assertEqual(old_bal, 100.0)
        self.assertEqual(new_bal, 125.5)
        self.assertEqual(mock_mc.musicchain_balance_mccc, 125.5)
    
    @patch('app.MusicChain')
    @patch('app.db')
    def test_add_musicchain_balance_safely_negative_amount(self, mock_db, mock_musicchain_model):
        """Test safe MusicChain balance addition rejects negative amounts."""
        mock_mc = Mock()
        mock_mc.musicchain_balance_mccc = 100.0
        mock_musicchain_model.query.first.return_value = mock_mc
        
        success, msg, old_bal, new_bal = add_musicchain_balance_safely('mccc', -25.5)
        
        self.assertFalse(success)
        self.assertIsNone(old_bal)
        self.assertIsNone(new_bal)
        self.assertIn("Amount cannot be negative", msg)
    
    @patch('app.MusicChain')
    @patch('app.db')
    def test_add_musicchain_balance_safely_invalid_resource(self, mock_db, mock_musicchain_model):
        """Test safe MusicChain balance addition with invalid resource."""
        mock_mc = Mock()
        mock_musicchain_model.query.first.return_value = mock_mc
        
        success, msg, old_bal, new_bal = add_musicchain_balance_safely('invalid_resource', 25.5)
        
        self.assertFalse(success)
        self.assertIsNone(old_bal)
        self.assertIsNone(new_bal)
        self.assertIn("Invalid resource", msg)
    
    @patch('app.MusicChain')
    @patch('app.db')
    def test_add_musicchain_balance_safely_no_musicchain(self, mock_db, mock_musicchain_model):
        """Test safe MusicChain balance addition when no MusicChain exists."""
        mock_musicchain_model.query.first.return_value = None
        
        success, msg, old_bal, new_bal = add_musicchain_balance_safely('mccc', 25.5)
        
        self.assertFalse(success)
        self.assertIsNone(old_bal)
        self.assertIsNone(new_bal)
        self.assertIn("No MusicChain record found", msg)
    
    # Test validate_pending_models
    @patch('app.validate_blockmodel_relationships')
    def test_validate_pending_models_with_blocks(self, mock_validate):
        """Test validate_pending_models checks blockchain_models._BlockModel relationships."""
        mock_validate.return_value = (True, [])
        
        mock_session = Mock()
        mock_block = Mock()
        mock_block.__class__.__name__ = 'blockchain_models._BlockModel'
        mock_transaction = Mock()
        mock_transaction.__class__.__name__ = 'blockchain_models.TransactionModel'
        
        mock_session.new.union.return_value = {mock_block, mock_transaction}
        
        # Should not raise exception
        validate_pending_models(mock_session)
        
        # Should call validate for both block and transaction
        self.assertEqual(mock_validate.call_count, 2)
    
    @patch('app.validate_blockmodel_relationships')
    def test_validate_pending_models_with_validation_error(self, mock_validate):
        """Test validate_pending_models raises exception on validation error."""
        mock_validate.return_value = (False, ["Test error"])
        
        mock_session = Mock()
        mock_block = Mock()
        mock_block.__class__.__name__ = 'blockchain_models._BlockModel'
        
        mock_session.new.union.return_value = {mock_block}
        
        with self.assertRaises(ValueError) as context:
            validate_pending_models(mock_session)
        
        self.assertIn("Model validation failed", str(context.exception))
    
    def test_validate_pending_models_negative_balances(self):
        """Test validate_pending_models detects negative balances."""
        mock_session = Mock()
        mock_user = Mock()
        mock_user.__class__.__name__ = 'User'
        mock_user.mccc_balance = -10.0  # Negative balance
        
        mock_session.new.union.return_value = {mock_user}
        
        with self.assertRaises(ValueError) as context:
            validate_pending_models(mock_session)
        
        self.assertIn("Negative balance detected", str(context.exception))
    
    def test_validate_pending_models_negative_musicchain_balances(self):
        """Test validate_pending_models detects negative MusicChain balances."""
        mock_session = Mock()
        mock_mc = Mock()
        mock_mc.__class__.__name__ = 'MusicChain'
        mock_mc.musicchain_balance_mccc = -10.0  # Negative balance
        
        mock_session.new.union.return_value = {mock_mc}
        
        with self.assertRaises(ValueError) as context:
            validate_pending_models(mock_session)
        
        self.assertIn("Negative MusicChain balance", str(context.exception))


class TestIntegrationScenarios(unittest.TestCase):
    """Integration tests for common scenarios."""
    
    def test_negative_balance_prevention_workflow(self):
        """Test complete workflow preventing negative balances."""
        # This would test a complete transaction workflow
        # ensuring no negative balances can occur
        pass
    
    def test_orphaned_record_prevention_workflow(self):
        """Test complete workflow preventing orphaned records."""
        # This would test block/transaction creation workflow
        # ensuring no orphaned records can occur
        pass


if __name__ == '__main__':
    print("Running safety function tests...")
    print("=" * 60)
    
    # Run tests with verbose output
    unittest.main(verbosity=2)
