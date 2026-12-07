# music_blockchain.py

import hashlib
import json
from datetime import datetime
from urllib.parse import urlparse
from time import time
from blockchain_models import Advertiser, AdvertisingCampaign, AdvertisingView, CampaignRating, AIAExchange, CreatorsFastTrackContract, create_notification, notify_creator_watchers, ReservoirEvent, ActionBlock, Notification, TrackBlock, TrackSubBlock
import blockchain_models
from itc_rewards import VALUE_WEIGHTS  
from extensions import db

def safe_serialize(tx):
    if hasattr(tx, "to_dict"):
        return tx.to_dict()
    if isinstance(tx, dict):
        return tx
    if isinstance(tx, str):
        try:
            return json.loads(tx)  # Deserialize it if it's a JSON string
        except json.JSONDecodeError:
            return {"raw": tx}
    return {"error": "Unserializable transaction"}

def try_auto_mine(self, miner_address=0):
    thresholds = {
        'listenings': 3,
        'interactions': 5,
        'generations': 1,
        'trades': 2,
        'shop': 2
    }

    for category, txs in self.pentapool.items():
        if len(txs) >= thresholds.get(category, float("inf")):
            print(f"[AUTO-MINE] Mining triggered for category: {category}")
            self.mine(miner_address=miner_address, category=category)
            break  # Only mine one block at a time

class BlockchainTransaction:
    def __init__(self, from_user, to_user, track_id, amount, tx_type, user_id, data, timestamp=None):
        self.from_user = from_user
        self.to_user = to_user
        self.track_id = track_id
        self.amount = amount
        self.tx_type = tx_type
        self.user_id = user_id
        self.data = data
        self.timestamp = timestamp or datetime.utcnow().isoformat()
        self.tx_id = self.compute_hash()  # needs compute_hash defined below

    def log_to_db(self):
        tx_model = blockchain_models.TransactionModel(
            from_user=self.from_user,
            to_user=self.to_user,
            track_id=self.track_id,
            amount=self.amount,
            tx_type=self.tx_type,
            user_id=self.user_id,
            data=self.data,
            timestamp=self.timestamp,
            tx_id=self.tx_id
        )
        db.session.add(tx_model)
        db.session.commit()

    def to_dict(self):
        return {
            "from_user": self.from_user,
            "to_user": self.to_user,
            "track_id": self.track_id,
            "amount": float(self.amount),
            "tx_type": self.tx_type,
            "user_id": self.user_id,
            "data": self.data,
            "timestamp": (
                self.timestamp.isoformat()
                if isinstance(self.timestamp, datetime)
                else datetime.fromtimestamp(self.timestamp).isoformat()
                if isinstance(self.timestamp, (int, float))
                else None
            )
        }
    
    def compute_hash(self):
        tx_dict = {
            "from_user": self.from_user,
            "to_user": self.to_user,
            "track_id": self.track_id,
            "amount": self.amount,
            "tx_type": self.tx_type,
            "user_id": self.user_id,
            "data": self.data,
            "timestamp": self.timestamp.isoformat() if isinstance(self.timestamp, datetime) else self.timestamp
        }
        tx_string = json.dumps(tx_dict, sort_keys=True)
        return hashlib.sha256(tx_string.encode()).hexdigest()

class BlockchainBlock:
    def __init__(self, index, timestamp, transactions, previous_hash, proof, block_type=None, nonce=0, creator_id=None):
        self.index        = index
        self.timestamp    = timestamp                     # keep as datetime (or int/float)
        self.transactions  = [tx.to_dict() if hasattr(tx, "to_dict") else tx for tx in transactions]
        self.previous_hash= previous_hash
        self.proof        = proof
        self.block_type   = block_type or "unknown"
        self.nonce        = nonce
        self.creator_id   = creator_id
        self.nodes        = set()
        self.smart_contracts = []
        self.pentapool    = {}
        self.hash         = self.compute_hash()

    def safe_serialize(self, value):
        if isinstance(value, datetime):
            return value.isoformat()
        return value

    def _serialize_timestamp(self):
        # Always get an ISO string, regardless of stored type
        if isinstance(self.timestamp, datetime):
            return self.timestamp.isoformat()
        if isinstance(self.timestamp, (int, float)):
            return datetime.fromtimestamp(self.timestamp).isoformat()
        # else assume it's already a string
        return str(self.timestamp)

    def safe_serialize(self, value):
        if isinstance(value, datetime):
            return value.isoformat()
        return value

    def _serialize_timestamp(self):
        if isinstance(self.timestamp, datetime):
            return self.timestamp.isoformat()
        elif isinstance(self.timestamp, (int, float)):
            return datetime.fromtimestamp(self.timestamp).isoformat()
        return str(self.timestamp)

    def compute_hash(self):
        block_data = {
            'index': self.index,
            'timestamp': self._serialize_timestamp(),
            'transactions': self.transactions,  # already dicts with from_user, to_user, etc.
            'previous_hash': self.previous_hash,
            'proof': self.proof,
            'block_type': self.block_type,
            'nonce': self.nonce,
            'creator_id': self.creator_id,
        }

        block_string = json.dumps(block_data, sort_keys=True)
        return hashlib.sha256(block_string.encode()).hexdigest()


    def to_dict(self):
        return {
            "index": self.index,
            "block_type": self.block_type,
            "transactions": self.transactions,
            "previous_hash": self.previous_hash,
            "nonce": self.nonce,
            "timestamp": self._serialize_timestamp(),
            "creator_id": self.creator_id,
            "hash": self.hash,
            "smart_contracts": list(self.smart_contracts),
            "pentapool": self.pentapool,
        }
    
    def calculate_proof_for_data(self, data, previous_hash):
        nonce = 0
        while True:
            block_string = json.dumps({
                "data": data,
                "previous_hash": previous_hash,
                "nonce": nonce
            }, sort_keys=True).encode()
            hash_candidate = hashlib.sha256(block_string).hexdigest()
            if hash_candidate.startswith("0" * self.difficulty):
                return nonce, hash_candidate
            nonce += 1

            return {
                "index": self.index,
                "block_type": self.block_type,
                "transactions": [safe_serialize(tx) for tx in self.transactions],
                "previous_hash": self.previous_hash,
                "nonce": self.nonce,
                "timestamp": (
                    datetime.fromtimestamp(self.timestamp).isoformat()
                    if isinstance(self.timestamp, (int, float))
                    else self.timestamp.isoformat()
                ),
                "creator_id": self.creator_id,
                "hash": self.hash,
                "smart_contracts": [str(sc) for sc in self.smart_contracts],
                "pentapool": {k: [safe_serialize(tx) for tx in v] for k, v in self.pentapool.items()},
            }

    @staticmethod
    def serialize_block_content(content):
        def default(o):
            if isinstance(o, datetime):
                return o.isoformat()
            return str(o)
        return json.dumps(content, sort_keys=True, default=default)

    def generate_itc_from_activity(self):
        generated_itcs = {
            'mccc': 0.0,
            'tia': 0.0,
            'pia': 0.0,
            'fuel': 0.0,
            'gas': 0.0,
            'energy': 0.0,
            'money': 0.0,
        }

        for activity_type, tx_list in self.pentapool.items():
            weights = VALUE_WEIGHTS.get(activity_type, {})
            for tx in tx_list:
                if activity_type == 'listenings':
                    generated_itcs['mccc'] += weights.get('listener_reward', 0)
                    generated_itcs['mccc'] += weights.get('artist_reward', 0)
                elif activity_type == 'interactions':
                    generated_itcs['tia'] += weights.get('tia_value', 0)
                    generated_itcs['pia'] += weights.get('pia_value', 0)
                elif activity_type == 'generations':
                    for token, val in weights.items():
                        token_type = token.split('_')[0]
                        generated_itcs[token_type] += val
                elif activity_type == 'trades':
                    generated_itcs['energy'] += weights.get('energy_per_trade_unit', 0)
                    generated_itcs['money'] += weights.get('money_per_trade_unit', 0)
                elif activity_type == 'shop':
                    for token, val in weights.items():
                        token_type = token.split('_')[0]
                        generated_itcs[token_type] += val
        return generated_itcs

    def register_node(self, address):
        parsed_url = urlparse(address)
        self.nodes.add(parsed_url.netloc)

    def deploy_contract(self, contract_code):
        self.smart_contracts.append(contract_code)

    def valid_chain(self, chain):
        previous_block = chain[0]
        current_index = 1

        while current_index < len(chain):
            block = chain[current_index]
            if block['previous_hash'] != self.compute_hash(previous_block):
                return False
            if not self.is_valid_proof(previous_block, block['proof']):
                return False
            previous_block = block
            current_index += 1

        return True

    def resolve_conflicts(self):
        import requests
        neighbours = self.nodes
        new_chain = None
        max_length = len(self.chain)

        for node in neighbours:
            try:
                response = requests.get(f'http://{node}/chain')
                if response.status_code == 200:
                    length = response.json()['length']
                    chain = response.json()['chain']
                    if length > max_length and self.valid_chain(chain):
                        max_length = length
                        new_chain = chain
            except Exception as e:
                print(f"Could not reach node {node}: {e}")
                continue

        if new_chain:
            self.chain = new_chain
            return True
        return False

    def execute_contract(self, contract_code, context):
        try:
            exec_globals = {"__builtins__": {}}
            exec_locals = {"context": context}
            exec(contract_code, exec_globals, exec_locals)
            return exec_locals.get("result")
        except Exception as e:
            print(f"Contract execution error: {e}")
            return None
    def get_last_block(self):
        return self.chain[-1] if self.chain else None

    def proof_of_work(self, last_proof):
        proof = 0
        while not self.valid_proof(last_proof, proof):
            proof += 1
        return proof

    def valid_proof(self, last_proof, proof):
        guess = f'{last_proof}{proof}'.encode()
        guess_hash = hashlib.sha256(guess).hexdigest()
        return guess_hash[:4] == "0000"

    def validate_pentapool(self):
        for cat, txs in self.pentapool.items():
            for tx in txs:
                if isinstance(tx, str):
                    print(f"[BUG] ❌ String found in pentapool[{cat}]: {tx[:100]}...")
                elif not hasattr(tx, "to_dict"):
                    print(f"[BUG] ⚠️ Unknown object in pentapool[{cat}]: {tx}")


    def try_auto_mine(self, miner_address=0):
        thresholds = {
            'listenings': 3,
            'interactions': 5,
            'generations': 1,
            'trades': 2,
            'shop': 2
        }

    def mine(self, miner_address=0, category=None):
        if not category or not self.pentapool.get(category):
            print(f"[MINE] No transactions to mine in category: {category}")
            return False

        transactions = self.pentapool[category]
        last_block = self.get_last_block()
        last_proof = last_block.proof
        proof = self.proof_of_work(last_proof)

        new_block = BlockchainBlock(
            index=last_block.index + 1,
            timestamp=datetime.utcnow(),
            transactions=transactions,
            previous_hash=last_block.calculate_hash(),
            proof=proof
        )

        self.chain.append(new_block)
        self.pentapool[category] = []  # Clear after mining

        print(f"[MINE] Block mined for category {category}: #{new_block.index}")
        return new_block
    
    def add_new_transaction(self, transaction: BlockchainTransaction):
        """
        Add a new transaction to the Pentapool for pending mining.
        This method categorizes the transaction based on tx_type and 
        places it in the appropriate pentapool list.
        """
        if not hasattr(self, "pentapool"):
            self.pentapool = {
                "listenings": [],
                "interactions": [],
                "generations": [],
                "trades": [],
                "shop": []
            }

        # Categorize based on tx_type
        tx_type = transaction.tx_type

        # Map tx_type to pool category
        if tx_type in ["listen", "listening_reward"]:
            self.pentapool["listenings"].append(transaction)
        elif tx_type in ["like_track", "comment", "follow", "hug", "repost", "interaction_reward"]:
            self.pentapool["interactions"].append(transaction)
        elif tx_type in ["generation", "daily_claim", "reward_generation"]:
            self.pentapool["generations"].append(transaction)
        elif tx_type in ["trade_offer", "trade_accept", "trade_cancel"]:
            self.pentapool["trades"].append(transaction)
        elif tx_type in ["shop_purchase", "shop_reward"]:
            self.pentapool["shop"].append(transaction)
        else:
            # Optional: Catch unhandled transaction types
            raise ValueError(f"Unrecognized transaction type: {tx_type}")

        print(f"[TX-POOL] Added transaction: {tx_type} → pentapool")


class TxBlockchain(BlockchainBlock):
    pass
