from blockchain_models import MusicChain, User, TransactionModel, BlockModel as _BlockModel
from blockchain_transaction import BlockchainTransaction
from datetime import datetime
import hashlib
import json
import time
from hashlib import sha256
from typing import List, Dict, Any, Optional, Union
from blockchain_base import Blockchaini3 as Blockchain
from extensions import db
from flask import current_app, has_app_context
from sqlalchemy.orm import scoped_session


class ChainBlock:
    """Wrap in-memory block dicts so they expose attribute + dict access."""

    def __init__(self, data: Dict[str, Any]):
        object.__setattr__(self, "_data", dict(data))

    def to_dict(self) -> Dict[str, Any]:
        return dict(self._data)

    def __getattr__(self, name: str) -> Any:
        data = object.__getattribute__(self, "_data")
        if name in data:
            return data[name]
        raise AttributeError(name)

    def __setattr__(self, name: str, value: Any) -> None:
        object.__getattribute__(self, "_data")[name] = value

    def __getitem__(self, key: str) -> Any:
        return object.__getattribute__(self, "_data")[key]

    def get(self, key: str, default: Any = None) -> Any:
        return object.__getattribute__(self, "_data").get(key, default)

    def items(self):
        return object.__getattribute__(self, "_data").items()


class TxBlockchain:
    @staticmethod
    def _block_to_dict(block: Any) -> Dict[str, Any]:
        if isinstance(block, dict):
            return block.copy()
        if isinstance(block, ChainBlock):
            return block.to_dict()
        if hasattr(block, "to_dict"):
            try:
                return block.to_dict()
            except Exception:
                pass
        attrs = {}
        for key in ("index", "timestamp", "transactions", "previous_hash", "proof", "nonce", "hash", "block_type"):
            if hasattr(block, key):
                attrs[key] = getattr(block, key)
        return attrs

    @staticmethod
    def _get_block_attr(block: Any, attr: str, default: Any = None) -> Any:
        if isinstance(block, dict):
            return block.get(attr, default)
        if isinstance(block, ChainBlock):
            return getattr(block, attr, default)
        return getattr(block, attr, default)

    def __init__(self, difficulty: int = 3, use_db: bool = True, db_session=None):
        """
        If use_db is True, attempt to load existing blocks from DB only when
        BlockModel is importable and a Flask app context is active.
        """
        self.chain: List[ChainBlock] = []
        # Handle legacy positional db_session argument when difficulty receives session
        if isinstance(difficulty, scoped_session):
            db_session = difficulty
            difficulty = 3
        self.db_session = db_session or db.session
        self.difficulty = difficulty

        # load from DB only when model is present, enabled and app context available
        if use_db and _BlockModel is not None and has_app_context():
            try:
                existing_blocks = _BlockModel.query.order_by(_BlockModel.index.asc()).all()
                if existing_blocks:
                    self.chain = [ChainBlock(self._block_to_dict(block)) for block in existing_blocks]
            except Exception:
                # any DB/app-context issue -> fallback to in-memory genesis
                pass

        if not self.chain:
            self.create_genesis_block()

    def create_genesis_blocks(self):
        """Safely create the three genesis blocks with transactions if they don't already exist."""
        from datetime import datetime

        # First, delete any existing genesis blocks to ensure clean slate
        print("[i3] Cleaning up existing genesis blocks...")
        existing_genesis = _BlockModel.query.filter(_BlockModel.index.in_([0, 1, 2])).all()
        if existing_genesis:
            print(f"[i3] Found {len(existing_genesis)} existing genesis blocks, deleting...")
            for block in existing_genesis:
                TransactionModel.query.filter_by(block_id=block.id).delete()
                self.db_session.delete(block)
            self.db_session.commit()
            print("[i3] Cleanup complete")

        def add_block(index, block_type, nonce=0, previous_hash="0", proof=100):
            # Force delete any block with this index
            block = self.db_session.query(_BlockModel).filter_by(index=index).first()
            if block:
                print(f"[i3] Found existing block at index {index} (type: {block.block_type}, id: {block.id}), deleting...")
                TransactionModel.query.filter_by(block_id=block.id).delete()
                self.db_session.delete(block)
                self.db_session.commit()
            
            # Create new block with explicit index
            block = _BlockModel(
                index=index,
                timestamp=datetime.utcnow(),
                previous_hash=previous_hash,
                proof=proof,
                block_type=block_type,
                nonce=nonce,
                hash=""
            )
            # Convert block to dict for hash computation
            block_dict = self._block_to_dict(block)
            block.hash = self.compute_hash(block_dict)  # compute hash before commit
            self.db_session.add(block)
            self.db_session.flush()  # flush to get the ID but don't commit yet
            
            # Verify the index was set correctly
            if block.index != index:
                print(f"[i3] WARNING: Block index is {block.index} but should be {index}, forcing update...")
                block.index = index
                self.db_session.flush()
            
            print(f"[i3] Created genesis block {index} ({block_type}) with database id {block.id}")
            self.db_session.commit()
            return block

        # ----------------- Block 0 -----------------
        genesis_block = add_block(0, "genesis", nonce=13)

        tx0 = [
            TransactionModel(tx_type="genesis_reward", amount=73.0, block_id=genesis_block.id, user_id=None, from_user=None, to_user=None),
            TransactionModel(tx_type="genesis_reward", amount=213.0, block_id=genesis_block.id, user_id=None, from_user=None, to_user=None),
            TransactionModel(tx_type="genesis_cost", amount=-103.0, block_id=genesis_block.id, user_id=None, from_user=None, to_user=None),
            TransactionModel(tx_type="genesis_cost", amount=-301.0, block_id=genesis_block.id, user_id=None, from_user=None, to_user=None)
        ]
        self.db_session.add_all(tx0)
        self.db_session.commit()

        # ----------------- Block 1 -----------------
        genesis_pentablock = add_block(1, "pentablock-genesis", nonce=0, previous_hash=genesis_block.hash)

        tx1 = [
            TransactionModel(tx_type="penta_seed_fuel", amount=31.0, block_id=genesis_pentablock.id, user_id=None, from_user=None, to_user=None),
            TransactionModel(tx_type="penta_seed_gas", amount=93.0, block_id=genesis_pentablock.id, user_id=None, from_user=None, to_user=None),
            TransactionModel(tx_type="penta_seed_mccc", amount=-52.0, block_id=genesis_pentablock.id, user_id=None, from_user=None, to_user=None)
        ]
        self.db_session.add_all(tx1)
        self.db_session.commit()

        # ----------------- Block 2 -----------------
        genesis_itcblock = add_block(2, "itc-genesis", nonce=31, previous_hash=genesis_pentablock.hash)

        remaining_itc = 73.0 - 42.0
        remaining_mccc = 213.0 - 52.0

        tx2 = [
            TransactionModel(tx_type="genesis_reward", amount=remaining_itc, block_id=genesis_itcblock.id, user_id=None, from_user=None, to_user=None),
            TransactionModel(tx_type="genesis_reward", amount=remaining_mccc, block_id=genesis_itcblock.id, user_id=None, from_user=None, to_user=None)
        ]
        self.db_session.add_all(tx2)
        self.db_session.commit()

        # Update MusicChain table with genesis balances
        print("[i3] Updating MusicChain table with genesis balances...")
        musicchain = MusicChain.query.filter_by(id=1).first()
        
        if not musicchain:
            musicchain = MusicChain(id=1)
            self.db_session.add(musicchain)
        
        # Calculate total balances from genesis transactions
        total_itc = 73.0 - 42.0  # Block 0 reward + Block 2 reward
        total_mccc = 213.0 - 52.0 + 161.0  # Block 0 reward - Block 1 cost + Block 2 reward
        total_fuel = 31.0  # Block 1 seed
        total_gas = 93.0  # Block 1 seed
        total_money = -103.0 - 301.0  # Block 0 costs
        
        musicchain.musicchain_balance_itc = total_itc
        musicchain.musicchain_balance_mccc = total_mccc
        musicchain.musicchain_balance_fuel = total_fuel
        musicchain.musicchain_balance_gas = total_gas
        musicchain.musicchain_balance_money = total_money
        musicchain.musicchain_generation_itc = total_itc
        musicchain.musicchain_generation_mccc = total_mccc
        musicchain.musicchain_generation_fuel = total_fuel
        musicchain.musicchain_generation_gas = total_gas
        
        self.db_session.commit()
        print(f"[i3] MusicChain updated: ITC={total_itc}, McCC={total_mccc}, Fuel={total_fuel}, Gas={total_gas}, Money={total_money}")

        print("[i3] All genesis blocks and transactions ensured in database.")
        return genesis_block, genesis_pentablock, genesis_itcblock

    def create_genesis_block(self) -> Dict[str, Any]:
        """
        Backwards-compatible single-genesis creator. Prefer the plural
        create_genesis_blocks if present, otherwise create an in-memory block.
        """
        # Delegate to plural creator if present and callable
        if hasattr(self, "create_genesis_blocks") and callable(getattr(self, "create_genesis_blocks")):
            try:
                res = self.create_genesis_blocks()
                if res:
                    # return first block object if create_genesis_blocks returned blocks
                    return res[0] if isinstance(res, (list, tuple)) else res
            except Exception:
                pass

        genesis = {
            "index": 0,
            "timestamp": time.time(),
            "transactions": [],
            "previous_hash": "0" * 64,
            "nonce": 0,
        }
        genesis["hash"] = self.compute_hash(genesis)
        genesis["proof"] = genesis["hash"]
        self.chain.append(ChainBlock(genesis))
        return genesis

    def compute_hash(self, block: Dict[str, Any]) -> str:
        """Deterministic SHA256 over block dict (excludes 'hash')."""
        block_copy = {k: block[k] for k in sorted(block) if k != "hash"}
        block_string = json.dumps(block_copy, sort_keys=True, separators=(",", ":"))
        return sha256(block_string.encode("utf-8")).hexdigest()

    def proof_of_work(
        self,
        block: Union[Dict[str, Any], int, str, None] = None,
        difficulty: Optional[int] = None,
    ) -> str:
        """Simple PoW: find nonce so hash starts with difficulty zeros."""
        if difficulty is None:
            difficulty = getattr(self, "difficulty", 1)
        prefix = "0" * difficulty

        if isinstance(block, dict) or hasattr(block, "get"):
            target = self._block_to_dict(block)
            nonce = int(target.get("nonce", 0))
            while True:
                target["nonce"] = nonce
                h = self.compute_hash(target)
                if h.startswith(prefix):
                    return h
                nonce += 1

        try:
            last_proof = int(block or 0)
        except (TypeError, ValueError):
            last_proof = 0

        nonce = 0
        while True:
            candidate = f"{last_proof}{nonce}".encode()
            h = sha256(candidate).hexdigest()
            if h.startswith(prefix):
                return h
            nonce += 1

    def add_block(self, block_input: Union[List[Dict[str, Any]], Dict[str, Any], Any] = None, previous_hash: Optional[str] = None) -> ChainBlock:
        """Append a new mined block (in-memory)."""
        last = self.get_last_block()
        last_index = self._get_block_attr(last, "index", 0)

        if isinstance(block_input, list):
            block_dict = {
                "index": last_index + 1,
                "timestamp": time.time(),
                "transactions": block_input,
                "previous_hash": previous_hash or self._get_block_attr(last, "hash", "0"),
                "nonce": 0,
            }
        else:
            block_dict = self._block_to_dict(block_input or {})
            block_dict.setdefault("transactions", getattr(block_input, "transactions", block_dict.get("transactions", [])))
            block_dict.setdefault("timestamp", getattr(block_input, "timestamp", time.time()))
            block_dict.setdefault("previous_hash", previous_hash or block_dict.get("previous_hash") or self._get_block_attr(last, "hash", "0"))
            block_dict.setdefault("nonce", block_dict.get("nonce", 0))
            block_dict.setdefault("index", last_index + 1)

        proof_hash = block_dict.get("hash") or self.proof_of_work(block_dict)
        block_dict["hash"] = proof_hash
        block_dict["proof"] = proof_hash

        chain_block = ChainBlock(block_dict)
        self.chain.append(chain_block)
        return chain_block

    def get_last_block(self) -> ChainBlock:
        return self.chain[-1]

    def is_valid_chain(self, chain: Optional[List[Dict[str, Any]]] = None) -> bool:
        chain = chain if chain is not None else self.chain
        difficulty = getattr(self, "difficulty", 1)
        prefix = "0" * difficulty
        for i in range(1, len(chain)):
            cur = chain[i]
            prev = chain[i - 1]
            if cur.get("previous_hash") != prev.get("hash"):
                return False
            if self.compute_hash(cur) != cur.get("hash"):
                return False
            if not cur.get("hash", "").startswith(prefix):
                return False
        return True

    def load_chain_from_db(self):
        # Example: query your blocks and set internal chain state
        from blockchain_models import BlockModel as _BlockModel
        blocks = _BlockModel.query.order_by(_BlockModel.index.asc()).all()
        self.chain = [ChainBlock(self._block_to_dict(block)) for block in blocks]
        print(f"Loaded {len(blocks)} blocks from DB")

    def create_pentablock(self, activity_type, transactions, user_contributions=None, miner_address="0x000000SYSTEMI3i"):
        # Create pentablock with correct structure
        new_block = self.create_block(
            transactions=transactions,
            activity_type=activity_type,
            miner_address=miner_address,
            user_contributions=user_contributions
        )
        new_block.is_pentablock = True
        db.session.commit()
        return new_block

    # legacy numeric PoW (kept but renamed to avoid clobbering the hash-based PoW)
    def proof_of_work_numeric(self, last_proof):
        proof = 0
        while not self.valid_proof_numeric(last_proof, proof):
            proof += 1
        return proof

    def valid_proof_numeric(self, last_proof, proof):
        guess = f'{last_proof}{proof}'.encode()
        guess_hash = hashlib.sha256(guess).hexdigest()
        return guess_hash[:4] == "0000"  # adjust difficulty as needed

    def get_total_itc_generated(self):
        # Define the relevant ITC-generating transaction types
        itc_tx_types = ['listenings', 'interactions', 'generations', 'trades', 'trades', 'shop']

        total = (
            db.session.query(TransactionModel)
            .filter(TransactionModel.tx_type.in_(itc_tx_types))
            .with_entities(db.func.sum(TransactionModel.amount))
            .scalar()
        )

        return float(total or 0.0)
    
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


def create_reward_transactions(valid_blocks):
    reward_txs = []
    system_address = "0x000000SYSTEMI3i"
    now = datetime.utcnow().isoformat()

    for category, txs in valid_blocks.items():
        if category == "listenings":
            for tx in txs:
                listener = tx.user_id
                artist = tx.to_user
                track_id = tx.track_id

                reward_txs.append(TransactionModel(
                    from_user=system_address,
                    to_user=listener,
                    track_id=track_id,
                    amount=VALUE_WEIGHTS["listenings"]["listener_reward"],
                    tx_type="reward",
                    user_id=listener,
                    data={"source": "listener_reward", "original_tx": tx.tx_id},
                    timestamp=now
                ))
                reward_txs.append(TransactionModel(
                    from_user=system_address,
                    to_user=artist,
                    track_id=track_id,
                    amount=VALUE_WEIGHTS["listenings"]["artist_reward"],
                    tx_type="reward",
                    user_id=artist,
                    data={"source": "artist_reward", "original_tx": tx.tx_id},
                    timestamp=now
                ))

        elif category == "interactions":
            for tx in txs:
                reward_amount = VALUE_WEIGHTS["interactions"].get(
                    "tia_value" if "track" in tx.tx_type else "pia_value", 0.001
                )
                reward_txs.append(TransactionModel(
                    from_user=system_address,
                    to_user=tx.user_id,
                    track_id=tx.track_id,
                    amount=reward_amount,
                    tx_type="reward",
                    user_id=tx.user_id,
                    data={"source": tx.tx_type, "original_tx": tx.tx_id},
                    timestamp=now
                ))

        elif category == "generations":
            for tx in txs:
                for reward_key, reward_value in VALUE_WEIGHTS["generations"].items():
                    reward_txs.append(TransactionModel(
                        from_user=system_address,
                        to_user=tx.user_id,
                        track_id=None,
                        amount=reward_value,
                        tx_type="reward",
                        user_id=tx.user_id,
                        data={"source": reward_key, "original_tx": tx.tx_id},
                        timestamp=now
                    ))

        elif category == "trades":
            for tx in txs:
                reward_amount = VALUE_WEIGHTS["trades"].get("energy_per_trade_unit", 0.0066)
                reward_txs.append(TransactionModel(
                    from_user=system_address,
                    to_user=tx.user_id,
                    track_id=None,
                    amount=reward_amount,
                    tx_type="reward",
                    user_id=tx.user_id,
                    data={"source": "trade_reward", "original_tx": tx.tx_id},
                    timestamp=now
                ))

        elif category == "shop":
            for tx in txs:
                for reward_key, reward_value in VALUE_WEIGHTS["shop"].items():
                    reward_txs.append(TransactionModel(
                        from_user=system_address,
                        to_user=tx.user_id,
                        track_id=None,
                        amount=reward_value,
                        tx_type="reward",
                        user_id=tx.user_id,
                        data={"source": reward_key, "original_tx": tx.tx_id},
                        timestamp=now
                    ))

    return reward_txs

def mine_tx_block_from_pentapool(tx_pool, block_type=None, creator_id=None):
    blockchain = Blockchain()
    last_proof = blockchain.last_block.proof
    proof = blockchain.proof_of_work(last_proof)

    # Create a new block with transactions from the pool
    block = blockchain.create_block(proof, blockchain.hash(blockchain.last_block), transactions=tx_pool)

    return block

    def persist_block(self, block: Dict[str, Any], block_type: str = "pentablock"):
        """
        Persist a block and its transactions to DB when running in a Flask app
        context and models are available. Rolls back on error.
        """
        if _BlockModel is None or TransactionModel is None or not has_app_context():
            return None

        try:
            # create _BlockModel with commonly expected fields (safe mapping)
            blk_kwargs = {}
            for key in ("index", "timestamp", "previous_hash", "nonce", "hash", "proof"):
                if key in block:
                    blk_kwargs[key] = block[key]
            blk_kwargs.setdefault("block_type", block_type)

            blk = _BlockModel(**blk_kwargs)
            db.session.add(blk)
            db.session.flush()  # ensure blk.id available for txs

            # persist transactions - try to create using tx dict, fall back to setting common attrs
            for tx in block.get("transactions", []):
                tx_obj = None
                try:
                    tx_obj = TransactionModel(**tx)
                except Exception:
                    tx_obj = TransactionModel()
                    # set common attributes if model exposes them
                    for k in ("tx_type", "amount", "from_user", "to_user", "track_id", "user_id", "timestamp", "data"):
                        if k in tx and hasattr(tx_obj, k):
                            setattr(tx_obj, k, tx[k])
                    # fallback: payload or data column if present
                    if hasattr(tx_obj, "payload"):
                        setattr(tx_obj, "payload", json.dumps(tx))
                    elif hasattr(tx_obj, "data") and not getattr(tx_obj, "data", None):
                        setattr(tx_obj, "data", json.dumps(tx))

                # attach block_id if possible
                if hasattr(tx_obj, "block_id"):
                    setattr(tx_obj, "block_id", blk.id)
                else:
                    try:
                        tx_obj.block_id = blk.id
                    except Exception:
                        pass

                db.session.add(tx_obj)

            db.session.commit()
            return blk

        except Exception:
            db.session.rollback()
            raise

    def store_pentablock(self, pentablock: Dict[str, Any], onchain: bool = False, block_type: str = "pentablock"):
        """
        Accept a pentablock (offchain representation) and store it.
        - If onchain==True, perform PoW and create a mined block (use add_block).
        - If onchain==False, store pentablock as-is (use its nonce/hash if provided).
        Returns the stored block dict (in-memory) and attempts DB persistence.
        """
        # Build block dict
        if onchain:
            # mine a proper onchain block (this runs PoW)
            block = self.add_block(pentablock.get("transactions", []), previous_hash=pentablock.get("previous_hash"))
        else:
            # create a block preserving given nonce/hash where possible
            last = self.get_last_block()
            index = int(last.get("index", 0)) + 1
            block = {
                "index": index,
                "timestamp": pentablock.get("timestamp", time.time()),
                "transactions": pentablock.get("transactions", []),
                "previous_hash": pentablock.get("previous_hash", last.get("hash")),
                "nonce": pentablock.get("nonce", 0),
            }
            # preserve provided hash if exists otherwise compute
            block["hash"] = pentablock.get("hash") or self.compute_hash(block)
            self.chain.append(block)

        # attempt to persist (best-effort)
        try:
            self.persist_block(block, block_type=block_type)
        except Exception:
            # do not crash the runtime if DB fails; surface/log later if you wire a logger
            pass

        return block

    def mine_pentapool(self, pentapool: List[Dict[str, Any]], miner_address: str = "0x000000SYSTEMI3i", max_txs: Optional[int] = None):
        """
        Take transactions from a pentapool (list), create a mined block and persist it.
        - max_txs: limit number of txs taken from pool (None -> use all)
        Returns the mined block dict.
        """
        if not pentapool:
            return None
        txs = pentapool[:max_txs] if max_txs else list(pentapool)
        # optional: attach miner reward txs here before mining
        block = self.add_block(txs)
        try:
            self.persist_block(block, block_type="pentablock")
        except Exception:
            pass
        return block
