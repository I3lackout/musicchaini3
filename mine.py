from datetime import datetime, timedelta
import json

from flask import has_app_context
from app import app, db
from blockchain_models import UserListening

from blockchain_core import blockchain, Pentablock
from music_blockchain import BlockchainBlock, BlockchainTransaction
from pentablock_helper import mine_tx_block_from_pentapool

# === SAMPLE DATA ===

listenings = [{'listen_duration': 5}, {'listen_duration': 10}]
interactions = [{'type': 'tia'}, {'type': 'pia'}, {'type': 'tia'}]
generations = {'online_users': 100}
trades = [{'amount': 3}, {'amount': 5}]
shop_purchases = [{'item': 'sample-item-1'}, {'item': 'sample-item-2'}]

# === CREATE + MINE PENTABLOCK ===
def create_and_mine_pentablock():
    print("🔍 Entered create_and_mine_pentablock()")
    print("🔒 In context?", has_app_context()) 

    index = len(blockchain.chain)
    previous_hash = blockchain.chain[-1].hash if blockchain.chain else "0"
    now = datetime.utcnow()
    lookback_time = now - timedelta(minutes=10)

    # === 1. Activity queries (extend later dynamically)
    recent_listenings = db.session.query(UserListening).filter(
        UserListening.timestamp >= lookback_time
    ).all()

    # === 2. Convert DB entries to transactions
    listening_transactions = [
        BlockchainTransaction(
            from_user=None,
            to_user=None,
            track_id=l.track_id,
            amount=0,
            user_id=l.user_id,
            tx_type="listen",
            data={
                "track_id": l.track_id,
                "timestamp": (
                    l.timestamp.isoformat()
                    if isinstance(l.timestamp, datetime)
                    else datetime.fromtimestamp(l.timestamp).isoformat()
                    if isinstance(l.timestamp, (int, float))
                    else None
                )
            }
        ) for l in recent_listenings
    ]

    # TODO: Add more like interactions, generations, trades, shop
    interaction_transactions = []
    generation_transactions = []
    trade_transactions = []
    shop_transactions = []

    # === 3. Dynamic Block Building
    activity_categories = {
        "listenings": listening_transactions,
        "interactions": interaction_transactions,
        "generations": generation_transactions,
        "trades": trade_transactions,
        "shop": shop_transactions
    }

    block_refs = {}
    for category, tx_list in activity_categories.items():
        if tx_list:
            block_refs[f"{category}_block"] = BlockchainBlock(
                index=index,
                block_type=category,
                transactions=tx_list,
                previous_hash=previous_hash
            )
        else:
            block_refs[f"{category}_block"] = None

    # === 4. Construct the Pentablock
    pb = Pentablock(
        index=index,
        previous_hash=previous_hash,
        listenings_block=block_refs["listenings_block"],
        interactions_block=block_refs["interactions_block"],
        generations_block=block_refs["generations_block"],
        trades_block=block_refs["trades_block"],
        shop_block=block_refs["shop_block"],
    )

    # === 5. Build & distribute ITCs
    pb.build_itcs()
    user_counts = pb.calculate_user_contributions()
    pb.distribute_itcs(user_counts)  # You fixed the signature to not expect other args!

    # === 6. Proof of Work & add to chain
    proof = blockchain.proof_of_work(pb)
    if not proof:
        return "Mining skipped: no transactions found.", 400

    pb.proof = proof
    blockchain.add_block(pb, proof)
    pb.proof = proof  # good if you're saving the proof in the block
    blockchain.add_block(pb, proof)  # ✅ FIXED: pass both arguments

    return pb


# === TEST RUN ===
with app.app_context():
    result = create_and_mine_pentablock()
    if isinstance(result, tuple):
        print("⛔", result[0])
    else:
        pentablock = result
        print(json.dumps(pentablock.to_dict(), indent=2))
