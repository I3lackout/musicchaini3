# Blockchain helper functions
# This file contains helper functions for blockchain operations

def safe_get_hash(block_obj, default="0"):
    """
    Safely get hash from a block object, handling both bound methods and properties.
    
    Args:
        block_obj: The block object (could be _BlockModel, BlockchainBlock, or dict)
        default: Default value if block is None or hash cannot be retrieved
        
    Returns:
        str: The hash value
    """
    if not block_obj:
        return default
    
    # First try to get the hash attribute
    hash_attr = getattr(block_obj, "hash", None)
    
    # If hash is None, try compute_hash method
    if hash_attr is None:
        compute_hash = getattr(block_obj, "compute_hash", None)
        if callable(compute_hash):
            try:
                return compute_hash()
            except (TypeError, AttributeError):
                pass
    
    # Handle case where hash is a method (bound or unbound)
    if callable(hash_attr):
        try:
            # Try calling without arguments first (for bound methods)
            return hash_attr()
        except TypeError:
            # If that fails, try calling with no args (for unbound methods)
            try:
                return hash_attr(block_obj)
            except TypeError:
                pass
    
    # If hash is a property or attribute, return it
    if hash_attr is not None:
        return hash_attr
    
    # If dict, try to get hash key
    if isinstance(block_obj, dict):
        return block_obj.get('hash', default)
    
    return default

def get_previous_hash_from_chain(blockchain, db_session):
    """
    Safely get the previous hash from the blockchain or database.
    Never defaults to "0" - always fetches the real hash.
    
    Args:
        blockchain: The in-memory blockchain object
        db_session: The database session for fallback
        
    Returns:
        str: The previous hash value (never "0" unless it's a genesis block)
        
    Raises:
        ValueError: If no blocks exist in either blockchain or database
    """
    # First try to get from in-memory blockchain
    try:
        last_block = blockchain.get_last_block()
        if last_block:
            if isinstance(last_block, dict):
                previous_hash = last_block.get('hash')
            else:
                previous_hash = safe_get_hash(last_block)
            
            if previous_hash and previous_hash != "0":
                return previous_hash
    except (IndexError, AttributeError):
        pass
    
    # Fall back to database - always fetch the real hash
    from blockchain_models import BlockModel as _BlockModel
    last_db_block = db_session.query(_BlockModel).order_by(_BlockModel.index.desc()).first()
    if last_db_block:
        return last_db_block.hash
    
    # If no blocks exist at all, this is an error (unless it's genesis block creation)
    raise ValueError("No blocks found in blockchain or database - cannot determine previous hash")


try:
    from sqlalchemy import event
    from blockchain_models import BlockModel as _BlockModel

    @event.listens_for(_BlockModel, "before_update")
    def prevent_genesis_update(mapper, connection, target):
        if target.index in (0, 1, 2):
            raise Exception("Genesis blocks cannot be modified.")
except Exception:
    pass