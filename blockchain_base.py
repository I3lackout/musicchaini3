# blockchain_base.py
import json
import hashlib
from decimal import Decimal
from datetime import datetime
import time
from collections import defaultdict
from extensions import db
from blockchain_models import MusicChain, TransactionModel, BlockModel as _BlockModel, BlockchainBlock, CampaignRating  # Use aliased BlockModel to avoid conflicts
from blockchain_transaction import BlockchainTransaction
from sqlalchemy.orm import selectinload

PENTABLOCK_THRESHOLDS = {
        "listenings": 1300,
        "interactions": 693,
        "generations": 1131,
        "trades": 313,
        "shop": 103,
    }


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
    system_address = "0"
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


class BlockchainBlock:
    def __init__(self, index, timestamp, transactions, previous_hash, proof, block_type=None, nonce=0, creator_id=None):
        self.index = index
        self.timestamp = timestamp
        self.transactions = transactions  # This should be a list of BlockchainTransaction objects
        self.previous_hash = previous_hash
        self.proof = proof
        self.block_type = block_type or "unknown"
        self.nonce = nonce
        self.creator_id = creator_id

    def to_dict(self):
        return {
            'index': self.index,
            'timestamp': self.timestamp.isoformat() if isinstance(self.timestamp, datetime) else self.timestamp,
            'transactions': self.transactions,  # ✅ Already a list of dicts
            'previous_hash': self.previous_hash,
            'proof': self.proof,
            'block_type': self.block_type,
            'nonce': self.nonce,
            'creator_id': self.creator_id
        }
    
    def save_to_db(self):
        latest_block = db.session.query(_BlockModel).order_by(_BlockModel.index.desc()).first()
        new_index = (latest_block.index + 1) if latest_block else 1

        block_model = _BlockModel(
            index=new_index,
            timestamp=self.timestamp,
            previous_hash=self.previous_hash,
            proof=self.proof,
            block_type=self.block_type,
            creator_id=self.creator_id,
            hash=self.hash,
            data=self.to_dict()
        )
        db.session.add(block_model)
        db.session.flush()

        for tx in self.transactions:
            tx_entry = TransactionModel(
                from_user=tx.get('from_user'),
                to_user=tx.get('to_user'),
                track_id=tx.get('track_id'),
                amount=tx.get('amount'),
                tx_type=tx.get('tx_type'),
                timestamp=datetime.fromisoformat(tx.get('timestamp')) if tx.get('timestamp') else None,
                tx_id=tx.get('tx_id'),
                data=json.dumps(tx.get('data')) if isinstance(tx.get('data'), dict) else tx.get('data'),
                user_id=tx.get('user_id'),
                block_id=block_model.id
            )
            db.session.add(tx_entry)

        db.session.commit()
        return block_model

    def compute_hash(self, block=None):
        """Return SHA256 hash of a block-like object."""
        target = block if block is not None else self
        if isinstance(target, BlockchainBlock):
            block_dict = target.to_dict()
        elif isinstance(target, dict):
            block_dict = target
        elif hasattr(target, "to_dict"):
            block_dict = target.to_dict()
        else:
            block_dict = {
                "index": getattr(target, "index", None),
                "timestamp": getattr(target, "timestamp", None),
                "transactions": getattr(target, "transactions", None),
                "previous_hash": getattr(target, "previous_hash", None),
                "proof": getattr(target, "proof", None),
                "block_type": getattr(target, "block_type", None),
                "nonce": getattr(target, "nonce", None),
                "creator_id": getattr(target, "creator_id", None),
            }
        block_string = json.dumps(block_dict, sort_keys=True, default=str).encode()
        return hashlib.sha256(block_string).hexdigest()

    def calculate_hash(self):
        block_string = json.dumps({
            'index': self.index,
            'timestamp': self.timestamp,
            'transactions': self.transactions,
            'previous_hash': self.previous_hash,
            'proof': self.proof,
            'block_type': self.block_type,
            'nonce': self.nonce,
            'creator_id': self.creator_id
        }, sort_keys=True, default=str)  # `default=str` ensures datetime etc. are stringified

        return hashlib.sha256(block_string.encode()).hexdigest()
    
    def convert_blockmodel_to_blockchainblock(self, block_model):
        return BlockchainBlock(
            index=block_model.index,
            transactions=[t.to_dict() for t in block_model.transactions],  # or a converter
            timestamp=block_model.timestamp,
            previous_hash=block_model.previous_hash,
            nonce=block_model.nonce,
            miner_address=block_model.miner_address,
            pentablock_type=block_model.pentablock_type,
            metadata=block_model.metadata or {},
        )
    
    def hash(self, block):
        if isinstance(block, BlockchainBlock):
            return block.calculate_hash()
        elif isinstance(block, _BlockModel):
            # Build a dict similar to BlockchainBlock's to hash
            block_dict = {
                'index': block.index,
                'timestamp': str(block.timestamp),
                'previous_hash': block.previous_hash,
                'nonce': block.nonce,
                'pentablock_data': block.pentablock_data,
                'miner_address': block.miner_address if hasattr(block, 'miner_address') else None
            }
            block_string = json.dumps(block_dict, sort_keys=True)
            return hashlib.sha256(block_string.encode()).hexdigest()
        else:
            raise TypeError("Unsupported block type for hashing")

    def calculate_hash(self):
        # Handle transactions: convert ORM objects or dicts to serializable dicts
        if hasattr(self, 'transactions_rel'):
            transactions_list = [
                {
                    "from_user": getattr(tx, "from_user", None),
                    "to_user": getattr(tx, "to_user", None),
                    "amount": getattr(tx, "amount", None),
                    "tx_type": getattr(tx, "tx_type", None),
                    "timestamp": str(getattr(tx, "timestamp", None)),
                    # Add more fields if needed
                }
                for tx in self.transactions_rel
            ]
        elif hasattr(self, 'transactions'):
            # fallback if transactions_rel not present
            transactions_list = self.transactions
        else:
            transactions_list = []

        # Safely handle metadata
        if isinstance(self.metadata, str):
            try:
                metadata_json = json.loads(self.metadata)
            except json.JSONDecodeError:
                metadata_json = {}
        elif isinstance(self.metadata, dict):
            metadata_json = self.metadata
        else:
            # If metadata is a SQLAlchemy MetaData or something else
            metadata_json = {}

        block_data = {
            "index": self.index,
            "timestamp": self.timestamp.isoformat() if isinstance(self.timestamp, datetime) else str(self.timestamp),
            "transactions": transactions_list,
            "previous_hash": self.previous_hash,
            "nonce": self.nonce,
            "block_type": self.block_type,
            "metadata": metadata_json,
            "miner_address": getattr(self, "miner_address", None),  # safe attribute access
            "sub_blocks": getattr(self, "sub_blocks", []),          # safe attribute access
        }

        # Serialize with sorted keys for consistent hashing
        block_string = json.dumps(block_data, sort_keys=True).encode()

        import hashlib
        return hashlib.sha256(block_string).hexdigest()

    def save_blockchain_block_to_db(blockchain_block: BlockchainBlock):
        # Convert BlockchainBlock to _BlockModel
        block_model = _BlockModel(
            index=blockchain_block.index,
            timestamp=blockchain_block.timestamp,
            data=json.dumps(blockchain_block.to_dict()),  # full JSON dict serialized for the db.Text column
            previous_hash=blockchain_block.previous_hash,
            proof=str(blockchain_block.proof),
            hash=blockchain_block.hash,
            nonce=blockchain_block.nonce,
            pentablock_type=blockchain_block.block_type,  # or use block_type if different
            block_type=blockchain_block.block_type,
            is_mined=True,
            is_pentablock=True,
            miner_address=getattr(blockchain_block, 'miner_address', None),  # if set on BlockchainBlock
            sub_blocks=json.dumps(getattr(blockchain_block, "sub_blocks", getattr(blockchain_block, "subblocks", []))),
            creator_id=blockchain_block.creator_id,
        )
        
        db.session.add(block_model)
        db.session.flush()  # flush to get block_model.id
        
        # Save transactions
        for tx in blockchain_block.transactions:
            tx_entry = TransactionModel(
                from_user=tx.get('from_user'),
                to_user=tx.get('to_user'),
                track_id=tx.get('track_id'),
                amount=tx.get('amount'),
                tx_type=tx.get('tx_type'),
                timestamp=datetime.fromisoformat(tx['timestamp']) if tx.get('timestamp') else None,
                tx_id=tx.get('tx_id'),
                data=json.dumps(tx.get('data')) if isinstance(tx.get('data'), dict) else tx.get('data'),
                user_id=tx.get('user_id'),
                block_id=block_model.id
            )
            db.session.add(tx_entry)
        
        db.session.commit()
        
        return block_model

    _BlockModel.calculate_hash = calculate_hash
    
class Blockchaini3:
    def __init__(self):
        self.chain = []
        self.difficulty = 4
        self.nodes = set()
        self.unconfirmed_transactions = []
        self.pending_transactions = []

        # Initialize pentapool BEFORE genesis
        self.pentapool = {
            'listenings': [],
            'interactions': [],
            'generations': [],
            'trades': [],
            'shop': [],
            'advertising': [],
            'live_sessions': [],
        }

        # DON'T query DB here! Just initialize empty chain
        # self.chain = []
    def load_chain_from_db(self):
        self.chain = []
        all_blocks = _BlockModel.query.order_by(_BlockModel.index.asc()).options(selectinload(_BlockModel.transactions_rel)).all()
        for block in all_blocks:
            self.chain.append(block)

    def maybe_award_genesis_rewards(self, db_session):
        system_user_id = 0
        burn_user_id = 0

        # Check if genesis reward transactions already exist
        existing_tx = db_session.query(TransactionModel).filter_by(tx_type='genesis_reward').first()
        if existing_tx:
            print("Genesis reward transactions already exist.")
            return

        # === Block 0: Genesis Block ===
        genesis_block = db_session.query(_BlockModel).filter_by(index=0).first()
        if not genesis_block:
            genesis_block = _BlockModel(
                index=0,
                timestamp=datetime.utcnow(),
                previous_hash="0",
                nonce=1,
                block_type="genesis"
            )
            db_session.add(genesis_block)
            db_session.commit()

        tx1 = TransactionModel(
            from_user=None,
            to_user=0,
            track_id=1,
            amount=31,
            tx_type="genesis_reward",
            user_id=0,
            data='{"note": "Genesis ITC reward for chain creation"}',
            tx_id="genesis_tx_1",
            block_id=genesis_block.id,
        )

        tx2 = TransactionModel(
            from_user=None,
            to_user=0,
            track_id=None,
            amount=213,
            tx_type="genesis_reward",
            user_id=0,
            data='{"note": "Genesis McCC reward"}',
            tx_id="genesis_tx_2",
            block_id=genesis_block.id,
        )

        tx3 = TransactionModel(
            from_user=0,
            to_user=burn_user_id,
            track_id=None,
            amount=103,
            tx_type="genesis_cost",
            user_id=0,
            data='{"note": "Setup cost: FUEL"}',
            tx_id="genesis_tx_3",
            block_id=genesis_block.id,
        )

        tx4 = TransactionModel(
            from_user=0,
            to_user=burn_user_id,
            track_id=None,
            amount=301,
            tx_type="genesis_cost",
            user_id=0,
            data='{"note": "Setup cost: GAS"}',
            tx_id="genesis_tx_4",
            block_id=genesis_block.id,
        )

        db_session.add_all([tx1, tx2, tx3, tx4])
        db_session.commit()

        # === Block 1: Pentagenesis Block ===
        pentagenesis_block = db_session.query(_BlockModel).filter_by(index=1).first()
        if not pentagenesis_block:
            pentagenesis_block = _BlockModel(
                index=1,
                timestamp=datetime.utcnow(),
                previous_hash=genesis_block.hash,
                nonce=1,
                block_type="pentagenesis",
                parent_id=genesis_block.id,
            )
            db_session.add(pentagenesis_block)
            db_session.commit()

        tx5 = TransactionModel(
            from_user=None,
            to_user=0,
            track_id=None,
            amount=31,
            tx_type="penta_seed_fuel",
            user_id=0,
            data='{"note": "Pentablock seed: FUEL"}',
            tx_id="genesis_tx_5",
            block_id=pentagenesis_block.id,
        )

        tx6 = TransactionModel(
            from_user=None,
            to_user=0,
            track_id=None,
            amount=93,
            tx_type="penta_seed_gas",
            user_id=0,
            data='{"note": "Pentablock seed: GAS"}',
            tx_id="genesis_tx_6",
            block_id=pentagenesis_block.id,
        )

        tx7 = TransactionModel(
            from_user=None,
            to_user=0,
            track_id=None,
            amount=52,
            tx_type="penta_seed_mccc",
            user_id=0,
            data='{"note": "Pentablock seed: McCC"}',
            tx_id="genesis_tx_7",
            block_id=pentagenesis_block.id,
        )

        db_session.add_all([tx5, tx6, tx7])
        db_session.commit()
        Blockchaini3.create_block(transactions=[tx1, tx2, tx3, tx4])
        Blockchaini3.create_block(transactions=[tx5, tx6, tx7])

        print("✅ Genesis & Pentagenesis transactions committed.")


    def get_genesis_itc_block(self):  # ← Add self parameter
        return _BlockModel.query.filter_by(type="itc_genesis").first()

    def create_genesis_pentablock(db_session):
        existing = db_session.query(_BlockModel).filter_by(index=1).first()
        if existing:
            print("Genesis Pentablock already exists.")
            return existing
        
        prev_block = db_session.query(_BlockModel).filter_by(index=0).first()
        previous_hash = prev_block.hash if prev_block else "0"

        pentablock = _BlockModel(
            index=1,
            timestamp=datetime.utcnow(),
            previous_hash=previous_hash,
            proof=133,
            nonce=13,
            block_type="genesispentablock",
            creator_id=0,
            hash="",  # will compute after saving
        )
        db_session.add(pentablock)
        db_session.commit()

        # compute hash after commit and update
        pentablock.hash = compute_hash_function(pentablock)
        db_session.commit()
        return pentablock

    def create_genesis_itcblock(self, db_session):
        try:
            existing = db_session.query(_BlockModel).filter_by(index=2, type="GENESIS-ITC").first()
            if existing:
                print("Genesis ITC block already exists. Skipping creation.")
                return existing

            genesis_block = _BlockModel(
                index=2,
                timestamp=datetime.utcnow(),
                previous_hash='',
                proof=None,
                hash='',
                nonce=31,
                type="GENESIS-ITC",
                miner=0,
                is_pentablock=False,
                is_mined=False
            )

            genesis_block.hash = self.compute_block_hash(genesis_block)
            db_session.add(genesis_block)
            db_session.commit()
            print("✅ Genesis ITC block created.")
            return genesis_block

        except Exception as e:
            print(f"❌ Failed to create GENESIS-ITC block: {e}")
            db_session.rollback()  # Important to rollback after failure
            # Optionally raise or return None
            return None

    @staticmethod
    def compute_hash_from_data(block_data):
        """
        Generate a SHA-256 hash of the block data dictionary.
        """
        # Ensure consistent serialization
        block_string = json.dumps(block_data, sort_keys=True, default=str)
        return hashlib.sha256(block_string.encode()).hexdigest()

    def load_chain_from_db(self):
        # This runs inside app context only!
        existing_blocks = _BlockModel.query.order_by(_BlockModel.index.asc()).all()

        if not existing_blocks:
            genesis_block = self.create_block(nonce=13, previous_hash='0', is_genesis=True)
            genesis_block.save_to_db()
            db.session.commit()
            self.chain.append(genesis_block)
            print("Genesis Block created.")
        else:
            self.chain = existing_blocks  # Load existing chain from DB
            print("Existing chain loaded.")

        # Check for GenesisPentablock (index 1)
        genesis_pentablock = _BlockModel.query.filter_by(index=1, is_pentablock=True).first()
        if not genesis_pentablock:
            pentablock = self.create_pentablock(
                index=1,
                listenings={},
                interactions={},
                generations={},
                trades={},
                shop={},
                previous_hash="0",
                nonce=0,
                is_genesis=True
            )
            pentablock.save_to_db()
            db.session.commit()
            self.chain.append(pentablock)
            print("GenesisPentablock created.")
        else:
            print("GenesisPentablock already exists.")

    def hash(self, block):
        return block.calculate_hash()

    def create_block(self, proof, previous_hash, transactions=None, block_type="standard"):
        """
        Creates a new block and adds it to the chain.
        """
        block = {
            'index': len(self.chain) + 1,
            'timestamp': datetime.utcnow().isoformat(),
            'transactions': transactions or self.pending_transactions,
            'proof': proof,
            'previous_hash': previous_hash,
            'block_type': block_type
        }

        self.pending_transactions = []
        self.chain.append(block)
        return block

    @property
    def last_block(self):
        return self.chain[-1] if self.chain else None

    def compute_block_hash(self, block):
        if hasattr(block, "to_dict"):
            block_data = block.to_dict()
        elif isinstance(block, dict):
            block_data = block
        else:
            raise ValueError("Invalid block data type")

        # Remove internal SQLAlchemy attributes
        block_data.pop("_sa_instance_state", None)

        block_string = json.dumps(block_data, sort_keys=True, default=str).encode()
        return hashlib.sha256(block_string).hexdigest()

    def get_last_block(self):
        if not self.chain:
            return None
        return self.chain[-1]

    def proof_of_work(self, last_proof):
        proof = 0
        while not self.valid_proof(last_proof, proof):
            proof += 1
        return proof

    def print_blockchain_summary(self):
        print(f"📦 Chain Length: {len(self.chain)}")
        total_itc = sum(tx.amount for block in self.chain for tx in block.transactions if tx.tx_type == "reward")
        print(f"💰 Total ITC Generated: {total_itc}")
        print("🔗 Blockchain Contents:")
        for block in self.chain:
            print(f"  ▪️ Block #{block.index} | {len(block.transactions)} txs | Type: {block.block_type} | Hash: {block.hash}")


    @staticmethod
    def valid_proof(last_proof, proof, difficulty=4):
        guess = f'{last_proof}{proof}'.encode()
        guess_hash = hashlib.sha256(guess).hexdigest()
        return guess_hash[:difficulty] == "0" * difficulty

    def add_block(self, block):
        self.chain.append(block)

    def add_transaction(self, transaction):
        if isinstance(transaction, TransactionModel):
            self.pending_transactions.append(transaction)
        else:
            raise ValueError("Invalid transaction type")

    def add_to_pentapool(self, category, transaction):
        if category in self.pentapool:
            self.pentapool[category].append(transaction)
        else:
            raise ValueError("Invalid pentapool category")

    def reset_pentapool_category(self, category):
        if category in self.pentapool:
            self.pentapool[category] = []

    def reset_all_pentapool(self):
        for category in self.pentapool:
            self.pentapool[category] = []

    def to_dict(self):
        return {
            "chain": [block.to_dict() for block in self.chain],
            "pending_transactions": [tx.to_dict() for tx in self.pending_transactions],
            "pentapool": {
                k: [
                    tx.to_dict() if hasattr(tx, "to_dict") else tx
                    for tx in v
                ]
                for k, v in self.pentapool.items()
            }
        }

    def add_new_transaction(self, tx):
        self.add_transaction(tx)

    def try_auto_mine(self):
        print("⚙️ Auto-mining triggered.")
        # Debug pool status
        for category, txs in self.pentapool.items():
            print(f"📊 {category}: {len(txs)} pending")
        ...
    def create_and_mine_pentablock(
        self,
        listenings=None,
        interactions=None,
        generations=None,
        trades=None,
        shop=None,
        previous_hash=None,
        index=None,
        timestamp=None,
        nonce=0,
        miner_address=None,
        is_genesis=False,
        skip_db_save=False  # ✅ Add this at the end
    ):

        if not is_genesis and not any(self.pentapool.values()):
            print("⏭️ No pentapool activity; skipping empty pentablock.")
            return None

        all_rewards = []  # Final list of reward transactions
        now = datetime.utcnow().isoformat()

        reward_accumulator = defaultdict(lambda: defaultdict(float))  # user_id → reward_type → amount
        miner_user_id = miner_address if miner_address not in (None, "") else 0

        def safe_add_reward(target_user_id, token, amount):
            if target_user_id in (None, "", "null"):
                return
            try:
                numeric = float(amount)
            except (TypeError, ValueError):
                return
            if numeric == 0.0:
                return
            try:
                user_key = int(target_user_id)
            except (TypeError, ValueError):
                user_key = target_user_id
            reward_accumulator[user_key][token] += numeric

        # 1. Accumulate rewards
        for category, txs in self.pentapool.items():
            for tx in txs:
                if isinstance(tx, dict):
                    tx_user_id = tx.get("user_id")
                    tx_to_user = tx.get("to_user")
                    payload = tx
                else:
                    tx_user_id = getattr(tx, "user_id", None)
                    tx_to_user = getattr(tx, "to_user", None)
                    raw_data = getattr(tx, "data", None)
                    if isinstance(raw_data, dict):
                        payload = raw_data
                    elif isinstance(raw_data, str):
                        try:
                            payload = json.loads(raw_data)
                        except (TypeError, ValueError):
                            payload = {}
                    else:
                        payload = {}

                data = payload or {}

                # Calculate actual mccc/fuel/gas values for chunk tracking
                event_mccc = 0
                event_fuel = 0
                event_gas = 0

                if category == "listenings":
                    event_fuel = VALUE_WEIGHTS["listenings"]["listener_reward"]
                    if tx_to_user:
                        event_mccc += VALUE_WEIGHTS["listenings"]["artist_reward"]
                    if miner_user_id not in (None, "", "null"):
                        event_mccc += VALUE_WEIGHTS["listenings"]["musicchain_fee"]

                elif category == "generations":
                    event_mccc = VALUE_WEIGHTS["generations"]["mccc_per_user"]
                    event_fuel = VALUE_WEIGHTS["generations"]["fuel_per_user"]
                    event_gas = VALUE_WEIGHTS["generations"]["gas_per_user"]

                elif category == "shop":
                    event_mccc = VALUE_WEIGHTS["shop"]["mccc_per_purchase"]
                    event_fuel = VALUE_WEIGHTS["shop"]["fuel_per_purchase"]
                    event_gas = VALUE_WEIGHTS["shop"]["gas_per_purchase"]

                elif category == "advertising":
                    rewards = data.get("rewards", {})
                    event_mccc = rewards.get("mccc", 0)
                    event_fuel = rewards.get("fuel", 0)
                    event_gas = rewards.get("gas", 0)

                # Record chunk event for activists and artists with actual values
                chunk_event = {
                    "source_user": tx_user_id,
                    "recipient_user": tx_to_user,
                    "category": category,
                    "type": category,
                    "pentablock_type": category,
                    "mccc": event_mccc,
                    "fuel": event_fuel,
                    "gas": event_gas
                }
                from hybrid_bridge import record_ix3_chunk_from_event
                record_ix3_chunk_from_event(chunk_event)

                if category == "listenings":
                    safe_add_reward(tx_user_id, "fuel", VALUE_WEIGHTS["listenings"]["listener_reward"])
                    if tx_to_user:
                        safe_add_reward(tx_to_user, "mccc", VALUE_WEIGHTS["listenings"]["artist_reward"])
                    if miner_user_id not in (None, "", "null"):
                        safe_add_reward(miner_user_id, "mccc", VALUE_WEIGHTS["listenings"]["musicchain_fee"])

                elif category == "interactions":
                    interaction_type = data.get("interaction_type")
                    if interaction_type == "profile":
                        safe_add_reward(tx_user_id, "pia", VALUE_WEIGHTS["interactions"]["pia_value"])
                    elif interaction_type == "track":
                        safe_add_reward(tx_user_id, "tia", VALUE_WEIGHTS["interactions"]["tia_value"])

                elif category == "generations":
                    safe_add_reward(tx_user_id, "mccc", VALUE_WEIGHTS["generations"]["mccc_per_user"])
                    safe_add_reward(tx_user_id, "pia", VALUE_WEIGHTS["generations"]["pia_per_user"])
                    safe_add_reward(tx_user_id, "tia", VALUE_WEIGHTS["generations"]["tia_per_user"])
                    safe_add_reward(tx_user_id, "fuel", VALUE_WEIGHTS["generations"]["fuel_per_user"])
                    safe_add_reward(tx_user_id, "gas", VALUE_WEIGHTS["generations"]["gas_per_user"])

                elif category == "trades":
                    safe_add_reward(tx_user_id, "energy", VALUE_WEIGHTS["trades"]["energy_per_trade_unit"])
                    safe_add_reward(tx_user_id, "money", VALUE_WEIGHTS["trades"]["money_per_trade_unit"])

                elif category == "shop":
                    safe_add_reward(tx_user_id, "mccc", VALUE_WEIGHTS["shop"]["mccc_per_purchase"])
                    safe_add_reward(tx_user_id, "pia", VALUE_WEIGHTS["shop"]["pia_per_purchase"])
                    safe_add_reward(tx_user_id, "tia", VALUE_WEIGHTS["shop"]["tia_per_purchase"])
                    safe_add_reward(tx_user_id, "fuel", VALUE_WEIGHTS["shop"]["fuel_per_purchase"])
                    safe_add_reward(tx_user_id, "gas", VALUE_WEIGHTS["shop"]["gas_per_purchase"])

                elif category == "advertising":
                    rewards = data.get("rewards", {})
                    safe_add_reward(tx_user_id, "mccc", rewards.get("mccc"))
                    safe_add_reward(tx_user_id, "fuel", rewards.get("fuel"))
                    safe_add_reward(tx_user_id, "gas", rewards.get("gas"))
                    safe_add_reward(tx_user_id, "aia_points", payload.get("aia_points") or data.get("aia_points"))

                elif category == "live_sessions":
                    payload = tx if isinstance(tx, dict) else data
                    event_type = payload.get("type")
                    rewards = payload.get("rewards", {}) or {}
                    chain_owner_id = payload.get("chain_user_id", miner_user_id)

                    if event_type == "live_session_summary":
                        continue
                    if event_type == "live_session_create":
                        host_id = payload.get("host_id")
                        creator_rewards = rewards.get("creator", {}) or {}
                        chain_rewards = rewards.get("chain", {}) or {}

                        for token in ("mccc", "fuel", "gas"):
                            safe_add_reward(host_id, token, creator_rewards.get(token))
                            safe_add_reward(chain_owner_id, token, chain_rewards.get(token))
                    else:
                        viewer_id = payload.get("user_id", tx_user_id)
                        host_id = payload.get("host_id")

                        viewer_rewards = rewards.get("viewer", {}) or {}
                        host_rewards = rewards.get("host", {}) or {}
                        chain_rewards = rewards.get("chain", {}) or {}

                        for token in ("mccc", "fuel", "gas"):
                            safe_add_reward(viewer_id, token, viewer_rewards.get(token))
                            safe_add_reward(host_id, token, host_rewards.get(token))
                            safe_add_reward(chain_owner_id, token, chain_rewards.get(token))
                        safe_add_reward(viewer_id, "sia_points", payload.get("sia_points") or payload.get("points"))

        # 2. Create reward transactions
        for uid, rewards in reward_accumulator.items():
            for reward_type, amount in rewards.items():
                try:
                    target_user = int(uid)
                except (TypeError, ValueError):
                    target_user = uid

                tx = TransactionModel(
                    from_user="0",
                    to_user=target_user,
                    track_id=None,
                    amount=round(amount, 6),
                    tx_type=f"reward_{reward_type}",
                    user_id=target_user,
                    data={"source": "pentapool", "category": "pentablock"},
                    timestamp=now
                )
                all_rewards.append(tx)

        if not all_rewards and not is_genesis:
            print("⏭️ Pentapool produced no rewards; skipping empty pentablock.")
            return None

        # 2b. Print totals (optional debug)
        total_itc = defaultdict(float)
        for tx in all_rewards:
            reward_type = tx.tx_type.replace("reward_", "")
            total_itc[reward_type] += tx.amount

        print("💰 Total ITC distributed in this Pentablock:")
        for k, v in total_itc.items():
            print(f" - {k.upper()}: {v:.6f}")

        # 3. Create the Pentablock
        # Handle empty chain case (genesis block)
        if len(self.chain) == 0:
            previous_hash = "0"
            last_proof = 0
        else:
            previous_hash = self.hash(self.chain[-1])
            last_proof = self.last_block.proof if self.last_block else 0
        
        new_block = BlockchainBlock(
            index=len(self.chain),
            timestamp=now,
            transactions=all_rewards,
            previous_hash=previous_hash,
            proof=self.proof_of_work(last_proof),
            block_type="pentablock",
            nonce=13,
            creator_id=miner_address
        )
        new_block.hash = BlockchainBlock.compute_hash(new_block)
        self.chain.append(new_block)

        # 4. Reset pentapool
        self.reset_all_pentapool()

        print(f"✅ Pentablock mined at index {new_block.index} by {miner_address}")

        return new_block

    def should_mine(pentapool_activity_counts):
        """
        Determines if the pentapool is ready to mine a block.
        Also returns ITC bonus multiplier from overperformance.
        
        Returns:
            (should_mine: bool, itc_multiplier: float, block_readiness: dict)
        """
        readiness_percent = {}
        overperformance_score = Decimal("0.0")
        
        # Calculate completion percentages
        for block_type, threshold in PENTABLOCK_THRESHOLDS.items():
            current = Decimal(pentapool_activity_counts.get(block_type, 0))
            percent = current / Decimal(threshold)
            readiness_percent[block_type] = percent

        # Count how many blocks meet at least 100%
        fully_ready_blocks = [k for k, p in readiness_percent.items() if p >= 1]

        block_count = len(fully_ready_blocks)

        # Determine required percent based on how many blocks are ready
        if block_count < 3:
            return False, 0.0, readiness_percent  # Not enough blocks to mine

        required_percent = REQUIRED_COMPLETION_PERCENT.get(block_count)

        # Check if all involved blocks meet the raised threshold
        for block in fully_ready_blocks:
            if readiness_percent[block] < required_percent:
                return False, 0.0, readiness_percent  # At least one block under elevated threshold

        # Calculate overperformance ITC strength boost
        for block in fully_ready_blocks:
            extra = readiness_percent[block] - required_percent
            if extra > 0:
                # Add extra as logarithmic gain for ITC strength (soft cap)
                overperformance_score += extra  # Or a more complex function if desired

        # Optional: Cap or scale the bonus if needed
        itc_multiplier = float(1 + overperformance_score)  # E.g., 1.12 = +12% ITC strength

        return True, itc_multiplier, readiness_percent

    def calculate_category_value(self, category, txs):
        total_value = 0.0

        def payload_for(tx):
            if isinstance(tx, dict):
                return tx
            raw = getattr(tx, "data", None)
            if isinstance(raw, dict):
                return raw
            if isinstance(raw, str):
                try:
                    return json.loads(raw)
                except (TypeError, ValueError):
                    return {}
            return {}

        if category == "listenings":
            for tx in txs:
                total_value += (
                    VALUE_WEIGHTS["listenings"]["listener_reward"] +
                    VALUE_WEIGHTS["listenings"]["artist_reward"] +
                    VALUE_WEIGHTS["listenings"]["musicchain_fee"]
                )
        elif category == "interactions":
            for tx in txs:
                payload = payload_for(tx)
                interaction_type = payload.get("interaction_type")
                if interaction_type == "profile":
                    total_value += VALUE_WEIGHTS["interactions"]["pia_value"]
                elif interaction_type == "track":
                    total_value += VALUE_WEIGHTS["interactions"]["tia_value"]
        elif category == "generations":
            total_value += len(txs) * sum(VALUE_WEIGHTS["generations"].values())
        elif category == "trades":
            total_value += len(txs) * (
                VALUE_WEIGHTS["trades"]["energy_per_trade_unit"] +
                VALUE_WEIGHTS["trades"]["money_per_trade_unit"]
            )
        elif category == "shop":
            total_value += len(txs) * sum(VALUE_WEIGHTS["shop"].values())
        elif category == "advertising":
            for tx in txs:
                payload = payload_for(tx)
                rewards = payload.get("rewards", {}) or {}
                total_value += float(rewards.get("mccc") or 0.0)
                total_value += float(rewards.get("fuel") or 0.0)
                total_value += float(rewards.get("gas") or 0.0)
        elif category == "live_sessions":
            for tx in txs:
                payload = payload_for(tx)
                rewards = payload.get("rewards", {}) or {}
                for role in ("viewer", "host", "creator", "chain"):
                    role_rewards = rewards.get(role, {}) or {}
                    total_value += float(role_rewards.get("mccc") or 0.0)
                    total_value += float(role_rewards.get("fuel") or 0.0)
                    total_value += float(role_rewards.get("gas") or 0.0)

        return round(total_value, 6)

    def calculate_total_itc_value(self):
        category_values = {}
        total_itc = 0.0

        for category, txs in self.pentapool.items():
            value = self.calculate_category_value(category, txs)
            category_values[category] = value
            total_itc += value

        return round(total_itc, 6), category_values

    def distribute_rewards(self):
        total_itc, category_values = self.calculate_total_itc_value()
        
        if total_itc < 13.0:
            print(f"⛔ Not enough ITC value to mint (Current: {total_itc})")
            return None

    
    PENTABLOCK_THRESHOLDS = {
        "listenings": 1300,
        "interactions": 693,
        "generations": 1131,
        "trades": 313,
        "shop": 103,
    }


    def should_mine_with_itc(pentapool):
        thresholds_met = {}
        ratios = {}

        for key, threshold in PENTABLOCK_THRESHOLDS.items():
            count = len(pentapool.get(key, []))
            ratio = count / threshold
            thresholds_met[key] = ratio >= 1.0
            ratios[key] = ratio

        met_blocks = [k for k, v in thresholds_met.items() if v]
        num_met = len(met_blocks)

        # Determine the required ratio multiplier based on how many categories are met
        if num_met >= 5:
            required_ratio = 1.0  # 100%
        elif num_met == 4:
            required_ratio = 1.25  # 125%
        elif num_met == 3:
            required_ratio = 1.6666  # 166.66%
        else:
            return False, 0, {}, 0  # Not enough categories met to trigger mining

        # Check if all included ratios are above the required multiplier
        for k in met_blocks:
            if ratios[k] < required_ratio:
                return False, num_met, ratios, 0

        # Calculate the reward amplification (how much above the needed ratio per block)
        amplification_bonus = 0
        for k in met_blocks:
            extra_ratio = max(0, ratios[k] - required_ratio)
            amplification_bonus += extra_ratio

        return True, num_met, ratios, amplification_bonus


    def calculate_itc_generation_value(base_itc_value=1.0, amplification_bonus=0.0):
        """
        Calculates the ITC reward value for the mining round.
        Amplification bonus is the sum of extra percentages beyond the required ratio.
        """
        amplified_itc = base_itc_value * (1 + amplification_bonus)
        return round(amplified_itc, 6)


__all__ = [
    "Blockchaini3",
    "BlockchainBlock",
    "BlockchainTransaction",
    "initialize_genesis_blocks",  # ✅ add this
]
