"""
Profile Interactions (PIA) Routes
Extracted from app.py for better organization and maintainability.

These routes handle user-to-user interactions like cuddle, boost, peek, mindblown, collabwish.
"""

from flask import Blueprint, request, jsonify, session, current_app
from flask_login import login_required, current_user
from sqlalchemy import func
from datetime import datetime, timedelta
import json
import logging
from uuid import uuid4

from decimal import Decimal
from sqlalchemy import and_

# Import database models and utilities
from blockchain_models import (
    User,
    PInteraction,
    db,
    create_notification,
    TransactionModel,
    BlockchainBlock,
    BlockModel as _BlockModel,
    UserStalk,
    UserFollower,
    Notification,
)
from routes.interactions.pia_economics import (
    PINTERACTION_REWARDS,
    apply_pinteraction_economics,
    build_pinteraction_tx_payload,
    compute_pinteraction_flows,
)
from datetime_utils import utc_now, utc_now_naive
from utils.decorators import interaction_limit_required
from utils.logging import log_track_event
from routes.helpers.blockchain_helpers import safe_get_hash, get_previous_hash_from_chain

try:
    from i3_blockchain_pipeline import I3SubBlock, process_mined_pentablock
except ImportError:
    I3SubBlock = None
    process_mined_pentablock = None


def _calculate_resource_gain(action_type, play_seconds, listener, creator, action_time=None):
    from musicchain.adapters.tia_rewards import calculate_resource_gain
    return calculate_resource_gain(
        action_type=action_type,
        play_seconds=play_seconds,
        listener=listener,
        creator=creator,
        action_time=action_time,
    )


from routes.helpers.helpers_complete import safe_commit, format_signed
from routes.helpers.thermodynamic_shadow import run_shadow_thermodynamic_pair

try:
    from musicchain.adapters.ecvm_commit import build_edge, compute_transition
    from musicchain.adapters.tia_rewards import persist_ecvm_edge_transition
    from musicchain.graph.economic_graph_models import EconomicMode, EdgeType
except ImportError:
    build_edge = None
    compute_transition = None
    persist_ecvm_edge_transition = None
    EconomicMode = None
    EdgeType = None


def _bal_field(obj, token: str) -> str:
    candidate = f"{token}_balance"
    if hasattr(obj, candidate):
        return candidate
    return token


def _edge_type_for_pia(interaction_type: str) -> EdgeType:
    mapping = {
        "cuddle": EdgeType.HUGG,
        "boost": EdgeType.PROMOTE,
        "peek": EdgeType.PEEK,
        "mindblown": EdgeType.MINDBLOWN,
    }
    if interaction_type not in mapping:
        raise ValueError(f"Unsupported profile interaction type: {interaction_type}")
    return mapping[interaction_type]


def _commit_profile_interaction(interaction_type: str, from_user: User, to_user: User):
    if not (build_edge and compute_transition and EconomicMode and EdgeType):
        raise RuntimeError("Economic VM not available")

    edge = build_edge(
        source_user_id=from_user.id,
        target_user_id=to_user.id,
        edge_type=_edge_type_for_pia(interaction_type),
        category="profile_interactions",
        mode=EconomicMode.MIRROR,
        count=1,
        context={"interaction_type": interaction_type},
    )

    rewards, edge_dict, transition_dict = compute_transition(listener=from_user, creator=to_user, edge=edge)

    # Prevent negative balances for sender
    for token in ["fuel", "gas", "mccc"]:
        field = _bal_field(from_user, token)
        delta = rewards["listener"].get(token, Decimal("0"))
        bal = Decimal(str(getattr(from_user, field, 0) or 0))
        if bal + delta < Decimal("0"):
            raise ValueError("Insufficient resources")

    for token in ["fuel", "gas", "mccc"]:
        from_field = _bal_field(from_user, token)
        to_field = _bal_field(to_user, token)
        setattr(from_user, from_field, Decimal(str(getattr(from_user, from_field, 0) or 0)) + rewards["listener"].get(token, Decimal("0")))
        setattr(to_user, to_field, Decimal(str(getattr(to_user, to_field, 0) or 0)) + rewards["creator"].get(token, Decimal("0")))

    if persist_ecvm_edge_transition:
        try:
            persist_ecvm_edge_transition(db.session, edge=edge_dict, transition=transition_dict, edge_hash=None)
        except Exception:
            pass

    return rewards

# Create blueprint
def _record_pia_blockchain(
    interaction_type: str,
    from_user: User,
    to_user: User,
    emoji: str = "",
    tx_payload: dict | None = None,
    *,
    total_mccc: float = 0.0,
    total_fuel: float = 0.0,
    total_gas: float = 0.0,
):
    """Create BlockModel + TransactionModel for a profile interaction (PIA)."""
    tx_timestamp = datetime.utcnow()
    payload = dict(tx_payload or {})
    payload.setdefault("PIA", -1)
    payload.setdefault("TIA", 0)
    payload.setdefault("interaction", interaction_type)
    payload.setdefault("emoji", emoji)
    payload.setdefault("target_user_id", to_user.id)

    itype = interaction_type or payload.get("interaction")
    if itype and not payload.get("total_mccc"):
        from routes.interactions.pia_economics import compute_pinteraction_flows, get_pinteraction_tx_totals
        payload.update(get_pinteraction_tx_totals(compute_pinteraction_flows(itype)))
    elif not payload.get("total_mccc") and total_mccc:
        payload["total_mccc"] = float(total_mccc)
        payload["total_fuel"] = float(total_fuel)
        payload["total_gas"] = float(total_gas)

    amount = float(
        payload.get("reward_mccc")
        or payload.get("McCC")
        or payload.get("creator_mccc")
        or payload.get("activist_mccc")
        or 0
    )

    tx = TransactionModel(
        from_user=from_user.id,
        to_user=to_user.id,
        track_id=None,
        amount=amount,
        tx_type=f"pinteraction_{interaction_type}",
        user_id=from_user.id,
        data=json.dumps(payload),
        timestamp=tx_timestamp,
    )

    blockchain = getattr(current_app, "blockchain", None)
    block_model = None
    block_transactions = [tx.to_dict() if hasattr(tx, "to_dict") else payload]

    if blockchain:
        try:
            try:
                previous_hash = get_previous_hash_from_chain(blockchain, db.session)
            except ValueError:
                previous_hash = "0"

            try:
                last_block = blockchain.get_last_block()
            except IndexError:
                last_block = None

            last_proof = last_block.proof if last_block else 0
            chain_index = (last_block.index + 1) if last_block else 1

            new_block = BlockchainBlock(
                index=chain_index,
                timestamp=tx_timestamp,
                transactions=block_transactions,
                previous_hash=previous_hash,
                proof=blockchain.proof_of_work(last_proof),
                block_type="interactions",
                creator_id=from_user.id,
            )
            new_block.hash = new_block.compute_hash()
            blockchain.add_block(new_block)

            latest_db_block = db.session.query(_BlockModel).order_by(_BlockModel.index.desc()).first()
            new_index = (latest_db_block.index + 1) if latest_db_block else 1

            block_model = _BlockModel(
                index=new_index,
                timestamp=new_block.timestamp,
                previous_hash=new_block.previous_hash,
                proof=new_block.proof,
                block_type=new_block.block_type,
                creator_id=new_block.creator_id,
                hash=safe_get_hash(new_block),
                data=json.dumps(new_block.to_dict()),
            )
            db.session.add(block_model)
            db.session.flush()

            tx.block_id = block_model.id
            db.session.add(tx)

            if not hasattr(blockchain, "pentapool") or not isinstance(blockchain.pentapool, dict):
                blockchain.pentapool = {
                    "listenings": [],
                    "interactions": [],
                    "generations": [],
                    "trades": [],
                    "shop": [],
                    "advertising": [],
                    "live_sessions": [],
                }
            blockchain.pentapool.setdefault("interactions", [])
            blockchain.pentapool["interactions"].append(block_transactions[0])
            logger.info(
                "PIA blockchain commit | type=%s | from=%s | to=%s | block_index=%s",
                interaction_type,
                from_user.id,
                to_user.id,
                block_model.index,
            )
        except Exception as chain_exc:
            logger.exception("PIA blockchain pipeline failure: %s", chain_exc)
            block_model = None

    if block_model is None:
        latest_db_block = db.session.query(_BlockModel).order_by(_BlockModel.index.desc()).first()
        fallback_index = (latest_db_block.index + 1) if latest_db_block else 1
        try:
            previous_hash = get_previous_hash_from_chain(blockchain, db.session)
        except (ValueError, TypeError):
            previous_hash = "0"

        block_model = _BlockModel(
            index=fallback_index,
            timestamp=tx_timestamp,
            previous_hash=previous_hash,
            proof="0",
            block_type="interactions",
            creator_id=from_user.id,
            hash=str(uuid4()),
            data=json.dumps({
                "transactions": [payload],
                "previous_hash": previous_hash,
                "fallback": True,
            }),
        )
        db.session.add(block_model)
        db.session.flush()
        tx.block_id = block_model.id
        db.session.add(tx)
        logger.info(
            "PIA fallback block created | type=%s | db_index=%s",
            interaction_type,
            block_model.index,
        )

    safe_commit(db.session)

    if blockchain and hasattr(blockchain, "try_auto_mine"):
        try:
            mined_block = blockchain.try_auto_mine()
            if mined_block and process_mined_pentablock:
                process_mined_pentablock(mined_block)
        except Exception as auto_exc:
            logger.exception("Auto-mine after PIA failed: %s", auto_exc)

    if block_model and I3SubBlock and (total_mccc or total_fuel or total_gas):
        try:
            i3_subblock = I3SubBlock(
                pentablock_id=block_model.id,
                mc_used=abs(float(payload.get("total_mccc") or total_mccc or 0)),
                fuel_used=abs(float(payload.get("total_fuel") or total_fuel or 0)),
                gas_used=abs(float(payload.get("total_gas") or total_gas or 0)),
                meta={
                    "interaction_type": interaction_type,
                    "user_id": from_user.id,
                    "target_user_id": to_user.id,
                    "PIA": -1,
                    "TIA": 0,
                    "timestamp": tx_timestamp.isoformat(),
                    "emoji": emoji,
                    "source": "pinteraction",
                },
            )
            db.session.add(i3_subblock)
            safe_commit(db.session)
            if process_mined_pentablock:
                try:
                    process_mined_pentablock(block_model.id)
                except Exception as i3_exc:
                    logger.exception(
                        "Failed to process PIA Pentablock %s: %s",
                        block_model.id,
                        i3_exc,
                    )
        except Exception as exc:
            logger.exception("Failed to feed PIA into i3 pipeline: %s", exc)


def _add_pinteraction_record(from_user: User, to_user: User, interaction_type: str) -> PInteraction:
    """Persist a profile interaction (PIA) record."""
    record = PInteraction(
        user_id=from_user.id,
        target_user_id=to_user.id,
        interaction_type=interaction_type,
        timestamp=datetime.utcnow(),
        pinteraction_count=1,
    )
    db.session.add(record)
    return record


from routes.helpers.guardian_guard import register_guardian_write_guard

profile_interactions_bp = Blueprint('profile_interactions', __name__)
register_guardian_write_guard(profile_interactions_bp, "social", label="Profile interaction")
logger = logging.getLogger(__name__)

@profile_interactions_bp.route("/mindblown/<int:to_user_id>", methods=["POST"])
@interaction_limit_required("mindblown")
@login_required
def send_mindblown(to_user_id):
    """Send a mindblown interaction to another user."""
    try:
        # Validate target user
        target_user = db.session.get(User, to_user_id)
        if not target_user or target_user.is_deleted:
            return jsonify({'error': 'User not found'}), 404
            
        if target_user.id == current_user.id:
            return jsonify({'error': 'Cannot mindblown yourself'}), 400
            
        # Check user has enough PInteractions available
        if current_user.pinteraction_balance <= 0:
            return jsonify({'error': 'Not enough PInteractions available'}), 400
            
        # Create PInteraction
        new_pinteraction = PInteraction(
            user_id=current_user.id,
            target_user_id=to_user_id,
            interaction_type='mindblown',
            timestamp=datetime.utcnow(),
            pinteraction_count=1,
        )
        db.session.add(new_pinteraction)
        
        # Deduct PInteraction balance
        current_user.pinteraction_balance = (current_user.pinteraction_balance or 0) - 1
        
        # Calculate and apply rewards
        tier_rewards = _calculate_resource_gain(
            action_type="PInteraction",
            play_seconds=1,
            listener=current_user,
            creator=target_user
        )
        
        listener_rewards = {k: float(v) for k, v in tier_rewards["listener"].items()}
        creator_rewards = {k: float(v) for k, v in tier_rewards["creator"].items()}
        
        # Apply rewards
        current_user.fuel_balance = (current_user.fuel_balance or 0) + listener_rewards.get("fuel", 0)
        current_user.gas_balance = (current_user.gas_balance or 0) + listener_rewards.get("gas", 0)
        current_user.mccc_balance = (current_user.mccc_balance or 0) + listener_rewards.get("mccc", 0)
        
        target_user.fuel_balance = (target_user.fuel_balance or 0) + creator_rewards.get("fuel", 0)
        target_user.gas_balance = (target_user.gas_balance or 0) + creator_rewards.get("gas", 0)
        target_user.mccc_balance = (target_user.mccc_balance or 0) + creator_rewards.get("mccc", 0)
        
        # Create notification
        create_notification(
            user_id=to_user_id,
            notif_type='mindblown',
            message=f"🤯 {current_user.username} is mindblown by you! 🤯",
            message2=(
                f"🤑 You received {format_signed(creator_rewards.get('mccc', 0))} McCC 💎, "
                f"{format_signed(creator_rewards.get('fuel', 0))} FUEL ⛽, "
                f"{format_signed(creator_rewards.get('gas', 0))} GAS 🛢️ from this mindblown."
            )
        )
        
        safe_commit(db.session)

        try:
            _record_pia_blockchain(
                "mindblown",
                current_user,
                target_user,
                emoji="🧠",
                tx_payload={
                    "activist_fuel": listener_rewards.get("fuel", 0),
                    "activist_gas": listener_rewards.get("gas", 0),
                    "activist_mccc": listener_rewards.get("mccc", 0),
                    "creator_fuel": creator_rewards.get("fuel", 0),
                    "creator_gas": creator_rewards.get("gas", 0),
                    "creator_mccc": creator_rewards.get("mccc", 0),
                    "McCC": creator_rewards.get("mccc", 0),
                    "FUEL": listener_rewards.get("fuel", 0),
                    "GAS": listener_rewards.get("gas", 0),
                    "PIA": -1,
                    "TIA": 0,
                    "interaction": "mindblown",
                    "emoji": "🧠",
                },
                total_mccc=abs(listener_rewards.get("mccc", 0)) + abs(creator_rewards.get("mccc", 0)),
                total_fuel=abs(listener_rewards.get("fuel", 0)) + abs(creator_rewards.get("fuel", 0)),
                total_gas=abs(listener_rewards.get("gas", 0)) + abs(creator_rewards.get("gas", 0)),
            )
        except Exception as chain_exc:
            logger.exception("PIA blockchain recording failed for mindblown: %s", chain_exc)
        
        return jsonify({"success": "Mindblown sent successfully!"})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to send mindblown'}), 500


@profile_interactions_bp.route("/collabwish/<int:to_user_id>", methods=["POST"])
@interaction_limit_required("collabwish")
@login_required
def send_collabwish(to_user_id):
    """Send a collabwish interaction to another user."""
    try:
        # Validate target user
        target_user = db.session.get(User, to_user_id)
        if not target_user or target_user.is_deleted:
            return jsonify({'error': 'User not found'}), 404
            
        if target_user.id == current_user.id:
            return jsonify({'error': 'Cannot collabwish yourself'}), 400
            
        # Create PInteraction
        new_pinteraction = PInteraction(
            user_id=current_user.id,
            target_user_id=to_user_id,
            interaction_type='collabwish',
            timestamp=datetime.utcnow(),
            pinteraction_count=1,
        )
        db.session.add(new_pinteraction)
        
        # Deduct PInteraction balance
        current_user.pinteraction_balance = (current_user.pinteraction_balance or 0) - 1
        
        # Apply rewards (similar to mindblown)
        tier_rewards = _calculate_resource_gain(
            action_type="PInteraction",
            play_seconds=1,
            listener=current_user,
            creator=target_user
        )
        
        listener_rewards = {k: float(v) for k, v in tier_rewards["listener"].items()}
        creator_rewards = {k: float(v) for k, v in tier_rewards["creator"].items()}
        
        # Apply rewards
        current_user.fuel_balance = (current_user.fuel_balance or 0) + listener_rewards.get("fuel", 0)
        current_user.gas_balance = (current_user.gas_balance or 0) + listener_rewards.get("gas", 0)
        current_user.mccc_balance = (current_user.mccc_balance or 0) + listener_rewards.get("mccc", 0)
        
        target_user.fuel_balance = (target_user.fuel_balance or 0) + creator_rewards.get("fuel", 0)
        target_user.gas_balance = (target_user.gas_balance or 0) + creator_rewards.get("gas", 0)
        target_user.mccc_balance = (target_user.mccc_balance or 0) + creator_rewards.get("mccc", 0)
        
        # Create notification
        create_notification(
            user_id=to_user_id,
            notif_type='collabwish',
            message=f"🤝 {current_user.username} wants to collaborate with you! 🤝",
            message2=(
                f"🤑 You received {format_signed(creator_rewards.get('mccc', 0))} McCC 💎, "
                f"{format_signed(creator_rewards.get('fuel', 0))} FUEL ⛽, "
                f"{format_signed(creator_rewards.get('gas', 0))} GAS 🛢️ from this collabwish."
            )
        )
        
        safe_commit(db.session)
        log_track_event("pinteraction.sent", interaction_type="collabwish", from_user_id=current_user.id, to_user_id=to_user_id)
        try:
            _record_pia_blockchain(
                "collabwish",
                current_user,
                target_user,
                emoji="🤝",
                tx_payload={
                    "activist_fuel": listener_rewards.get("fuel", 0),
                    "activist_gas": listener_rewards.get("gas", 0),
                    "activist_mccc": listener_rewards.get("mccc", 0),
                    "creator_fuel": creator_rewards.get("fuel", 0),
                    "creator_gas": creator_rewards.get("gas", 0),
                    "creator_mccc": creator_rewards.get("mccc", 0),
                    "McCC": creator_rewards.get("mccc", 0),
                    "FUEL": listener_rewards.get("fuel", 0),
                    "GAS": listener_rewards.get("gas", 0),
                    "PIA": -1,
                    "TIA": 0,
                    "interaction": "collabwish",
                    "emoji": "🤝",
                },
                total_mccc=abs(listener_rewards.get("mccc", 0)) + abs(creator_rewards.get("mccc", 0)),
                total_fuel=abs(listener_rewards.get("fuel", 0)) + abs(creator_rewards.get("fuel", 0)),
                total_gas=abs(listener_rewards.get("gas", 0)) + abs(creator_rewards.get("gas", 0)),
            )
        except Exception as chain_exc:
            logger.exception("PIA blockchain recording failed for collabwish: %s", chain_exc)
        return jsonify({"success": "Collab wish sent!"})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': 'Failed to send collabwish'}), 500


@profile_interactions_bp.route('/pinteraction/<string:interaction_type>', methods=['POST'])
@profile_interactions_bp.route('/pinteraction/<string:interaction_type>/<int:user_id>', methods=['POST'])
@login_required
def pinteraction_user_route(interaction_type, user_id=None):
    """Handle personal interactions between users"""
    valid_interactions = {
        'stalk', 'hugg', 'promote', 'favourite', 'inspire',
        'mentor', 'send_gift', 'propose_trade', 'collab_request', 'remix_request',
        'peek', 'mindblown'
    }

    PINTERACTION_EMOJIS = {
        'favourite': '⭐', 'stalk': '🕵️‍♂️', 'hugg': '🤗', 'promote': '📢',
        'inspire': '💡', 'send_gift': '🎁', 'mentor': '🧙‍♂️', 'peek': '🍬',
        'mindblown': '🧠', 'collab_request': '🤝', 'remix_request': '🎛️',
        'propose_trade': '💱',
    }
    emoji = PINTERACTION_EMOJIS.get(interaction_type, '')

    if interaction_type not in valid_interactions:
        return jsonify({'error': 'Invalid interaction type'}), 400

    if user_id is None:
        data = request.get_json() if request.is_json else request.form
        user_id = data.get('user_id')

    if not user_id:
        return jsonify({'error': 'User ID is required'}), 400

    try:
        user_id = int(user_id)
    except (TypeError, ValueError):
        return jsonify({'error': 'Invalid user ID'}), 400

    if user_id == current_user.id:
        return jsonify({'error': 'Cannot perform interaction on yourself'}), 400

    if interaction_type in ("collab_request", "remix_request"):
        try:
            from musicchain.core.eligibility_engine import assert_can_collab

            assert_can_collab(current_user)
        except PermissionError as exc:
            return jsonify({"error": str(exc)}), 403
        except Exception:
            pass

    target_user = db.session.get(User, user_id)
    if not target_user:
        return jsonify({'error': 'Target user not found'}), 404

    # Normalize balances to 0.0 if None
    for usr in (current_user, target_user):
        for field in ["mccc_balance", "fuel_balance", "gas_balance"]:
            val = getattr(usr, field, None)
            if val is None:
                setattr(usr, field, 0.0)

    # Check available balances
    if current_user.fuel_balance <= 0.0035:
        return jsonify({'error': 'Not enough FUEL available'}), 400
    if target_user.gas_balance <= 0.0028:
        return jsonify({'error': 'Creator has not enough GAS available'}), 400
    if current_user.pinteraction_balance <= 0:
        return jsonify({'error': 'Not enough pinteractions available'}), 400

    # Prevent duplicate interactions
    existing = db.session.query(PInteraction).filter_by(
        user_id=current_user.id,
        target_user_id=user_id,
        interaction_type=interaction_type
    ).first()
    if existing:
        return jsonify({'error': f'Already doing this {interaction_type}.'}), 400

    # Deduct one PIA
    current_user.pinteraction_balance -= 1

    # Create PInteraction record
    new_pinteraction = PInteraction(
        user_id=current_user.id,
        target_user_id=user_id,
        interaction_type=interaction_type,
        timestamp=utc_now_naive(),
        pinteraction_count=1,
    )
    db.session.add(new_pinteraction)

    flows = apply_pinteraction_economics(current_user, target_user, interaction_type)
    reward = flows["reward"]

    if not safe_commit(db.session):
        logger.error("PIA commit failed for %s -> user %s", interaction_type, user_id)
        return jsonify({'error': 'Failed to save interaction'}), 500

    try:
        from routes.scoreboard.daily_aggregation import invalidate_scoreboard_daily_cache
        invalidate_scoreboard_daily_cache()
    except Exception:
        pass

    run_shadow_thermodynamic_pair(
        actor_user_id=current_user.id,
        target_user_id=user_id,
        event_type=f"pia_{interaction_type}",
        actor_rewards=flows.get("sender_costs"),
        target_rewards=flows.get("receiver_rewards") or reward,
        extra_event_data={"interaction_type": interaction_type},
    )

    def _has_pinteraction(itype):
        return db.session.query(PInteraction).filter_by(
            user_id=current_user.id,
            target_user_id=user_id,
            interaction_type=itype,
        ).first() is not None

    def _has_user_stalk():
        return UserStalk.query.filter_by(user_id=current_user.id, target_user_id=user_id).first() is not None

    def _ensure_user_stalk():
        if not UserStalk.query.filter_by(user_id=current_user.id, target_user_id=user_id).first():
            db.session.add(UserStalk(
                user_id=current_user.id,
                target_user_id=user_id,
                timestamp=utc_now_naive(),
            ))

    def _ensure_follow_relation():
        if not UserFollower.query.filter_by(
            profile_follower_id=current_user.id,
            profile_followed_id=user_id,
        ).first():
            db.session.add(UserFollower(
                profile_follower_id=current_user.id,
                profile_followed_id=user_id,
                timestamp=utc_now_naive(),
            ))

    follow_created = False
    has_favourite = (
        _has_pinteraction('favourite')
        or interaction_type == 'favourite'
    )
    has_stalk = (
        _has_pinteraction('stalk')
        or _has_user_stalk()
        or interaction_type == 'stalk'
    )

    if interaction_type == 'stalk':
        _ensure_user_stalk()

    if has_favourite and has_stalk:
        _ensure_follow_relation()
        safe_commit(db.session)
        follow_created = True

    if follow_created:
        create_notification(
            user_id=user_id,
            track_id=None,
            notif_type='follow',
            message=f"{emoji} {current_user.username} is now following you.",
        )
        try:
            from musicchain.core.discovery_events import consider_followup_discovery

            consider_followup_discovery(
                db.session,
                listener_id=int(current_user.id),
                creator_id=int(user_id),
                track_id=0,
                trigger="follow",
            )
        except Exception:
            current_app.logger.debug(
                "successful_discovery profile-follow emit skipped",
                exc_info=True,
            )

    try:
        group_key = f"profile_{target_user.id}_{interaction_type}"
        recent_window = utc_now_naive() - timedelta(hours=12)
        with db.session.no_autoflush:
            existing_notif = Notification.query.filter(
                and_(
                    Notification.user_id == target_user.id,
                    Notification.group_key == group_key,
                    Notification.timestamp >= recent_window,
                    Notification.is_read == False,
                )
            ).first()

        if existing_notif:
            existing_notif.count += 1
            existing_notif.timestamp = utc_now_naive()
        else:
            db.session.add(Notification(
                user_id=target_user.id,
                notif_type=interaction_type,
                message=f"{emoji} {current_user.username} sent you the {interaction_type} PInteraction! {emoji}",
                message2=(
                    f"🤑 You received {format_signed(reward['mccc'])} McCC 💎, "
                    f"{format_signed(reward['fuel'])} FUEL ⛽, "
                    f"{format_signed(reward['gas'])} GAS 🛢️."
                ),
                group_key=group_key,
                timestamp=utc_now_naive(),
            ))

        sender_costs = flows.get("sender_costs") or {}
        own_group_key = f"profile_own_{current_user.id}_{target_user.id}_{interaction_type}"
        with db.session.no_autoflush:
            existing_own_notif = Notification.query.filter(
                and_(
                    Notification.user_id == current_user.id,
                    Notification.group_key == own_group_key,
                    Notification.timestamp >= recent_window,
                    Notification.is_read == False,
                )
            ).first()
        if existing_own_notif:
            existing_own_notif.count += 1
            existing_own_notif.timestamp = utc_now_naive()
        else:
            db.session.add(Notification(
                user_id=current_user.id,
                notif_type=f"{interaction_type}_own",
                message=f"{emoji} You sent {interaction_type} PInteraction to {target_user.username}! {emoji}",
                message2=(
                    f"🤑 Net delta: {format_signed(sender_costs.get('mccc', 0))} McCC 💎, "
                    f"{format_signed(sender_costs.get('fuel', 0))} FUEL ⛽, "
                    f"{format_signed(sender_costs.get('gas', 0))} GAS 🛢️."
                ),
                group_key=own_group_key,
                timestamp=utc_now_naive(),
            ))
        safe_commit(db.session)
    except Exception as notif_exc:
        logger.error("PIA notification creation failed: %s", notif_exc)

    tx_payload = build_pinteraction_tx_payload(interaction_type, emoji=emoji)
    try:
        _record_pia_blockchain(
            interaction_type,
            current_user,
            target_user,
            emoji=emoji,
            tx_payload=tx_payload,
            total_mccc=flows["total_mccc"],
            total_fuel=flows["total_fuel"],
            total_gas=flows["total_gas"],
        )
        safe_commit(db.session)
    except Exception as chain_exc:
        logger.exception("PIA blockchain recording failed for %s: %s", interaction_type, chain_exc)

    success_text = f'{interaction_type} interaction completed'
    return jsonify({
        'success': True,
        'message': f'{emoji} {success_text}'.strip(),
        'emoji': emoji,
        'fuel_balance': float(current_user.fuel_balance),
        'gas_balance': float(current_user.gas_balance),
    })


@profile_interactions_bp.route("/cuddle/<int:to_user_id>", methods=["POST"])
@interaction_limit_required("cuddle")
@login_required
def send_hugg(to_user_id):
    """Send a cuddle interaction to another user."""
    try:
        from_user_id = current_user.id
        
        # Validate target user
        to_user = db.session.get(User, to_user_id)
        if not to_user:
            return jsonify({'error': 'User not found'}), 404
        
        # Prevent self-interaction
        if from_user_id == to_user_id:
            return jsonify({'error': 'Cannot interact with yourself'}), 400
        
        # ECVM authoritative mutation
        try:
            rewards = _commit_profile_interaction('cuddle', current_user, to_user)
        except ValueError:
            return jsonify({'error': 'Insufficient resources'}), 400
        
        # Record PIA
        interaction = _add_pinteraction_record(current_user, to_user, 'cuddle')
        if (current_user.pinteraction_balance or 0) > 0:
            current_user.pinteraction_balance -= 1
        
        if not safe_commit(db.session):
            logger.error("PIA commit failed for cuddle -> user %s", to_user_id)
            return jsonify({'error': 'Failed to save interaction'}), 500

        listener_rewards = {k: float(v) for k, v in rewards["listener"].items()}
        creator_rewards = {k: float(v) for k, v in rewards["creator"].items()}
        create_notification(
            user_id=to_user_id,
            notif_type='cuddled',
            message=f"🤗 {current_user.username} sent you a cuddle! 🤗",
            message2=(
                f"🤑 You received {format_signed(creator_rewards.get('mccc', 0))} McCC 💎, "
                f"{format_signed(creator_rewards.get('fuel', 0))} FUEL ⛽, "
                f"{format_signed(creator_rewards.get('gas', 0))} GAS 🛢️ from this cuddle."
            ),
        )
        try:
            _record_pia_blockchain(
                "cuddle",
                current_user,
                to_user,
                emoji="🤗",
                tx_payload={
                    "activist_fuel": listener_rewards.get("fuel", 0),
                    "activist_gas": listener_rewards.get("gas", 0),
                    "activist_mccc": listener_rewards.get("mccc", 0),
                    "creator_fuel": creator_rewards.get("fuel", 0),
                    "creator_gas": creator_rewards.get("gas", 0),
                    "creator_mccc": creator_rewards.get("mccc", 0),
                    "McCC": creator_rewards.get("mccc", 0),
                    "FUEL": listener_rewards.get("fuel", 0),
                    "GAS": listener_rewards.get("gas", 0),
                    "PIA": -1,
                    "TIA": 0,
                    "interaction": "cuddle",
                    "emoji": "🤗",
                },
                total_mccc=abs(listener_rewards.get("mccc", 0)) + abs(creator_rewards.get("mccc", 0)),
                total_fuel=abs(listener_rewards.get("fuel", 0)) + abs(creator_rewards.get("fuel", 0)),
                total_gas=abs(listener_rewards.get("gas", 0)) + abs(creator_rewards.get("gas", 0)),
            )
        except Exception as chain_exc:
            logger.exception("PIA blockchain recording failed for cuddle: %s", chain_exc)
        
        # Log the interaction
        log_track_event("pinteraction.sent", 
                       interaction_type="cuddle", 
                       from_user_id=from_user_id, 
                       to_user_id=to_user_id)
        
        return jsonify({
            'success': True,
            'message': 'Cuddle sent successfully!',
            'interaction_id': interaction.id
        })
        
    except Exception as e:
        logger.error(f"Error sending cuddle: {str(e)}")
        db.session.rollback()
        return jsonify({'error': 'Failed to send cuddle'}), 500


@profile_interactions_bp.route("/boost/<int:to_user_id>", methods=["POST"])
@interaction_limit_required("boost")
@login_required
def send_boost(to_user_id):
    """Send a boost interaction to another user."""
    try:
        from_user_id = current_user.id
        
        # Validate target user
        to_user = db.session.get(User, to_user_id)
        if not to_user:
            return jsonify({'error': 'User not found'}), 404
        
        # Prevent self-interaction
        if from_user_id == to_user_id:
            return jsonify({'error': 'Cannot interact with yourself'}), 400
        
        # ECVM authoritative mutation
        try:
            rewards = _commit_profile_interaction('boost', current_user, to_user)
        except ValueError:
            return jsonify({'error': 'Insufficient resources'}), 400
        
        # Record PIA
        interaction = _add_pinteraction_record(current_user, to_user, 'boost')
        if (current_user.pinteraction_balance or 0) > 0:
            current_user.pinteraction_balance -= 1
        
        if not safe_commit(db.session):
            logger.error("PIA commit failed for boost -> user %s", to_user_id)
            return jsonify({'error': 'Failed to save interaction'}), 500

        listener_rewards = {k: float(v) for k, v in rewards["listener"].items()}
        creator_rewards = {k: float(v) for k, v in rewards["creator"].items()}
        create_notification(
            user_id=to_user_id,
            notif_type='boosted',
            message=f"🚀 {current_user.username} boosted you! 🚀",
            message2=(
                f"🤑 You received {format_signed(creator_rewards.get('mccc', 0))} McCC 💎, "
                f"{format_signed(creator_rewards.get('fuel', 0))} FUEL ⛽, "
                f"{format_signed(creator_rewards.get('gas', 0))} GAS 🛢️ from this boost."
            ),
        )
        try:
            _record_pia_blockchain(
                "boost",
                current_user,
                to_user,
                emoji="📢",
                tx_payload={
                    "activist_fuel": listener_rewards.get("fuel", 0),
                    "activist_gas": listener_rewards.get("gas", 0),
                    "activist_mccc": listener_rewards.get("mccc", 0),
                    "creator_fuel": creator_rewards.get("fuel", 0),
                    "creator_gas": creator_rewards.get("gas", 0),
                    "creator_mccc": creator_rewards.get("mccc", 0),
                    "McCC": creator_rewards.get("mccc", 0),
                    "FUEL": listener_rewards.get("fuel", 0),
                    "GAS": listener_rewards.get("gas", 0),
                    "PIA": -1,
                    "TIA": 0,
                    "interaction": "boost",
                    "emoji": "📢",
                },
                total_mccc=abs(listener_rewards.get("mccc", 0)) + abs(creator_rewards.get("mccc", 0)),
                total_fuel=abs(listener_rewards.get("fuel", 0)) + abs(creator_rewards.get("fuel", 0)),
                total_gas=abs(listener_rewards.get("gas", 0)) + abs(creator_rewards.get("gas", 0)),
            )
        except Exception as chain_exc:
            logger.exception("PIA blockchain recording failed for boost: %s", chain_exc)
        
        # Log the interaction
        log_track_event("pinteraction.sent", 
                       interaction_type="boost", 
                       from_user_id=from_user_id, 
                       to_user_id=to_user_id)
        
        return jsonify({
            'success': True,
            'message': 'Boost sent successfully!',
            'interaction_id': interaction.id
        })
        
    except Exception as e:
        logger.error(f"Error sending boost: {str(e)}")
        db.session.rollback()
        return jsonify({'error': 'Failed to send boost'}), 500


@profile_interactions_bp.route("/peek/<int:to_user_id>", methods=["POST"])
@interaction_limit_required("peek")
@login_required
def send_peek(to_user_id):
    """Send a peek interaction to another user."""
    try:
        from_user_id = current_user.id
        
        # Validate target user
        to_user = db.session.get(User, to_user_id)
        if not to_user:
            return jsonify({'error': 'User not found'}), 404
        
        # Prevent self-interaction
        if from_user_id == to_user_id:
            return jsonify({'error': 'Cannot interact with yourself'}), 400
        
        # ECVM authoritative mutation
        try:
            rewards = _commit_profile_interaction('peek', current_user, to_user)
        except ValueError:
            return jsonify({'error': 'Insufficient resources'}), 400
        
        # Record PIA
        interaction = _add_pinteraction_record(current_user, to_user, 'peek')
        if (current_user.pinteraction_balance or 0) > 0:
            current_user.pinteraction_balance -= 1
        
        if not safe_commit(db.session):
            logger.error("PIA commit failed for peek -> user %s", to_user_id)
            return jsonify({'error': 'Failed to save interaction'}), 500

        listener_rewards = {k: float(v) for k, v in rewards["listener"].items()}
        creator_rewards = {k: float(v) for k, v in rewards["creator"].items()}
        create_notification(
            user_id=to_user_id,
            notif_type='peeked',
            message=f"👀 {current_user.username} peeked at you! 👀",
            message2=(
                f"🤑 You received {format_signed(creator_rewards.get('mccc', 0))} McCC 💎, "
                f"{format_signed(creator_rewards.get('fuel', 0))} FUEL ⛽, "
                f"{format_signed(creator_rewards.get('gas', 0))} GAS 🛢️ from this peek."
            ),
        )
        try:
            _record_pia_blockchain(
                "peek",
                current_user,
                to_user,
                emoji="🍬",
                tx_payload={
                    "activist_fuel": listener_rewards.get("fuel", 0),
                    "activist_gas": listener_rewards.get("gas", 0),
                    "activist_mccc": listener_rewards.get("mccc", 0),
                    "creator_fuel": creator_rewards.get("fuel", 0),
                    "creator_gas": creator_rewards.get("gas", 0),
                    "creator_mccc": creator_rewards.get("mccc", 0),
                    "McCC": creator_rewards.get("mccc", 0),
                    "FUEL": listener_rewards.get("fuel", 0),
                    "GAS": listener_rewards.get("gas", 0),
                    "PIA": -1,
                    "TIA": 0,
                    "interaction": "peek",
                    "emoji": "🍬",
                },
                total_mccc=abs(listener_rewards.get("mccc", 0)) + abs(creator_rewards.get("mccc", 0)),
                total_fuel=abs(listener_rewards.get("fuel", 0)) + abs(creator_rewards.get("fuel", 0)),
                total_gas=abs(listener_rewards.get("gas", 0)) + abs(creator_rewards.get("gas", 0)),
            )
        except Exception as chain_exc:
            logger.exception("PIA blockchain recording failed for peek: %s", chain_exc)
        
        # Log the interaction
        log_track_event("pinteraction.sent", 
                       interaction_type="peek", 
                       from_user_id=from_user_id, 
                       to_user_id=to_user_id)
        
        return jsonify({
            'success': True,
            'message': 'Peek sent successfully!',
            'interaction_id': interaction.id
        })
        
    except Exception as e:
        logger.error(f"Error sending peek: {str(e)}")
        db.session.rollback()
        return jsonify({'error': 'Failed to send peek'}), 500


@profile_interactions_bp.route('/<int:user_id>', methods=['POST'])
@login_required
def interact_with_user(user_id):
    """Generic user interaction endpoint."""
    try:
        # Get interaction type and validate it
        interaction_type = request.form.get('interaction_type')
        if not interaction_type:
            return jsonify({'error': 'Interaction type is required'}), 400
        
        # Validate interaction type
        valid_interactions = ['cuddle', 'boost', 'peek', 'mindblown', 'collabwish']
        if interaction_type not in valid_interactions:
            return jsonify({'error': 'Invalid interaction type'}), 400
        
        # Delegate to specific interaction handler
        if interaction_type == 'cuddle':
            return send_hugg(user_id)
        elif interaction_type == 'boost':
            return send_boost(user_id)
        elif interaction_type == 'peek':
            return send_peek(user_id)
        elif interaction_type == 'mindblown':
            return send_mindblown(user_id)
        elif interaction_type == 'collabwish':
            return send_collabwish(user_id)
        
    except Exception as e:
        logger.error(f"Error in generic interaction: {str(e)}")
        return jsonify({'error': 'Failed to process interaction'}), 500


@profile_interactions_bp.route('/follow_user/<int:followed_id>', methods=['POST'])
@login_required
def follow_user_route(followed_id):
    """Profile follow/unfollow (UserFollower), legacy monolith path via alias."""
    action = request.form.get('action') or (request.get_json(silent=True) or {}).get('action', 'follow')
    followed_user = db.session.get(User, followed_id)
    if not followed_user or followed_user.is_deleted:
        return jsonify({'success': False, 'message': 'User not found'}), 404

    if followed_id == current_user.id:
        return jsonify({'success': False, 'message': 'Cannot follow yourself'}), 400

    existing = UserFollower.query.filter_by(
        profile_follower_id=current_user.id,
        profile_followed_id=followed_id,
    ).first()

    if action == 'follow':
        if existing:
            return jsonify({'success': False, 'message': 'Already following.'})
        db.session.add(UserFollower(
            profile_follower_id=current_user.id,
            profile_followed_id=followed_id,
            timestamp=utc_now_naive(),
        ))
        if not safe_commit(db.session):
            return jsonify({'success': False, 'message': 'Failed to save follow'}), 500
        return jsonify({'success': True, 'message': 'Followed successfully.'})

    if action == 'unfollow':
        if not existing:
            return jsonify({'success': False, 'message': 'Not following.'})
        db.session.delete(existing)
        if not safe_commit(db.session):
            return jsonify({'success': False, 'message': 'Failed to save unfollow'}), 500
        return jsonify({'success': True, 'message': 'Unfollowed successfully.'})

    return jsonify({'success': False, 'message': 'Invalid action.'}), 400


def register_profile_interaction_routes(app):
    """Register profile interaction routes with the Flask app."""
    if profile_interactions_bp.name in app.blueprints:
        return
    app.register_blueprint(profile_interactions_bp, url_prefix='/interact')
