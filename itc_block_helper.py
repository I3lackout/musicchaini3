from datetime import datetime
import json, hashlib
from blockchain_models import BlockModel as _BlockModel

def compute_hash(index, transactions, previous_hash, nonce=0, timestamp=None):
    block_string = json.dumps({
        "index": index,
        "transactions": transactions,
        "previous_hash": previous_hash,
        "nonce": nonce,
        "timestamp": str(timestamp) if timestamp else "",
    }, sort_keys=True).encode()
    return hashlib.sha256(block_string).hexdigest(), timestamp or datetime.utcnow()

def initialize_genesis_blocks(db_session):
    genesis_blocks = []

    # Block 0: Main genesis
    timestamp_0 = datetime.utcnow()
    block_0 = {
        "index": 0,
        "block_type": "genesis",
        "timestamp": timestamp_0,
        "transactions": [],
        "previous_hash": "0",
        "nonce": 1
    }
    hash_0, _ = compute_hash(block_0["index"], [], block_0["previous_hash"], block_0["nonce"], block_0["timestamp"])
    block_0["hash"] = hash_0
    genesis_blocks.append(block_0)

    # Block 1: Pentablock Genesis → link to block 0
    timestamp_1 = datetime.utcnow()
    block_1 = {
        "index": 1,
        "block_type": "pentablock_genesis",
        "timestamp": timestamp_1,
        "transactions": [],
        "previous_hash": hash_0,
        "nonce": 3,
    }
    hash_1, _ = compute_hash(block_1["index"], [], block_1["previous_hash"], block_1["nonce"], block_1["timestamp"])
    block_1["hash"] = hash_1
    genesis_blocks.append(block_1)

    # Block 2: ITC Genesis → link to block 1
    timestamp_2 = datetime.utcnow()
    block_2 = {
        "index": 2,
        "block_type": "itc_genesis",
        "timestamp": timestamp_2,
        "transactions": [],
        "previous_hash": hash_1,
        "nonce": 31,
    }
    hash_2, _ = compute_hash(block_2["index"], [], block_2["previous_hash"], block_2["nonce"], block_2["timestamp"])
    block_2["hash"] = hash_2
    genesis_blocks.append(block_2)

    # Save to DB
    for block_data in genesis_blocks:
        existing = db_session.query(_BlockModel).filter_by(index=block_data["index"]).first()
        if existing:
            print(f"Block {block_data['index']} already exists.")
            continue

        block = _BlockModel(
            index=block_data["index"],
            timestamp=block_data["timestamp"],
            previous_hash=block_data["previous_hash"],
            nonce=block_data["nonce"],
            transactions_rel=[],
            hash=block_data["hash"],
            block_type=block_data["block_type"],
        )
        db_session.add(block)
        print(f"✅ Genesis Block {block.index} ({block.block_type}) created.")

    db_session.commit()

__all__ = ["initialize_genesis_blocks"]