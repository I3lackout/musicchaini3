# blockchain_utyls.py
import hashlib
import logging
from datetime import datetime
from blockchain_models import BlockModel as _BlockModel

def calculate_hash(block):
    """
    Generate SHA256 hash for a blockchain block.
    """
    block_string = (
        f"{block.index}|{block.previous_hash}|{block.timestamp.isoformat()}|"
        f"{block.nonce}|{block.transactions_hash or ''}"
    )
    return hashlib.sha256(block_string.encode()).hexdigest()


def get_last_real_block(block_index, session):
    """
    Return the last non-phantom block before the given index.
    session must be Flask-SQLAlchemy session.
    """
    return session.query(_BlockModel)\
                  .filter(
                      _BlockModel.index < block_index,
                      _BlockModel.is_phantom.is_(False)
                  )\
                  .order_by(_BlockModel.index.desc())\
                  .first()


def mark_as_phantom(block, session):
    """
    Mark a block as phantom and commit using Flask-SQLAlchemy session.
    """
    try:
        block.is_phantom = True
        session.add(block)
        session.commit()
        logging.warning(f"Block #{block.index} marked as phantom 👻")
    except Exception as e:
        session.rollback()
        logging.error(f"Failed to mark block #{block.index} as phantom: {e}")


def log_tx_alert(session, alert_type, block_index, block_hash, details):
    """
    Insert a TX alert into the database using Flask-SQLAlchemy session.
    """
    from blockchain_models import TxAlert  # import here to avoid circular
    try:
        alert = TxAlert(
            alert_type=alert_type,
            block_index=block_index,
            block_hash=block_hash,
            details=details,
            created_at=datetime.utcnow()
        )
        session.add(alert)
        session.commit()
        logging.info(f"TX alert logged: {alert_type} @ block {block_index}")
    except Exception as e:
        session.rollback()
        logging.error(f"Failed to log TX alert for block {block_index}: {e}")
