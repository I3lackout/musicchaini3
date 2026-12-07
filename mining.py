import json
from datetime import datetime
from collections import defaultdict
from blockchain_base import BlockchainBlock, Blockchaini3
from blockchain_transaction import BlockchainTransaction
from extensions import db
from datetime import datetime
from tx_blockchain import create_reward_transactions
from flask import current_app as app
from blockchain_instance import blockchain

PENTABLOCK_THRESHOLDS_FIVE_SOURCES = {
    "listenings": 1300,
    "interactions": 703,
    "generations": 525,
    "trades": 301,
    "shop": 103,
}

PENTABLOCK_THRESHOLDS_FOUR_SOURCES_WITHOUT_SHOP = {
    "listenings": 3100,
    "interactions": 1003,
    "generations": 625,
    "shop": 103,
}

PENTABLOCK_THRESHOLDS_FOUR_SOURCES_WITHOUT_TRADES = {
    "listenings": 3100,
    "interactions": 1003,
    "generations": 625,
    "shop": 103,
}

PENTABLOCK_THRESHOLDS_THREE_SOURCES = {
    "listenings": 5200,
    "interactions": 1502,
    "generations": 925,
}

def create_itc_genesis_block():
    return {
        "itc_block_id": "iThree-ITCGenesis-#000",
        "timestamp": datetime.utcnow().isoformat(),
        "minted": True,  # Genesis is minted directly
        "is_genesis": True,
        "distribution": [
            {
                "to_user": 0,  # MusicChain system address
                "amount": 31.0,
                "reason": "Genesis allocation for initializing ITC minting protocol"
            }
        ],
        "subblocks": [],  # No subblocks needed here; it's symbolic
        "note": "Genesis block: MusicChain receives 1.03 ITC for protocol launch",
        "total_value": 31.0
    }

def claim_itc_genesis_reward(user):
    """
    Allows the user to claim the initial 1.03 ITC reward from the ITC Genesis block.
    Ensures it's only claimable once per user.
    """
    # Check if user has already claimed (example condition: a flag or tx exists)
    existing_claim = BlockchainTransaction.query.filter_by(
        from_user=0,
        to_user=user.address,
        tx_type='claim_genesis_itc'
    ).first()

    if existing_claim:
        return False, "Already claimed."

    # Create the transaction
    tx = BlockchainTransaction(
        from_user=0,
        to_user=user.address,
        amount=31.0,
        tx_type='claim_genesis_itc',
        user_id=user.id,
        timestamp=datetime.utcnow(),
        data={"note": "Initial ITC Genesis Reward"}
    )

    # Add transaction to pending pool
    blockchain.add_new_transaction(tx)

    return True, "Claim successful."


iThreeBlock_REQUIREMENTS = {
    "McCC": 103.00,
    "FUEL": 51.00,
    "GAS": 52.00,
}

def mint_itc_block(distribution: dict, itc_block_id=None):
    """
    Mints a single ITC block by distributing its value to specified users.

    Parameters:
        distribution (dict): A dictionary like {"user1": 0.20, "user2": 0.20, ...}
        itc_block_id (str): Optional custom ID (e.g. "iThree-ITCBlock-#003")

    Returns:
        dict: A structured ITC block with distribution log.
    """

    # Validate total distribution
    total = round(sum(distribution.values()), 8)
    if total != 1.0:
        raise ValueError(f"Total ITC distribution must equal 1.0 — got {total}")

    # Generate a unique or formatted block ID
    block_id = itc_block_id or f"iThree-ITCBlock-{uuid.uuid4().hex[:6].upper()}"

    # Build the block
    itc_block = {
        "itc_block_id": block_id,
        "timestamp": datetime.utcnow().isoformat(),
        "minted": True,
        "distribution": [],
        "total_value": 1.0,
    }

    # Add distribution logs
    for user, share in distribution.items():
        tx = {
            "to_user": user,
            "amount": share,
            "tx_type": "itc_mint",
            "timestamp": datetime.utcnow().isoformat(),
        }
        itc_block["distribution"].append(tx)

    return itc_block


def meets_iThreeBlock_requirements(user_balances):
    return (
        user_balances["McCC"] >= 103.00 and
        user_balances["FUEL"] >= 51.00 and
        user_balances["GAS"] >= 52.00
    )

SUBBLOCK_REQUIREMENTS = {
    "McCC": 3.433333333,
    "FUEL": 1.7,
    "GAS": 1.733333333,
}


ITC_SUBBLOCKS_PER_ITC_BLOCK = 30

def create_itc_block(user_balances, block_index=1):
    subblocks = []
    remaining_balances = user_balances.copy()

    for _ in range(ITC_SUBBLOCKS_PER_ITC_BLOCK):
        if all(
            remaining_balances[res] >= req
            for res, req in SUBBLOCK_REQUIREMENTS.items()
        ):
            # Deduct resources
            for res, req in SUBBLOCK_REQUIREMENTS.items():
                remaining_balances[res] -= req

            # Log the subblock creation
            subblocks.append({
                "McCC": SUBBLOCK_REQUIREMENTS["McCC"],
                "FUEL": SUBBLOCK_REQUIREMENTS["FUEL"],
                "GAS": SUBBLOCK_REQUIREMENTS["GAS"],
                "sources": ["listenings", "generations", "interactions"]  # symbolic
            })
        else:
            break  # Not enough resources for more subblocks

    itc_block = {
        "total_subblocks": len(subblocks),
        "subblocks": subblocks,
        "remaining_balances": remaining_balances,
        "generated": len(subblocks) == ITC_SUBBLOCKS_PER_ITC_BLOCK,
        "symbolic_value": round(len(subblocks) / ITC_SUBBLOCKS_PER_ITC_BLOCK, 2)  # 0.0 to 1.0
    }

    return itc_block

def calculate_available_subblocks(user_balances):
    # Calculate how many full subblocks the user can generate based on each resource
    max_subblocks_mc = user_balances["McCC"] // SUBBLOCK_REQUIREMENTS["McCC"]
    max_subblocks_fuel = user_balances["FUEL"] // SUBBLOCK_REQUIREMENTS["FUEL"]
    max_subblocks_gas = user_balances["GAS"] // SUBBLOCK_REQUIREMENTS["GAS"]
    
    # The actual number of subblocks is limited by the smallest of the three
    available_subblocks = int(min(max_subblocks_mc, max_subblocks_fuel, max_subblocks_gas))
    
    return available_subblocks

def create_itc_block(user_balances):
    available_subblocks = calculate_available_subblocks(user_balances)
    
    if available_subblocks < 30:
        return {
            "status": "incomplete",
            "subblocks_needed": 30 - available_subblocks,
            "current": available_subblocks
        }
    
    # How many full ITC blocks can we make?
    full_itc_blocks = available_subblocks // 30
    subblocks_used = full_itc_blocks * 30

    # Deduct resources for the used subblocks
    user_balances["McCC"] -= subblocks_used * SUBBLOCK_REQUIREMENTS["McCC"]
    user_balances["FUEL"] -= subblocks_used * SUBBLOCK_REQUIREMENTS["FUEL"]
    user_balances["GAS"] -= subblocks_used * SUBBLOCK_REQUIREMENTS["GAS"]

    return {
        "status": "success",
        "itc_blocks_created": full_itc_blocks,
        "subblocks_used": subblocks_used,
        "remaining_subblocks": available_subblocks - subblocks_used,
        "remaining_balances": user_balances,
    }

class IThreeSubBlock:
    def __init__(self, index, mc_used, fuel_used, gas_used):
        self.index = index
        self.resources = {
            "McCC": mc_used,
            "FUEL": fuel_used,
            "GAS": gas_used
        }

class ITCBlock:
    def __init__(self, subblocks: list[IThreeSubBlock]):
        self.subblocks = subblocks
        self.created_at = datetime.utcnow()
        self.block_id = uuid4().hex

ITC_WEIGHT_DISTRIBUTION = {
    "listenings": 0.31,     # 31%
    "generations": 0.13,    # 13%
    "interactions": 0.23,   # 23%
    "trades": 0.165,        # 16.5%
    "shop": 0.165,          # 16.5%
}


ITC_SOURCE_WEIGHTS = {
    "listenings": 0.31,
    "generations": 0.13,
    "interactions": 0.23,
    "shop": 0.17,
    "trades": 0.16,
}

{
  "block_type": "iThreeBlock",
  "resources_used": {
    "McCC": 31.00,
    "FUEL": 13.00,
    "GAS": 23.01,
  },
  "contribution_sources": {
    "listenings": 0.31,
    "generations": 0.13,
    "interactions": 0.23,
    "shop": 0.17,
    "trades": 0.16,
  },
  "ITC_minted": 1.00,
  "timestamp": datetime.now(),
}

def get_resource_totals_from_pentablock(pentablock):
    total_mccc = 0.0
    total_fuel = 0.0
    total_gas = 0.0

    for tx in pentablock.transactions_rel:
        if tx.tx_type in ['reward', 'listen', 'generation', 'shop', 'trade']:
            if tx.amount > 0:
                if 'mccc' in tx.tx_type or tx.tx_type == 'generation':
                    total_mccc += tx.amount
                elif 'fuel' in tx.tx_type:
                    total_fuel += tx.amount
                elif 'gas' in tx.tx_type:
                    total_gas += tx.amount
    return total_mccc, total_fuel, total_gas

def generate_itc_from_resources(pentapool):
    if all(pentapool[res] >= req for res, req in iThreeBlock_REQUIREMENTS.items()):
        # Deduct resources to form iThreeBlock
        for res in iThreeBlock_REQUIREMENTS:
            pentapool[res] -= iThreeBlock_REQUIREMENTS[res]

        # Determine composition weights
        composition = calculate_itc_weights(pentapool_activity_log)

        # Mint ITC
        itc_tx = BlockchainTransaction(
            from_user=0,
            to_user=user_wallet_or_address,
            amount=1.0,
            tx_type="itc_generation",
            data={
                "composition": composition,
                "iThreeBlock_used": iThreeBlock_REQUIREMENTS
            }
        )
        blockchain.add_new_transaction(itc_tx)
        blockchain.mine()

class Pentablock:
    def __init__(self, listenings=None, interactions=None, generations=None, traded=None, shop=None, activities=None):
        self.listenings = listenings or []
        self.interactions = interactions or []
        self.generations = generations or []
        self.traded = traded or []
        self.shop = shop or []

        self.itc_totals = defaultdict(float)
        self.user_contributions = defaultdict(int)
        self.reward_transactions = []
        self.blocks = {
            'generations': [],
            'listenings': [],
            'purchases': [],
            'claims': [],
            'transfers': [],
        }
        self.activities = activities or []
        self.reward_transactions = []
        ...

    def calculate_user_contributions(self):
        """
        Aggregate activities per user in the block and assign proportional weights.
        """
        from collections import defaultdict

        user_counts = defaultdict(int)

        for activity in self.activities:
            user_id = getattr(activity, 'user_id', None)
            if user_id:
                user_counts[user_id] += 1

        total = sum(user_counts.values())
        self.user_contributions = {}

        if total == 0:
            return

        for user_id, count in user_counts.items():
            self.user_contributions[user_id] = {
                "count": count,
                "contribution_ratio": round(count / total, 6),
            }

    def build_itcs(self):
        """
        Converts the categorized activity transactions in this Pentablock
        into ITC reward transactions and appends them to the Pentablock.
        """
         # or import from config if separated

        reward_txs = []

        # Example logic: Loop through all subcategories and generate reward TXs
        for category, transactions in self.blocks.items():
            if not transactions:
                continue

            if category == 'listenings':
                for tx in transactions:
                    listener = tx['from_user']
                    artist = tx['to_user']
                    track_id = tx.get('track_id')

                    # Get configured values
                    listener_reward = VALUE_WEIGHTS['listenings']['listener_reward']
                    artist_reward = VALUE_WEIGHTS['listenings']['artist_reward']
                    musicchain_fee = VALUE_WEIGHTS['listenings']['musicchain_fee']

                    timestamp = datetime.utcnow().isoformat()

                    # Listener reward
                    reward_txs.append(BlockchainTransaction(
                        from_user="0",
                        to_user=listener,
                        track_id=track_id,
                        amount=listener_reward,
                        tx_type="reward_listen_listener",
                        user_id=listener,
                        data={"source": "listenings"},
                        timestamp=timestamp
                    ))

                    # Artist reward
                    reward_txs.append(BlockchainTransaction(
                        from_user="0",
                        to_user=artist,
                        track_id=track_id,
                        amount=artist_reward,
                        tx_type="reward_listen_artist",
                        user_id=artist,
                        data={"source": "listenings"},
                        timestamp=timestamp
                    ))

                    # Fee (to system itself)
                    reward_txs.append(BlockchainTransaction(
                        from_user="0",
                        to_user=user_id,
                        track_id=track_id,
                        amount=musicchain_fee,
                        tx_type="musicchain_fee",
                        user_id=None,
                        data={"source": "listenings"},
                        timestamp=timestamp
                    ))

            elif category == 'interactions':
                for tx in transactions:
                    user_id = tx['user_id']
                    tia_reward = VALUE_WEIGHTS['interactions']['tia_value']

                    reward_txs.append(BlockchainTransaction(
                        from_user="0",
                        to_user=user_id,
                        track_id=tx.get('track_id'),
                        amount=tia_reward,
                        tx_type="reward_interaction",
                        user_id=user_id,
                        data={"source": "interactions"},
                        timestamp=datetime.utcnow().isoformat()
                    ))

            elif category == 'generations':
                for tx in transactions:
                    user_id = tx['user_id']
                    rewards = VALUE_WEIGHTS['generations']
                    for reward_type, amount in rewards.items():
                        reward_txs.append(BlockchainTransaction(
                            from_user="0",
                            to_user=user_id,
                            track_id=None,
                            amount=amount,
                            tx_type=f"reward_generation_{reward_type}",
                            user_id=user_id,
                            data={"source": "generations", "resource": reward_type},
                            timestamp=datetime.utcnow().isoformat()
                        ))

            elif category == 'trades':
                for tx in transactions:
                    user_id = tx['user_id']
                    reward = VALUE_WEIGHTS['trades']['energy_per_trade_unit']
                    reward_txs.append(BlockchainTransaction(
                        from_user="0",
                        to_user=user_id,
                        track_id=None,
                        amount=reward,
                        tx_type="reward_trade",
                        user_id=user_id,
                        data={"source": "trades"},
                        timestamp=datetime.utcnow().isoformat()
                    ))

            elif category == 'shop':
                for tx in transactions:
                    user_id = tx['user_id']
                    rewards = VALUE_WEIGHTS['shop']
                    for reward_type, amount in rewards.items():
                        reward_txs.append(BlockchainTransaction(
                            from_user="0",
                            to_user=user_id,
                            track_id=None,
                            amount=amount,
                            tx_type=f"reward_shop_{reward_type}",
                            user_id=user_id,
                            data={"source": "shop", "resource": reward_type},
                            timestamp=datetime.utcnow().isoformat()
                        ))

        # Append all reward transactions to this Pentablock
        self.rewards = reward_txs

    def build_itcs_and_contributions(self):
        """Calculate total ITC pool and count contributions per user"""
        # --- Listenings ---
        for tx in self.listenings:
            self.itc_totals["listener_reward"] += VALUE_WEIGHTS["listenings"]["listener_reward"]
            self.itc_totals["artist_reward"] += VALUE_WEIGHTS["listenings"]["artist_reward"]
            self.itc_totals["musicchain_fee"] += VALUE_WEIGHTS["listenings"]["musicchain_fee"]
            self.user_contributions[tx.user_id] += 1

        # --- Interactions ---
        for tx in self.interactions:
            self.itc_totals["tia"] += VALUE_WEIGHTS["interactions"]["tia_value"]
            self.itc_totals["pia"] += VALUE_WEIGHTS["interactions"]["pia_value"]
            self.user_contributions[tx.user_id] += 1

        # --- Generations ---
        for tx in self.generations:
            self.itc_totals["mccc"] += VALUE_WEIGHTS["generations"]["mccc_per_user"]
            self.itc_totals["pia"]  += VALUE_WEIGHTS["generations"]["pia_per_user"]
            self.itc_totals["tia"]  += VALUE_WEIGHTS["generations"]["tia_per_user"]
            self.itc_totals["fuel"] += VALUE_WEIGHTS["generations"]["fuel_per_user"]
            self.itc_totals["gas"]  += VALUE_WEIGHTS["generations"]["gas_per_user"]
            self.user_contributions[tx.user_id] += 1

        # --- Trades ---
        for tx in self.traded:
            self.itc_totals["energy"] += VALUE_WEIGHTS["trades"]["energy_per_trade_unit"]
            self.itc_totals["money"]  += VALUE_WEIGHTS["trades"]["money_per_trade_unit"]
            self.user_contributions[tx.user_id] += 1

        # --- Shop ---
        for tx in self.shop:
            self.itc_totals["mccc"] += VALUE_WEIGHTS["shop"]["mccc_per_purchase"]
            self.itc_totals["pia"]  += VALUE_WEIGHTS["shop"]["pia_per_purchase"]
            self.itc_totals["tia"]  += VALUE_WEIGHTS["shop"]["tia_per_purchase"]
            self.itc_totals["fuel"] += VALUE_WEIGHTS["shop"]["fuel_per_purchase"]
            self.itc_totals["gas"]  += VALUE_WEIGHTS["shop"]["gas_per_purchase"]
            self.user_contributions[tx.user_id] += 1

    def create_reward_transactions(self):
        """Distribute total ITC to users based on contribution share"""
        self.build_itcs_and_contributions()
        total_contributions = sum(self.user_contributions.values())
        if total_contributions == 0:
            return

        for user_id, contrib_count in self.user_contributions.items():
            share = contrib_count / total_contributions

            reward_breakdown = {k: round(v * share, 8) for k, v in self.itc_totals.items()}
            tx = BlockchainTransaction(
                from_user="0xMusicChainTreasury",
                to_user=f"user:{user_id}",
                amount=reward_breakdown.get("mccc", 0.0),  # Highlight MCCC as base "amount"
                tx_type="itc_reward",
                user_id=user_id,
                data={
                    "reward_share": round(share, 5),
                    "rewards": reward_breakdown
                },
                timestamp=datetime.utcnow().isoformat()
            )
            self.reward_transactions.append(tx)

def add_transaction(
    from_user,
    to_user,
    tx_type,
    user_id=None,
    amount=None,
    track_id=None,
    data=None,
    timestamp=None,
    block_id=None
):
    """
    Creates a new BlockchainTransaction and returns it (not committed).
    """
    if isinstance(amount, dict):
        # Normalize amount dictionary to JSON-compatible decimals as strings
        amount = {k: str(v) for k, v in amount.items()}

    if data and not isinstance(data, str):
        data = json.dumps(data)

    tx = BlockchainTransaction(
        from_user=from_user,
        to_user=to_user,
        tx_type=tx_type,
        user_id=user_id,
        amount=amount,
        track_id=track_id,
        data=data,
        timestamp=timestamp or datetime.utcnow(),
        block_id=block_id
    )

    return tx


def create_and_mine_pentablock(miner_adress=0):
    pentapool = [tx for tx in blockchain.pentapool if hasattr(tx, 'tx_type') and hasattr(tx, 'to_dict')]

    # Optional debug logging
    for tx in blockchain.pentapool:
        if isinstance(tx, str):
            app.logger.warning(f"⚠️ Found string in pentapool: {tx[:50]}...")
        elif isinstance(tx, dict):
            app.logger.warning(f"⚠️ Found dict in pentapool: {tx}")
        elif not hasattr(tx, "tx_type"):
            app.logger.warning(f"⚠️ Unknown object in pentapool: {type(tx)}")

    # Categorize transactions
    blocks = {
        "listenings": [tx for tx in pentapool if tx.tx_type == "listen"],
        "interactions": [tx for tx in pentapool if tx.tx_type in {"like_track", "follow_user", "hug_user"}],
        "generations": [tx for tx in pentapool if tx.tx_type == "generation"],
        "trades": [tx for tx in pentapool if tx.tx_type in {"trade_offer", "trade_accept", "trade_cancel"}],
        "shop": [tx for tx in pentapool if tx.tx_type == "purchase"],
    }

    # Apply thresholds
    valid_blocks = {k: v for k, v in blocks.items() if len(v) >= PENTABLOCK_THRESHOLDS.get(k, 1)}

    if not valid_blocks:
        app.logger.info("🪙 No thresholds met for mining.")
        return None, "No threshold met"

    all_valid_transactions = []
    for category, txs in valid_blocks.items():
        app.logger.info(f"[AUTO-MINE] Mining triggered for category: {category}")
        all_valid_transactions.extend(txs)

    # Add reward transactions
    reward_transactions = create_reward_transactions(valid_blocks)
    all_valid_transactions.extend(reward_transactions)

    # Create new block
    last_block = blockchain.get_last_block()
    new_block = BlockchainBlock(
        index=last_block.index + 1,
        timestamp=datetime.utcnow().isoformat(),
        transactions=all_valid_transactions,
        previous_hash=last_block.compute_hash(),
        proof=0,
        block_type="pentablock",
        nonce=0,
        creator_id="0"
    )

    # Proof-of-work
    new_block.proof = blockchain.proof_of_work(last_block.proof)

    # Add new block to chain
    blockchain.add_block(new_block)

    # Remove mined transactions
    blockchain.pentapool = [tx for tx in blockchain.pentapool if tx not in all_valid_transactions]

    return new_block, "Pentablock mined successfully"

def get_pentapool_activity_progress():
    def count_pending(model, filter_by=None):
        query = model.query
        if filter_by:
            query = query.filter_by(**filter_by)
        return query.count()


def get_pentapool_activity_status():
    """
    Returns a dictionary with the current count of items in each pentapool category.
    """
    return {
        "listenings": len(pentapool.get("listenings", [])),
        "interactions": len(pentapool.get("interactions", [])),
        "generations": len(pentapool.get("generations", [])),
        "trades": len(pentapool.get("trades", [])),
        "shop": len(pentapool.get("shop", [])),
    }

# Global Pentapool dictionary (shared across modules)
pentapool = {
    "listenings": [],
    "interactions": [],
    "generations": [],
    "trades": [],
    "shop": []
}

from decimal import Decimal

# Constants for Pentablock mining
REQUIRED_COMPLETION_PERCENT = {
    5: Decimal("1.00"),       # 100%
    4: Decimal("1.25"),       # 125%
    3: Decimal("1.6666"),     # ~166.66%
}

PENTABLOCK_THRESHOLDS = {
    "listenings": 1300,
    "interactions": 693,
    "generations": 1131,
    "trades": 313,
    "shop": 103,
}



def try_auto_mine(category):
    threshold = PENTABLOCK_THRESHOLDS.get(category, 1)
    if len(pentapool[category]) >= threshold:
        mine_tx_block_from_pentapool(category)

# Add contribution to pool
def handle_pentapool_addition(category, contribution):
    if category not in pentapool:
        pentapool[category] = []
    pentapool[category].append(contribution)

# Check if category hits mining threshold and mine if needed
def try_auto_mine(category):
    if len(pentapool.get(category, [])) >= PENTABLOCK_THRESHOLDS.get(category, 1):
        print(f"[AUTO-MINE] Mining triggered for category: {category}")
        mine_tx_block_from_pentapool(category)


def mine_tx_block_from_pentapool(category):
    contributions = pentapool.get(category, [])
    if not contributions:
        print(f"[MINE] No contributions to mine in category: {category}")
        return

    print(f"[MINE] Starting mining for category: {category} with {len(contributions)} contribution(s)")

    # Initialize a new Pentablock and assign contributions dynamically
    pentablock = Pentablock()
    setattr(pentablock, category, contributions)

    try:
        pentablock.build_itcs()
        pentablock.calculate_user_contributions()
        pentablock.create_reward_transactions()
    except Exception as e:
        print(f"[ERROR] Pentablock mining failed for category '{category}': {e}")
        return

    try:
        blockchain.add_block_from_contributions(
            contributions=contributions,
            reward_transactions=pentablock.reward_transactions,
            block_type=f"{category}-pentablock"
        )
        print(f"[MINE ✅] Block mined and added to chain for category: {category}")
    except Exception as e:
        print(f"[ERROR] Failed to add block to blockchain for category '{category}': {e}")
        return

    # Clear the mined category from the pentapool
    pentapool[category] = []
    print(f"[CLEANUP] Cleared pentapool for category: {category}")

RESOURCE_REWARDS = {
    "mccc": 0.00031,
    "pia":  0.00015,
    "tia":  0.00018,
    "fuel": 0.00019,
    "gas":  0.00016,
}

def perform_resource_generation(user, now=None, flasher=None):
    now = now or datetime.utcnow()

    # 1. Update user timers
    user.last_claimed = now
    user.next_claim_time = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if now.hour >= 21:
        user.next_claim_time = user.next_claim_time.replace(day=now.day + 1)
    db.session.commit()

    # 3. Add to pentapool + maybe trigger mining
    handle_pentapool_addition('generations', contribution)
    try_auto_mine('generations')

    # 4. Optional user flash
    if flasher:
        for k, v in RESOURCE_REWARDS.items():
            flasher(f"+{v} {k.upper()} claimed", "success")
