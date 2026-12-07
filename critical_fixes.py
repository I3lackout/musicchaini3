"""
CRITICAL FIXES FOR MUSICCHAIN APPLICATION
=========================================

These fixes address the most critical issues identified in the debug analysis.

PRIORITY 1: Resource Deduction Logic
PRIORITY 2: Transaction Handling  
PRIORITY 3: None Value Validation
PRIORITY 4: BlockModel ID Validation
"""

from decimal import Decimal, InvalidOperation
from datetime import datetime, timezone
from extensions import db
from blockchain_models import MusicChain, User

def safe_decimal(value, default=0.0):
    """Safely convert value to Decimal with fallback"""
    try:
        if value is None or value == "":
            return Decimal(str(default))
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return Decimal(str(default))

def validate_balance_sufficient(user, resource, amount):
    """Check if user has sufficient balance for operation"""
    if amount <= 0:
        return False, "Amount must be positive"
    
    balance_field = f"{resource}_balance"
    current_balance = safe_decimal(getattr(user, balance_field, 0))
    
    if current_balance < Decimal(str(amount)):
        return False, f"Insufficient {resource.upper()} balance"
    
    return True, "Sufficient balance"

def deduct_user_balance_safely(user, resource, amount):
    """
    Safely deduct from user balance with validation
    Returns (success, message, old_balance, new_balance)
    """
    try:
        # Validate amount
        amount = safe_decimal(amount)
        if amount <= 0:
            return False, "Invalid amount", None, None
        
        # Check sufficient balance
        sufficient, msg = validate_balance_sufficient(user, resource, float(amount))
        if not sufficient:
            return False, msg, None, None
        
        # Get current balance
        balance_field = f"{resource}_balance"
        old_balance = safe_decimal(getattr(user, balance_field, 0))
        
        # Calculate new balance
        new_balance = old_balance - amount
        
        # Prevent negative balance
        if new_balance < 0:
            return False, "Balance would become negative", old_balance, old_balance
        
        # Update balance
        setattr(user, balance_field, float(new_balance))
        
        return True, "Balance deducted successfully", float(old_balance), float(new_balance)
        
    except Exception as e:
        return False, f"Error deducting balance: {str(e)}", None, None

def add_musicchain_balance_safely(resource, amount):
    """
    Safely add to MusicChain balance with validation
    Returns (success, message, old_balance, new_balance)
    """
    try:
        # Validate amount
        amount = safe_decimal(amount)
        if amount <= 0:
            return False, "Invalid amount", None, None
        
        # Get MusicChain record
        musicchain = MusicChain.query.first()
        if not musicchain:
            musicchain = MusicChain(
                musicchain_balance_mccc=0.0,
                musicchain_balance_fuel=0.0,
                musicchain_balance_gas=0.0,
                musicchain_balance_itc=0.0,
            )
            db.session.add(musicchain)
            db.session.flush()
        
        # Validate field exists
        balance_field = f"musicchain_balance_{resource}"
        if not hasattr(musicchain, balance_field):
            return False, f"Invalid resource field: {balance_field}", None, None
        
        # Get current balance
        old_balance = safe_decimal(getattr(musicchain, balance_field, 0))
        
        # Calculate new balance
        new_balance = old_balance + amount
        
        # Update balance
        setattr(musicchain, balance_field, float(new_balance))
        
        return True, "Balance added successfully", float(old_balance), float(new_balance)
        
    except Exception as e:
        return False, f"Error adding balance: {str(e)}", None, None

def validate_transaction_data(tx_data):
    """
    Validate transaction data before processing
    Returns (is_valid, errors)
    """
    errors = []
    
    # Required fields
    required_fields = ['from_user', 'to_user', 'amount', 'tx_type']
    for field in required_fields:
        if field not in tx_data or tx_data[field] is None:
            errors.append(f"Missing required field: {field}")
    
    # Validate amount
    try:
        amount = Decimal(str(tx_data.get('amount', 0)))
        if amount < 0:
            errors.append("Transaction amount cannot be negative")
    except (InvalidOperation, ValueError):
        errors.append("Invalid transaction amount format")
    
    # Validate user IDs
    for user_field in ['from_user', 'to_user']:
        user_id = tx_data.get(user_field)
        if user_id is not None and user_id != 0:  # 0 might be system/burn user
            user = User.query.get(user_id)
            if not user:
                errors.append(f"Invalid {user_field}: User {user_id} not found")
    
    return len(errors) == 0, errors

def create_transaction_safely(tx_data, block_id=None):
    """
    Safely create transaction with validation
    Returns (success, message, transaction)
    """
    try:
        # Validate transaction data
        is_valid, errors = validate_transaction_data(tx_data)
        if not is_valid:
            return False, f"Validation failed: {', '.join(errors)}", None
        
        # Import here to avoid circular imports
        from blockchain_models import TransactionModel
        
        # Create transaction
        transaction = TransactionModel(
            from_user=tx_data['from_user'],
            to_user=tx_data['to_user'],
            track_id=tx_data.get('track_id'),
            amount=float(tx_data['amount']),
            tx_type=tx_data['tx_type'],
            user_id=tx_data.get('user_id'),
            block_id=block_id,
            data=json.dumps(tx_data.get('data', {})) if tx_data.get('data') else '{}',
            tx_id=f"{tx_data['tx_type']}_{datetime.utcnow().timestamp()}_{tx_data.get('to_user')}"
        )
        
        db.session.add(transaction)
        db.session.flush()  # Get ID without committing
        
        return True, "Transaction created successfully", transaction
        
    except Exception as e:
        db.session.rollback()
        return False, f"Error creating transaction: {str(e)}", None

def validate_blockmodel_relationships(model_instance):
    """
    Validate BlockModel relationships to prevent orphaned records
    Returns (is_valid, errors)
    """
    errors = []
    
    # Check if this is a block model
    if hasattr(model_instance, 'block_id') and model_instance.block_id:
        from blockchain_models import _BlockModel
        block = _BlockModel.query.get(model_instance.block_id)
        if not block:
            errors.append(f"Referenced block {model_instance.block_id} not found")
    
    # Check transactions if this is a block
    if hasattr(model_instance, 'transactions_rel'):
        for tx in model_instance.transactions_rel:
            if not tx.block_id or tx.block_id != model_instance.id:
                errors.append(f"Transaction {tx.id} has invalid block reference")
    
    return len(errors) == 0, errors

# USAGE EXAMPLES:
"""
# Safe balance deduction
success, msg, old_bal, new_bal = deduct_user_balance_safely(user, 'mccc', 10.5)
if not success:
    print(f"Deduction failed: {msg}")

# Safe transaction creation
success, msg, transaction = create_transaction_safely({
    'from_user': user.id,
    'to_user': recipient.id,
    'amount': 10.0,
    'tx_type': 'transfer'
})
if not success:
    print(f"Transaction failed: {msg}")
"""
