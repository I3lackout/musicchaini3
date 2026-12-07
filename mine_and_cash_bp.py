from blockchain_models import _BlockModel as _BlockModel
from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from sqlalchemy.exc import SQLAlchemyError
from datetime import datetime, timedelta
from extensions import db
from blockchain_models import Advertiser, AdvertisingCampaign, AdvertisingView, CampaignRating, AIAExchange, CreatorsFastTrackContract, create_notification, notify_creator_watchers, ReservoirEvent, ActionBlock, Notification, TrackBlock, TrackSubBlock
import blockchain_models
from blockchain_instance import blockchain
from tx_blockchain import BlockchainTransaction
from pentablock_helper import mine_tx_block_from_pentapool

# Use aliased _BlockModel to avoid conflicts

mine_and_cash_bp = Blueprint('mine_and_cash_bp', __name__)

# Daily claim values
DAILY_McCC_AMOUNT = 0.01
DAILY_PIA_AMOUNT = 2
DAILY_TIA_AMOUNT = 2
DAILY_FUEL_AMOUNT = 0.02
DAILY_GAS_AMOUNT = 0.0333

# Generation settings
CLAIM_COOLDOWN = timedelta(hours=24)
GENERATION_INTERVAL = timedelta(days=3)

# Generation rewards per type
McCC_PER_GEN = 0.0431
PINTERACTIONS_PER_GEN = 4
TINTERACTIONS_PER_GEN = 6
FUEL_PER_GEN = 0.03
GAS_PER_GEN = 0.06


############## 🧱 MINING ROUTES ##############

@mine_and_cash_bp.route('/mine', methods=['GET'])
@login_required
def mine_pending_transactions():
    try:
        if not blockchain.pending_transactions:
            return jsonify({"message": "No pending transactions to mine"}), 400

        miner_address = f"user_{current_user.id}" if current_user else "system"
        new_block = blockchain.mine(miner_address)

        if not new_block:
            return jsonify({"message": "Mining failed"}), 500

        block_model = _BlockModel(
            index=new_block.index,
            timestamp=datetime.utcnow(),
            proof=new_block.proof,
            previous_hash=new_block.previous_hash,
            block_type=new_block.block_type,
            creator_id=current_user.id,
        )
        db.session.add(block_model)
        db.session.commit()

        for tx_data in new_block.transactions:
            tx_model = blockchain_models.TransactionModel(
                tx_id=tx_data["tx_id"],
                from_user=tx_data["from_user"],
                to_user=tx_data["to_user"],
                track_id=tx_data.get("track_id"),
                amount=tx_data["amount"],
                tx_type=tx_data["tx_type"],
                user_id=tx_data.get("user_id"),
                data=tx_data.get("data"),
                timestamp=tx_data["timestamp"],
                block_id=block_model.id
            )
            db.session.add(tx_model)

        db.session.commit()

        return jsonify({
            "message": f"Block #{new_block.index} successfully mined by {miner_address}.",
            "block": new_block.to_dict()
        }), 200

    except SQLAlchemyError as e:
        db.session.rollback()
        return jsonify({"error": "Database error during mining", "details": str(e)}), 500
    except Exception as e:
        return jsonify({"error": "Unexpected error during mining", "details": str(e)}), 500


@mine_and_cash_bp.route('/mine/pentablock', methods=['GET'])
def mine_pentablock():
    try:
        result = mine_tx_block_from_pentapool()
        return jsonify(result), 200
    except Exception as e:
        return jsonify({"error": "Error while mining Pentablock", "details": str(e)}), 500

############## 💸 CASH REWARD CLAIMS ##############

@mine_and_cash_bp.route('/cash', methods=['GET'])
@login_required
def claim_daily_cash():
    user = User.query.get(current_user.id)
    now = datetime.utcnow()

    if user.last_claim_time and now - user.last_claim_time < CLAIM_COOLDOWN:
        remaining = CLAIM_COOLDOWN - (now - user.last_claim_time)
        return jsonify({
            "message": "You already claimed your daily ITC. Please wait before claiming again.",
            "remaining_time": str(remaining)
        }), 400

    try:
        txs = [
            BlockchainTransaction("system", user.wallet_address, None, DAILY_McCC_AMOUNT, "reward", user.id, "daily_mccc"),
            BlockchainTransaction("system", user.wallet_address, None, DAILY_PIA_AMOUNT, "reward", user.id, "daily_pia"),
            BlockchainTransaction("system", user.wallet_address, None, DAILY_TIA_AMOUNT, "reward", user.id, "daily_tia"),
            BlockchainTransaction("system", user.wallet_address, None, DAILY_FUEL_AMOUNT, "reward", user.id, "daily_fuel"),
            BlockchainTransaction("system", user.wallet_address, None, DAILY_GAS_AMOUNT, "reward", user.id, "daily_gas"),
        ]

        for tx in txs:
            blockchain.add_new_transaction(tx)

        user.last_claim_time = now
        db.session.commit()

        return jsonify({"message": "Daily ITC claimed successfully!"}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({"error": "Error during daily cash claim", "details": str(e)}), 500


@mine_and_cash_bp.route('/cash/gen', methods=['GET'])
@login_required
def claim_generation_reward():
    user = User.query.get(current_user.id)
    now = datetime.utcnow()

    if user.last_generation_time and now - user.last_generation_time < GENERATION_INTERVAL:
        remaining = GENERATION_INTERVAL - (now - user.last_generation_time)
        return jsonify({
            "message": "You already claimed your generation reward.",
            "remaining_time": str(remaining)
        }), 400

    try:
        txs = [
            BlockchainTransaction("system", user.wallet_address, None, McCC_PER_GEN, "generation", user.id, "gen_mccc"),
            BlockchainTransaction("system", user.wallet_address, None, PIA_PER_GEN, "generation", user.id, "gen_pia"),
            BlockchainTransaction("system", user.wallet_address, None, TIA_PER_GEN, "generation", user.id, "gen_tia"),
            BlockchainTransaction("system", user.wallet_address, None, FUEL_PER_GEN, "generation", user.id, "gen_fuel"),
            BlockchainTransaction("system", user.wallet_address, None, GAS_PER_GEN, "generation", user.id, "gen_gas"),
        ]

        for tx in txs:
            blockchain.add_new_transaction(tx)

        user.last_generation_time = now
        db.session.commit()

        return jsonify({"message": "Generation reward claimed successfully!"}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({"error": "Error during generation reward claim", "details": str(e)}), 500
