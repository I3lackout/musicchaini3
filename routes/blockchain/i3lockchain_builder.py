"""Build unified I3lockchain explorer context (ported from app_monolith)."""
import json
import logging
from datetime import datetime
from decimal import Decimal

from sqlalchemy import func, or_

from extensions import db
from datetime_utils import utc_now_naive
from dateutil.parser import parse as parse_dt
from i3_blockchain_pipeline import (
    I3Block,
    I3MainBlock,
    I3SubBlock,
    ITCSubBlock,
    ITC_BLOCKS_PER_MAIN_BLOCK,
    consolidate_min_hidden_subblocks,
)
from routes.blockchain.i3_db_compat import normalize_json_id_list, safe_query_all
from blockchain_models import (
    ActionBlock,
    BlockModel,
    MusicChain,
    TransactionModel,
)

logger = logging.getLogger(__name__)

GENESIS_BLOCK_TYPES = {
    "genesis",
    "genesis pentablock",
    "genesis itcblock",
    "pentablock-genesis",
    "itc-genesis",
}
GENESIS_INDICES = {0, 1, 2}


def _is_track_chain_block_type(block_type) -> bool:
    """Track-Blockchain blocks belong on /trackblockchain — not I3lockchain."""
    bt = (block_type or "").strip().lower()
    if not bt:
        return False
    if bt == "trackblock":
        return True
    return bt.startswith("track_")


def _is_user_chain_block_type(block_type) -> bool:
    """User-Chain blocks belong on /userchain — not I3lockchain."""
    bt = (block_type or "").strip().lower()
    if not bt:
        return False
    if bt == "userblock":
        return True
    if bt.startswith("user_") or bt.startswith("user-"):
        return True
    return False


def _is_excluded_chain_block_type(block_type) -> bool:
    """Blocks that belong on dedicated chain explorers, not I3lockchain."""
    return _is_track_chain_block_type(block_type) or _is_user_chain_block_type(block_type)


def _blockmodel_not_track_chain_filter():
    """SQLAlchemy filter: exclude BlockModel rows mirrored from Track-Blockchain."""
    normalized = func.lower(func.coalesce(BlockModel.block_type, ""))
    return ~or_(normalized == "trackblock", normalized.like("track_%"))


def _blockmodel_not_user_chain_filter():
    """SQLAlchemy filter: exclude BlockModel rows mirrored from User-Chain."""
    normalized = func.lower(func.coalesce(BlockModel.block_type, ""))
    return ~or_(
        normalized == "userblock",
        normalized.like("user_%"),
        normalized.like("user-%"),
    )


def _blockmodel_i3lockchain_filter():
    """Exclude track- and user-chain BlockModel rows from I3lockchain."""
    return _blockmodel_not_track_chain_filter() & _blockmodel_not_user_chain_filter()


def _is_genesis_block(block):
    if block.get("index") in GENESIS_INDICES and block.get("block_type") in GENESIS_BLOCK_TYPES:
        return True
    if block.get("index") in GENESIS_INDICES and block.get("block_type") in ("genesis", "pentablock-genesis", "itc-genesis"):
        return True
    return block.get("index") in GENESIS_INDICES


def _payload_as_dict(payload):
    if isinstance(payload, dict):
        return payload
    if isinstance(payload, str):
        try:
            parsed = json.loads(payload)
            return parsed if isinstance(parsed, dict) else {}
        except Exception:
            return {}
    return {}


def _normalize_chain_effects_list(raw) -> list:
    """Return a list of effect dicts for template iteration (never a bare mapping)."""
    if raw is None:
        return []

    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except Exception:
            return []

    if isinstance(raw, list):
        return [item for item in raw if isinstance(item, dict)]
    if isinstance(raw, dict):
        effects = raw.get("effects")
        if isinstance(effects, list):
            return [item for item in effects if isinstance(item, dict)]
    return []


def parse_transactions_json(raw) -> list:
    """Parse transactions_json column into list of transaction dicts."""
    if not raw:
        return []
    if isinstance(raw, list):
        return [item for item in raw if isinstance(item, dict)]
    if isinstance(raw, dict):
        txs = raw.get("transactions")
        if isinstance(txs, list):
            return [item for item in txs if isinstance(item, dict)]
        return [raw]
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                return [item for item in parsed if isinstance(item, dict)]
            if isinstance(parsed, dict):
                txs = parsed.get("transactions")
                if isinstance(txs, list):
                    return [item for item in txs if isinstance(item, dict)]
                return [parsed]
        except Exception:
            return []
    return []


def _flatten_payload_for_search(payload) -> list[str]:
    chunks: list[str] = []
    for key, val in _payload_as_dict(payload).items():
        if val is None or val == "":
            continue
        if isinstance(val, (dict, list)):
            try:
                chunks.append(json.dumps(val, ensure_ascii=False))
            except Exception:
                chunks.append(str(val))
        else:
            chunks.append(str(val))
    return chunks


def normalize_subblock_ids(raw_ids):
    if not raw_ids:
        return []

    if isinstance(raw_ids, list):
        return [int(x) for x in raw_ids if str(x).isdigit()]
    if isinstance(raw_ids, str):
        try:
            return json.loads(raw_ids)
        except Exception:
            return [int(x.strip()) for x in raw_ids.split(",") if x.strip().isdigit()]
    return []



def _parse_action_payload(action_block) -> dict:
    payload = getattr(action_block, "payload_json", None) or {}
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except Exception:
            payload = {}
    return payload if isinstance(payload, dict) else {}


def _fetch_action_block_transactions(action_block) -> list:
    """Load real reward txs for an ActionBlock (never pentablock listen txs by block_id)."""
    from datetime import timedelta

    payload = _parse_action_payload(action_block)
    atype = getattr(action_block, "action_type", None)

    if atype == "SEED_NODE_VALIDATED":
        invitation_id = payload.get("invitation_id")
        invitee_id = payload.get("invitee_id")
        inviter_id = payload.get("inviter_id")
        user_ids = [int(x) for x in (invitee_id, inviter_id) if x is not None]

        q = TransactionModel.query.filter(
            or_(
                TransactionModel.tx_type.like("reward_network_node_validated_%"),
                TransactionModel.tx_type.like("reward_network_node_cascade_%"),
            )
        )
        if invitation_id:
            q = q.filter(
                TransactionModel.data.like(f'%"invitation_id": {int(invitation_id)}%')
            )
        elif user_ids and getattr(action_block, "created_at", None):
            window_start = action_block.created_at - timedelta(seconds=60)
            window_end = action_block.created_at + timedelta(seconds=60)
            q = q.filter(
                TransactionModel.user_id.in_(user_ids),
                TransactionModel.timestamp >= window_start,
                TransactionModel.timestamp <= window_end,
            )
        else:
            return []

        return q.order_by(TransactionModel.timestamp.asc()).all()

    try:
        from blockchain_transaction import BlockchainTransaction

        linked = BlockchainTransaction.query.filter(
            or_(
                BlockchainTransaction.data.like(f'%"action_block_id": {int(action_block.id)}%'),
                BlockchainTransaction.data.like(f'%"action_block_id":{int(action_block.id)}%'),
            )
        ).all()
        if linked:
            return linked
    except Exception:
        pass

    return []




PENTABLOCK_CORE_TYPES = {
    "listenings",
    "interactions",
    "generation",
    "daily",
    "daily_and_generation",
    "trades",
    "shop",
    "pentablock-genesis",
    "watchtime",
    "live_session_block",
    "live_session_summary",
    "sia_interaction",
    "live_session",
    "live-session-block",
    "live_session_interaction",
    "advertising",
    "pentablock",
    "exchange-block",
    "aia_exchange",
}


def _search_aliases(block) -> list[str]:
    """Words a person would type that are not always in the raw type string."""
    bt = str(block.get("block_type") or "").strip().lower()
    action = str(block.get("action_type") or "").strip().lower()
    interaction = str(block.get("interaction_type") or "").strip().lower()
    blob = " ".join((bt, action, interaction))
    labels: list[str] = []

    # Pentablock category aliases
    is_penta = (
        bt in PENTABLOCK_CORE_TYPES
        or "pentablock" in bt
        or "pentablock" in blob
        or bool(block.get("is_pentablock"))
        or bool(block.get("pentablock_type"))
        or any(k in bt for k in ("listening", "interaction", "trade", "generation", "shop", "live_session", "watchtime", "exchange"))
    )
    if is_penta:
        labels.extend(["pentablock", "pentablocks", "penta", "pentablock-hash", "pentablock hash"])

    # Upload block category aliases
    if bt in ("upload-block", "action_upload_track") or "upload" in bt or any(k in action for k in ("upload", "update_track", "live_session_save", "boost_track")):
        labels.extend(["upload", "upload block", "upload-block", "upload_block", "uploads"])

    # Action block category aliases
    if bt in ("action-block", "action_block") or any(k in action for k in ("account_delete", "cancel_trading", "session_terminate")):
        labels.extend(["action", "action block", "action-block", "action_block", "actions"])

    # TIA Interactions
    if "tinteraction" in bt or "tinteraction" in blob or any(k in blob for k in ("like", "boost", "follow", "download", "comment")):
        labels.extend(["tia", "tinteraction", "t-interaction", "tia interaction", "track interaction"])
        if "like" in blob:
            labels.extend(["like", "liked", "liking", "track like"])
        if "boost" in blob:
            labels.extend(["boost", "boosted", "boosting", "track boost"])
        if "follow" in blob:
            labels.extend(["follow", "followed", "following", "track follow"])
        if "download" in blob:
            labels.extend(["download", "downloaded", "downloading", "track download"])
        if "comment" in blob:
            labels.extend(["comment", "commented", "commenting", "track comment"])

    # PIA Interactions
    if "pinteraction" in bt or "pinteraction" in blob or any(k in blob for k in ("stalk", "hugg", "favourite", "inspire", "mindblown", "promote", "peek", "mentor", "collab", "remix", "trade_propose", "gift")):
        labels.extend(["pia", "pinteraction", "p-interaction", "pia interaction", "profile interaction"])
        if "stalk" in blob:
            labels.extend(["stalk", "stalked", "stalking"])
        if "hugg" in blob:
            labels.extend(["hugg", "hugged", "hugging", "hug"])
        if "favourite" in blob or "favorite" in blob:
            labels.extend(["favourite", "favorite", "favorited", "favourited"])
        if "inspire" in blob:
            labels.extend(["inspire", "inspired", "inspiration"])
        if "mindblown" in blob:
            labels.extend(["mindblown", "mind-blown", "mind blown"])
        if "promote" in blob:
            labels.extend(["promote", "promoted", "promotion"])
        if "peek" in blob:
            labels.extend(["peek", "peeked", "peeking"])
        if "mentor" in blob:
            labels.extend(["mentor", "mentored", "mentoring"])

    # General Interactions
    if "interaction" in bt or "interaction" in blob or "interactions" in bt:
        labels.extend(["interaction", "interactions"])

    # Governance block category aliases
    if bt == "governance-block" or "governance" in bt or any(k in action for k in ("stake", "unstake", "verification", "membership")):
        labels.extend(["governance", "governance block", "governance-block", "governance_block"])

    # ITC Subblock category aliases
    if bt == "itc-subblock" or "subblock" in bt or "subblock" in blob:
        labels.extend(["itc subblock", "itc-subblock", "itc_subblock", "subblock", "subblocks"])

    # ITC Block category aliases
    if bt in ("itc-block", "itc-genesis", "itc_block") or "itc-block" in bt:
        labels.extend(["itc block", "itc-block", "itc_block", "itc"])

    # I3-Main-Block category aliases
    if bt in ("main-itc-block", "i3-main-block", "i3-block") or "main-block" in bt or "i3-main" in bt:
        labels.extend(["i3 main block", "i3-main-block", "i3_main_block", "main block", "main-block", "main-itc-block"])

    # Genesis block category aliases
    if bt in GENESIS_BLOCK_TYPES or block.get("index") in GENESIS_INDICES:
        labels.extend(["genesis", "genesis block", "genesis-block"])

    if "claim" in blob or "aia_exchange" in blob:
        labels.append("claim")
    if "aia_exchange" in blob:
        labels.extend(["aia exchange", "exchange", "aia_exchange"])

    return labels


def filter_blocks_by_search(blocks, query: str | None):
    """Keep blocks whose search_index contains the query. Empty query returns all."""
    raw_needle = (query or "").strip()
    if not raw_needle:
        return list(blocks)
    needle = raw_needle.lower()
    needle_clean = needle.replace("-", " ").replace("_", " ").strip()

    matched = []
    for block in blocks:
        haystack = str(block.get("search_index") or "").lower()
        block_hash = str(block.get("hash") or "").lower()
        prev_hash = str(block.get("previous_hash") or block.get("prev_hash") or "").lower()
        conf_hash = str(block.get("confirmation_hash") or "").lower()

        # Direct hash or substring match
        if (
            needle in haystack
            or needle in block_hash
            or (len(needle) >= 6 and (needle in prev_hash or needle in conf_hash))
        ):
            matched.append(block)
            continue

        # Normalized punctuation match (e.g. "upload-block" vs "upload block")
        haystack_clean = haystack.replace("-", " ").replace("_", " ")
        if needle_clean in haystack_clean:
            matched.append(block)
            continue

    return matched


def build_i3lockchain_context(page=1, blocks_per_page=None, search_query=None):
    title = "MusicChain - 🧊📎 I3lockchain 📎🧊"

    logging.info("=== I3lockchain_view START ===")
    
    # Pagination settings
    BLOCKS_PER_PAGE = blocks_per_page or 503

    # ----- Step 0: Consolidate hidden I3SubBlocks -----
    def _fetch_hidden_subblocks():
        return (
            I3SubBlock.query
            .outerjoin(ITCSubBlock, ITCSubBlock.pentablock_id == I3SubBlock.id)
            .filter(ITCSubBlock.id.is_(None))
            .order_by(I3SubBlock.id.asc())
            .all()
        )

    hidden_subblocks = safe_query_all(_fetch_hidden_subblocks, "hidden I3SubBlock")
    logging.debug(f"Hidden I3SubBlocks found: {len(hidden_subblocks)}")
    hidden_subblock_ids = [s.id for s in hidden_subblocks]
    if hidden_subblock_ids:
        logging.info(
            "Consolidating hidden subblocks: %d (%s ... %s)",
            len(hidden_subblock_ids),
            hidden_subblock_ids[:5],
            hidden_subblock_ids[-5:],
        )
        try:
            consolidate_min_hidden_subblocks(hidden_subblock_ids)
        except Exception as exc:
            logging.exception("Hidden subblock consolidation failed (non-fatal): %s", exc)
            db.session.rollback()

    # ----- Step 1: Fetch all blocks -----
    with db.session.no_autoflush:
        blocks = (
            BlockModel.query.filter(_blockmodel_i3lockchain_filter())
            .order_by(BlockModel.index.asc())
            .all()
        )
        itc_subblocks = safe_query_all(
            lambda: ITCSubBlock.query.order_by(ITCSubBlock.created_at.asc()).all(),
            "ITCSubBlock",
        )
        i3_blocks = safe_query_all(
            lambda: I3Block.query.order_by(I3Block.created_at.asc()).all(),
            "I3Block",
        )
        main_i3_blocks = safe_query_all(
            lambda: I3MainBlock.query.order_by(I3MainBlock.created_at.asc()).all(),
            "I3MainBlock",
        )
        action_blocks = ActionBlock.query.order_by(ActionBlock.created_at.asc()).all()

    logging.debug(
        "BlockModel count: %s (track/user blocks excluded), ITCSubBlock count: %s, I3Block count: %s, "
        "I3MainBlock count: %s, ActionBlock count: %s",
        len(blocks),
        len(itc_subblocks),
        len(i3_blocks),
        len(main_i3_blocks),
        len(action_blocks),
    )

    # ----- Step 1a: Batch-prefetch related rows -----
    # The explorer used to run one transaction query per block (N+1), which made
    # /I3lockchain take ~10s+ once the chain grew. Fetch them in one go instead.
    block_ids = [getattr(b, "id", None) for b in blocks if getattr(b, "id", None) is not None]
    tx_by_block_id = {}
    tx_prefetch_ok = True
    if block_ids:
        try:
            for tx in TransactionModel.query.filter(
                TransactionModel.block_id.in_(block_ids)
            ).all():
                tx_by_block_id.setdefault(tx.block_id, []).append(tx)
        except Exception as exc:
            logging.exception("Batch transaction prefetch failed (non-fatal): %s", exc)
            db.session.rollback()
            tx_prefetch_ok = False

    # ----- Step 1b: Pending subblocks -----
    used_ids = set()
    for b in i3_blocks:
        subblock_ids = normalize_subblock_ids(getattr(b, "subblock_ids", []))
        if isinstance(subblock_ids, str):
            try:
                subblock_ids = json.loads(subblock_ids)
            except Exception as e:
                logging.warning(f"Failed to parse subblock_ids for I3Block {b.id}: {e}")
                subblock_ids = []
        if not isinstance(subblock_ids, list):
            subblock_ids = []
        used_ids.update(int(x) for x in subblock_ids if str(x).isdigit())
    pending_subblocks = [sb for sb in itc_subblocks if sb.id not in used_ids]
    logging.debug(f"Pending ITCSubBlocks: {[sb.id for sb in pending_subblocks]}")

    # ----- Step 2: Helper functions -----
    def safe_timestamp(ts):
        if isinstance(ts, datetime):
            return ts
        try:
            return parse_dt(ts)
        except Exception:
            logging.warning(f"Failed to parse timestamp: {ts}, using UTC now")
            return utc_now_naive()

    def wrap_block(b, block_type="standard", txs=None, extra=None, tx_map=None):
        # Get the hash properly - for genesis blocks, use the actual hash from database
        block_hash = getattr(b, "hash", None)
        if not block_hash or block_hash == f"{block_type}_{getattr(b, 'id', '-')}":
            # Fallback to block_hash if hash is not available or is the fallback value
            block_hash = getattr(b, "block_hash", f"{block_type}_{getattr(b, 'id', '-')}")
        
        # Special handling for genesis blocks to ensure they get proper hash
        if block_type in ['genesis', 'pentablock-genesis', 'itc-genesis']:
            # For genesis blocks, prioritize the database hash
            db_hash = getattr(b, "hash", None)
            if db_hash and len(db_hash) > 20:  # Valid hash should be longer than 20 chars
                block_hash = db_hash
        
        # Get transactions — action/upload/governance blocks must NOT use block_id
        # (ActionBlock.id often collides with pentablock BlockModel ids → wrong listen txs).
        if txs is None:
            if block_type in ['action-block', 'upload-block', 'governance-block']:
                preloaded = getattr(b, 'transactions_rel', None)
                txs = preloaded if preloaded is not None else _fetch_action_block_transactions(b)
            else:
                from blockchain_models import TransactionModel
                block_id = getattr(b, "id", None)
                if tx_map is not None:
                    txs = tx_map.get(block_id, []) if block_id else []
                elif block_id:
                    txs = TransactionModel.query.filter_by(block_id=block_id).all()
                else:
                    txs = []

                # Live session / pentablock blocks may store tx payloads in data JSON
                if not txs:
                    raw_data = getattr(b, "data", None)
                    if raw_data:
                        try:
                            parsed = json.loads(raw_data) if isinstance(raw_data, str) else raw_data
                            if isinstance(parsed, list):
                                txs = parsed
                            elif isinstance(parsed, dict):
                                nested = parsed.get("transactions")
                                if isinstance(nested, list):
                                    txs = nested
                        except Exception as parse_exc:
                            logging.debug("Could not parse block.data for txs: %s", parse_exc)
        
        d = {
            "index": getattr(b, "index", getattr(b, "block_index", getattr(b, "main_index", getattr(b, "id", "-")))),
            "block_type": block_type or "standard",
            "hash": block_hash,
            "timestamp": getattr(b, "timestamp", getattr(b, "created_at", utc_now_naive())),
            "nonce": getattr(b, "nonce", "-"),
            "previous_hash": getattr(b, "previous_hash", "-"),
            "transactions_rel": txs,
        }
        transactions_json = getattr(b, "transactions_json", None)
        if transactions_json is not None:
            d["transactions_json"] = transactions_json
        block_data = getattr(b, "data", None)
        if block_data is not None:
            d["data"] = block_data
        
        # Add ActionBlock / UploadBlock / action_upload_track specific fields
        if block_type in ['action-block', 'upload-block', 'governance-block'] or str(block_type).startswith('action_'):
            payload_json = _payload_as_dict(getattr(b, "payload_json", None))
            chain_effects_raw = getattr(b, "chain_effects_json", None)
            
            action_type_val = getattr(b, "action_type", None)
            actor_uid = getattr(b, "actor_user_id", None)
            target_uid = getattr(b, "target_user_id", None)
            block_num = getattr(b, "block_number", None)
            prev_h = getattr(b, "prev_hash", None)
            conf_h = getattr(b, "confirmation_hash", None)

            # If b is a BlockModel whose data is JSON containing payload / chain_effects
            if getattr(b, "data", None):
                try:
                    parsed_bdata = json.loads(b.data) if isinstance(b.data, str) else b.data
                    if isinstance(parsed_bdata, dict):
                        payload_json = payload_json or _payload_as_dict(parsed_bdata.get("payload"))
                        chain_effects_raw = chain_effects_raw or parsed_bdata.get("chain_effects")
                        action_type_val = action_type_val or parsed_bdata.get("action_type")
                        actor_uid = actor_uid or parsed_bdata.get("actor_user_id")
                        target_uid = target_uid or parsed_bdata.get("target_user_id")
                        block_num = block_num or parsed_bdata.get("actionblock_id") or parsed_bdata.get("block_number")
                        prev_h = prev_h or parsed_bdata.get("previous_confirmation_hash") or parsed_bdata.get("previous_hash")
                        conf_h = conf_h or parsed_bdata.get("confirmation_hash")
                except Exception:
                    pass

            if str(block_type).lower() in ('action_upload_track', 'upload_track') or action_type_val == 'UPLOAD_TRACK':
                d["block_type"] = 'upload-block'

            d.update({
                "action_type": action_type_val,
                "actor_user_id": actor_uid,
                "target_user_id": target_uid,
                "block_number": block_num,
                "prev_hash": prev_h,
                "confirmation_hash": conf_h,
                "payload_json": payload_json or None,
                "chain_effects_json": chain_effects_raw,
                "chain_effects": _normalize_chain_effects_list(chain_effects_raw),
                "block_hash": getattr(b, "block_hash", block_hash),
                "is_irreversible": getattr(b, "is_irreversible", True),
                "color": getattr(b, "color", "gold" if d["block_type"] == "upload-block" else "blue"),
                "ip_address": getattr(b, "ip_address", None),
                "user_agent": getattr(b, "user_agent", None)
            })

        # Enrich interaction pentablocks with detailed interaction_type
        if str(d.get("block_type")).lower() == 'interactions':
            for tx in (txs or []):
                t_type = getattr(tx, "tx_type", None) or (tx.get("tx_type") if isinstance(tx, dict) else "")
                if t_type:
                    if str(t_type).startswith("tinteraction_"):
                        d["interaction_type"] = f"TIA: {str(t_type).replace('tinteraction_', '').title()}"
                        break
                    elif str(t_type).startswith("pinteraction_"):
                        d["interaction_type"] = f"PIA: {str(t_type).replace('pinteraction_', '').title()}"
                        break
                raw_tx_data = getattr(tx, "data", None) or (tx.get("data") if isinstance(tx, dict) else None)
                if raw_tx_data:
                    try:
                        p_data = json.loads(raw_tx_data) if isinstance(raw_tx_data, str) else raw_tx_data
                        if isinstance(p_data, dict) and p_data.get("interaction"):
                            prefix = "TIA" if p_data.get("TIA", 0) else "PIA"
                            d["interaction_type"] = f"{prefix}: {str(p_data['interaction']).title()}"
                            break
                    except Exception:
                        pass
        
        d.update(extra or {})
        d.setdefault("subblocks", [])
        d.setdefault("source_i3_block_ids", [])
        d.setdefault("chain_effects", [])
        d["is_phantom"] = getattr(b, "is_phantom", False)
        logging.debug(f"Wrapped block: {d['block_type']} #{d['index']} (phantom={d['is_phantom']})")
        return d

    unified_blocks = []

    # ----- Step 3: Wrap BlockModel blocks (track/user-chain blocks excluded) -----
    empty_pentablock_count = 0
    for b in blocks:
        if _is_excluded_chain_block_type(getattr(b, "block_type", None)):
            continue
        # Generic "pentablock" rows with no activity are empty shells (phantoms)
        # left behind by the miner. They add no information, so keep them out.
        if (getattr(b, "block_type", "") or "").strip().lower() == "pentablock":
            has_tx = bool(tx_by_block_id.get(getattr(b, "id", None)))
            raw_data = getattr(b, "data", None)
            data_has_tx = False
            if raw_data:
                try:
                    parsed_data = json.loads(raw_data) if isinstance(raw_data, str) else raw_data
                    if isinstance(parsed_data, dict):
                        data_has_tx = bool(parsed_data.get("transactions"))
                    elif isinstance(parsed_data, list):
                        data_has_tx = bool(parsed_data)
                    else:
                        data_has_tx = True
                except (TypeError, ValueError):
                    # Unknown/non-JSON payload: keep the block rather than hide it.
                    data_has_tx = True
            if tx_prefetch_ok and not has_tx and not data_has_tx:
                empty_pentablock_count += 1
                continue
        wrapped = wrap_block(
            b,
            block_type=b.block_type,
            tx_map=tx_by_block_id if tx_prefetch_ok else None,
        )
        unified_blocks.append(wrapped)
        # Debug: Log genesis blocks
        if b.index in [0, 1, 2]:
            _hash_preview = (wrapped.get("hash") or "")[:20]
            logging.debug(
                "Wrapped genesis block %s: type=%s, hash=%s..., index=%s",
                b.index,
                wrapped.get("block_type"),
                _hash_preview,
                wrapped.get("index"),
            )
    if empty_pentablock_count:
        logging.info(
            "Skipped %s empty generic pentablock shell(s) from I3lockchain",
            empty_pentablock_count,
        )

    # ----- Step 3b: Orphan trade_accept transactions (historical, no block_id) -----
    orphan_trades = (
        TransactionModel.query
        .filter(
            TransactionModel.tx_type.in_(("trade_accept",)),
            TransactionModel.block_id.is_(None),
        )
        .order_by(TransactionModel.timestamp.asc())
        .all()
    )
    if orphan_trades:
        logging.info("Wrapping %s orphan trade_accept transactions as synthetic trades blocks", len(orphan_trades))

    for tx in orphan_trades:
        class _OrphanTradeWrapper:
            def __init__(self, transaction):
                self.id = transaction.id
                self.index = transaction.id
                self.timestamp = transaction.timestamp
                self.previous_hash = "-"
                self.proof = "0"
                self.block_type = "trades"
                self.creator_id = transaction.user_id or transaction.from_user
                self.hash = f"trade_orphan_{transaction.id}"
                self.data = transaction.data

        unified_blocks.append(wrap_block(_OrphanTradeWrapper(tx), block_type="trades", txs=[tx]))

    # ----- Step 3c: Orphan listen_summary transactions (historical, no block_id) -----
    orphan_listenings = (
        TransactionModel.query
        .filter(
            TransactionModel.tx_type.in_(("listen_summary",)),
            TransactionModel.block_id.is_(None),
        )
        .order_by(TransactionModel.timestamp.asc())
        .all()
    )
    if orphan_listenings:
        logging.info(
            "Wrapping %s orphan listen_summary transactions as synthetic listenings blocks",
            len(orphan_listenings),
        )

    # Prefetch the related listen_* legs once instead of querying per summary.
    related_listen_by_key = {}
    if orphan_listenings:
        related_listen_rows = TransactionModel.query.filter(
            TransactionModel.tx_type.in_(
                ("listen_listener", "listen_creator", "listen_chain", "listen_summary")
            ),
        ).all()
        for rtx in related_listen_rows:
            related_listen_by_key.setdefault((rtx.track_id, rtx.timestamp), []).append(rtx)

    for tx in orphan_listenings:
        related_txs = related_listen_by_key.get((tx.track_id, tx.timestamp), [])
        block_txs = related_txs or [tx]

        class _OrphanListeningWrapper:
            def __init__(self, transaction, related):
                self.id = transaction.id
                self.index = transaction.id
                self.timestamp = transaction.timestamp
                self.previous_hash = "-"
                self.proof = "0"
                self.block_type = "listenings"
                self.creator_id = transaction.user_id
                self.hash = f"listening_orphan_{transaction.id}"
                self.data = transaction.data
                self._related = related

        unified_blocks.append(
            wrap_block(_OrphanListeningWrapper(tx, block_txs), block_type="listenings", txs=block_txs)
        )

    # ----- Step 4: Wrap ITCSubBlocks -----
    for sb in itc_subblocks:
        try:
            meta_dict = sb.meta if isinstance(sb.meta, dict) else json.loads(sb.meta)
        except Exception as e:
            logging.warning(f"Failed to parse meta for ITCSubBlock {sb.id}: {e}")
            meta_dict = {}
        txs = [{
            "tx_type": "i3-subblock",
            "from_user": meta_dict.get("user_id", "system"),
            "to_user": "i3-chain",
            "amount": float(sb.mc_used or 0),
            "data": meta_dict
        }]
        unified_blocks.append(wrap_block(sb, block_type="itc-subblock", txs=txs))

    # ----- Step 5: All I3Blocks -----
    # Prefetch every referenced ITCSubBlock in one query instead of one per block.
    i3_subblock_ids_by_block = {}
    all_i3_subblock_ids = set()
    for b in i3_blocks:
        ids = normalize_json_id_list(getattr(b, "subblock_ids", []))
        i3_subblock_ids_by_block[b.id] = ids
        all_i3_subblock_ids.update(ids)
    subblock_by_id = {}
    if all_i3_subblock_ids:
        subblock_rows = safe_query_all(
            lambda: ITCSubBlock.query.filter(
                ITCSubBlock.id.in_(all_i3_subblock_ids)
            ).all(),
            "I3Block subblocks (batch)",
        )
        subblock_by_id = {sb.id: sb for sb in subblock_rows}

    for b in i3_blocks:
        subblock_ids = i3_subblock_ids_by_block.get(b.id, [])
        subblocks = [subblock_by_id[sid] for sid in subblock_ids if sid in subblock_by_id]
        subblocks_data = [{
            "id": sb.id,
            "mc_used": float(sb.mc_used or 0),
            "fuel_used": float(sb.fuel_used or 0),
            "gas_used": float(sb.gas_used or 0)
        } for sb in subblocks]
        extra = {
            "mc_used": float(b.mc_used or 0),
            "fuel_used": float(b.fuel_used or 0),
            "gas_used": float(b.gas_used or 0),
            "subblocks": subblocks_data
        }
        unified_blocks.append(wrap_block(b, block_type="i3-block", extra=extra))
        logging.debug(f"Processed I3Block #{getattr(b, 'index', getattr(b, 'id', '-'))} with {len(subblocks)} subblocks")

    # ----- Step 6: Wrap I3MainBlocks -----
    # Prefetch source I3Blocks (by id and by parent link) in two batched queries.
    main_i3_ids_by_block = {}
    all_source_i3_ids = set()
    main_block_ids = []
    for b in main_i3_blocks:
        try:
            i3_block_ids = normalize_json_id_list(getattr(b, "i3_block_ids", []))
        except Exception as e:
            logging.warning(f"Failed to parse i3_block_ids for MainBlock {b.id}: {e}")
            i3_block_ids = []
        main_i3_ids_by_block[b.id] = i3_block_ids
        all_source_i3_ids.update(i3_block_ids)
        main_block_ids.append(b.id)

    source_i3_by_id = {}
    if all_source_i3_ids:
        source_rows = safe_query_all(
            lambda: I3Block.query.filter(I3Block.id.in_(all_source_i3_ids))
            .order_by(I3Block.block_index.asc())
            .all(),
            "I3MainBlock source I3Blocks (batch)",
        )
        source_i3_by_id = {ib.id: ib for ib in source_rows}

    linked_i3_by_main = {}
    if main_block_ids:
        linked_rows = safe_query_all(
            lambda: I3Block.query.filter(I3Block.i3_main_block_id.in_(main_block_ids))
            .order_by(I3Block.block_index.asc())
            .all(),
            "I3MainBlock linked I3Blocks (batch)",
        )
        for ib in linked_rows:
            linked_i3_by_main.setdefault(ib.i3_main_block_id, []).append(ib)

    for b in main_i3_blocks:
        i3_block_ids = main_i3_ids_by_block.get(b.id, [])
        source_blocks = [source_i3_by_id[sid] for sid in i3_block_ids if sid in source_i3_by_id]
        if not source_blocks:
            source_blocks = linked_i3_by_main.get(b.id, [])
        subblocks_data = [{
            "id": sb.id,
            "block_index": int(sb.block_index),
            "hash": getattr(sb, "hash", None) or f"i3-block_{sb.block_index}",
            "mc_used": float(sb.mc_used or 0),
            "fuel_used": float(sb.fuel_used or 0),
            "gas_used": float(sb.gas_used or 0),
            "minted_itc": float(sb.minted_itc or 1),
        } for sb in source_blocks]
        extra = {
            "mc_used": float(b.mc_used or 0),
            "fuel_used": float(b.fuel_used or 0),
            "gas_used": float(b.gas_used or 0),
            "itc_minted": float(b.itc_minted or ITC_BLOCKS_PER_MAIN_BLOCK),
            "source_i3_block_ids": i3_block_ids,
            "subblocks": subblocks_data,
        }
        unified_blocks.append(wrap_block(b, block_type="i3-main-block", extra=extra))
        logging.debug(f"Processed I3MainBlock #{b.id} with {len(subblocks_data)} source I3Blocks")

    # ----- Step 6a: Wrap ActionBlocks -----
    for ab in action_blocks:
        # Create a wrapper object that matches the expected structure
        class ActionBlockWrapper:
            def __init__(self, action_block):
                self.id = action_block.id
                self.block_number = action_block.block_number
                self.action_type = action_block.action_type
                self.actor_user_id = action_block.actor_user_id
                self.target_user_id = action_block.target_user_id
                self.payload_json = _parse_action_payload(action_block)
                self.chain_effects_json = action_block.chain_effects_json
                self.confirmation_hash = action_block.confirmation_hash
                self.ip_address = action_block.ip_address
                self.user_agent = action_block.user_agent
                self.created_at = action_block.created_at
                self.is_irreversible = action_block.is_irreversible
                self.color = action_block.color
                self.block_hash = action_block.block_hash
                self.prev_hash = action_block.prev_hash
                
                # Count transactions and chain effects
                self.transaction_count = 0
                self.chain_effects_count = 0
                
                # Parse chain_effects_json if it's a string
                chain_effects = self.chain_effects_json
                if isinstance(chain_effects, str):
                    try:
                        chain_effects = json.loads(chain_effects)
                    except Exception as e:
                        logging.warning(f"Failed to parse chain_effects_json for ActionBlock {action_block.id}: {e}")
                        chain_effects = None
                
                # Count chain effects
                if chain_effects:
                    if isinstance(chain_effects, dict):
                        if 'effects' in chain_effects:
                            self.chain_effects_count = len(chain_effects['effects'])
                        else:
                            # No effects key found, count as 0
                            self.chain_effects_count = 0
                    elif isinstance(chain_effects, list):
                        self.chain_effects_count = len(chain_effects)
                    else:
                        self.chain_effects_count = 1  # At least one effect exists
                else:
                    self.chain_effects_count = 0
                
                # Ensure chain_effects_json is properly parsed for template
                if isinstance(self.chain_effects_json, str):
                    try:
                        self.chain_effects_json = json.loads(self.chain_effects_json)
                    except Exception as e:
                        logging.warning(f"Failed to parse chain_effects_json for template: {e}")
                        self.chain_effects_json = {}
                
                # Count actual transactions linked to this action block
                try:
                    txs = _fetch_action_block_transactions(action_block)
                    self.transaction_count = len(txs)
                    self.transactions_rel = txs
                except Exception as e:
                    print(f"⚠️ Error fetching transactions for ActionBlock {action_block.id}: {e}")
                    self.transactions_rel = []
                
                # Map action types to block types for display
                if action_block.action_type in ['UPLOAD_TRACK', 'UPDATE_TRACK', 'LIVE_SESSION_SAVE', 'BOOST_TRACK']:
                    self.block_type = 'upload-block'
                elif action_block.action_type in ['ACCOUNT_DELETE', 'CANCEL_TRADING_OFFER', 'SESSION_TERMINATE']:
                    self.block_type = 'action-block'
                elif action_block.action_type in ['STAKE_ITC', 'UNSTAKE_ITC', 'VERIFICATION_EVENT', 'MEMBERSHIP_UPGRADE']:
                    self.block_type = 'governance-block'
                else:
                    self.block_type = 'action-block'
        
        action_wrapper = ActionBlockWrapper(ab)
        # Reuse the transactions already loaded in the wrapper (avoid a 2nd query).
        ab_txs = getattr(action_wrapper, "transactions_rel", [])
        unified_blocks.append(
            wrap_block(
                action_wrapper,
                block_type=action_wrapper.block_type,
                txs=ab_txs,
                extra={"is_action_wrapper": True},
            )
        )
        logging.debug(f"Processed ActionBlock #{ab.id} ({ab.action_type})")

    # TrackBlocks live on Track-Blockchain only — not mirrored into I3lockchain.

    # ----- Step 7: Create truly unified blockchain sequence -----
    # Combine all blocks from all three chains into one unified timeline
    all_blocks = []
    
    # Add all blocks with their original timestamps
    for b in unified_blocks:
        if "timestamp" not in b or not b["timestamp"]:
            b["timestamp"] = getattr(b, "created_at", utc_now_naive())
        all_blocks.append(b)
    
    # ----- Step 7a: Deduplicate by hash -----
    # If a BlockModel entry has the same hash as an ActionBlock,
    # keep only the specialized block (more detail) and hide the canonical entry.
    hashes_seen = {}
    deduped_blocks = []
    for b in all_blocks:
        if _is_excluded_chain_block_type(b.get("block_type")):
            continue

        block_hash = b.get("hash")
        if not block_hash:
            deduped_blocks.append(b)
            continue
        
        block_type = b.get("block_type")
        # Prefer specialized blocks over canonical BlockModel entries
        if block_hash in hashes_seen:
            existing = hashes_seen[block_hash]
            existing_type = existing.get("block_type")
            # If new is an ActionBlock wrapper and existing is just canonical BlockModel, replace!
            if b.get("is_action_wrapper") and not existing.get("is_action_wrapper"):
                hashes_seen[block_hash] = b
                deduped_blocks = [blk for blk in deduped_blocks if blk.get("hash") != block_hash]
                deduped_blocks.append(b)
                continue
            if existing.get("is_action_wrapper") and not b.get("is_action_wrapper"):
                continue
            # If existing is canonical (block_type from BlockModel.block_type) and new is specialized
            if existing_type not in ['action-block', 'upload-block', 'governance-block'] and block_type in ['action-block', 'upload-block', 'governance-block']:
                # Replace canonical with specialized
                hashes_seen[block_hash] = b
                # Remove the canonical from deduped_blocks (it was already added)
                deduped_blocks = [blk for blk in deduped_blocks if blk.get("hash") != block_hash]
                deduped_blocks.append(b)
            # Otherwise keep the first one (canonical wins if specialized already present)
            continue
        else:
            hashes_seen[block_hash] = b
            deduped_blocks.append(b)
    
    all_blocks = [
        b for b in deduped_blocks
        if not _is_excluded_chain_block_type(b.get("block_type"))
    ]
    removed_external = len(deduped_blocks) - len(all_blocks)
    if removed_external:
        logging.info("Excluded %s track/user-chain block(s) from I3lockchain unified queue", removed_external)
    logging.debug(
        "After deduplication: %s blocks (removed %s duplicates, %s track/user-chain)",
        len(all_blocks),
        len(unified_blocks) - len(deduped_blocks),
        removed_external,
    )
    
    # Sort by timestamp to get true chronological order
    all_blocks.sort(key=lambda b: safe_timestamp(b["timestamp"]))
    
    # Renumber ALL blocks in true sequential order (I3lockchain concept)
    # BUT preserve genesis block indices (0, 1, 2) as they are special
    unified_index = 0
    for b in all_blocks:
        # Check if this is a genesis block that should keep its original index
        if b.get("block_type") in ['genesis', 'genesis pentablock', 'genesis itcblock', 'pentablock-genesis', 'itc-genesis']:
            original_index = b.get("index")
            if original_index in [0, 1, 2]:
                # Keep original genesis index
                b["index"] = original_index
                b["unified_index"] = original_index
                continue
        
        # For all other blocks, assign sequential numbers starting after genesis blocks
        unified_index += 1
        if unified_index <= 2:  # Skip indices 0, 1, 2 as they're used by genesis
            unified_index = 3
        
        b["index"] = unified_index
        b["unified_index"] = unified_index
        
        # Update block_number for special blocks to maintain consistency
        if b.get("block_type") in ['action-block', 'upload-block', 'governance-block']:
            b["block_number"] = unified_index
    
    unified_blocks = all_blocks
    logging.debug(f"Created unified I3lockchain with {len(unified_blocks)} blocks, highest index: {unified_index}")

    # ----- Step 7a: Identify genesis blocks for header sections -----
    genesis_block = next((b for b in unified_blocks if b["index"] == 0), None)
    genesis_pentablock = next((b for b in unified_blocks if b["index"] == 1), None)
    genesis_itcblock = next((b for b in unified_blocks if b["index"] == 2), None)
    logging.debug(f"Genesis blocks detected: 0:{genesis_block}, 1:{genesis_pentablock}, 2:{genesis_itcblock}")

    # ----- Step 7b: Pagination queue (non-genesis only, newest first) -----
    # Genesis blocks stay in the header sections only — not duplicated in the unified queue.
    queue_blocks = [
        b for b in unified_blocks
        if not _is_genesis_block(b) and not _is_excluded_chain_block_type(b.get("block_type"))
    ]
    queue_blocks.sort(key=lambda b: safe_timestamp(b["timestamp"]), reverse=True)

    # ----- Step 7b: Enrich blocks -----
    # Only blocks that will actually be rendered need the expensive enrichment +
    # search-index pass. With a search query we still need the whole queue to find
    # matches; without one we only enrich the current page.
    search_query = (search_query or "").strip()
    if search_query:
        enrich_targets = queue_blocks
    else:
        total_blocks = len(queue_blocks)
        total_pages = max(1, (total_blocks + BLOCKS_PER_PAGE - 1) // BLOCKS_PER_PAGE)
        page = min(max(page, 1), total_pages)
        start_idx = (page - 1) * BLOCKS_PER_PAGE
        end_idx = start_idx + BLOCKS_PER_PAGE
        paginated_blocks = queue_blocks[start_idx:end_idx]
        enrich_targets = paginated_blocks

    for b in enrich_targets:
        b.setdefault("interaction_type", "")
        b.setdefault("username", "")
        b.setdefault("user_id", "")
        b.setdefault("track_id", "")

        usernames = set()
        user_ids = set()
        track_ids = set()
        interaction_types = set()

        txs = b.get("transactions_rel", [])
        for tx in txs:
            if isinstance(tx, dict):
                interaction_types.add(tx.get("tx_type", ""))
                from_user = tx.get("from_user")
                if hasattr(from_user, "username"):
                    usernames.add(from_user.username)
                    user_ids.add(str(from_user.id))
                elif isinstance(from_user, (int, str)):
                    user_ids.add(str(from_user))
                elif isinstance(from_user, dict):
                    usernames.add(from_user.get("username", ""))
                    user_ids.add(str(from_user.get("id", "")))

                data = tx.get("data", {})
                if isinstance(data, dict):
                    track_ids.add(str(data.get("track_id", "")))
                else:
                    try:
                        data_dict = json.loads(data)
                        track_ids.add(str(data_dict.get("track_id", "")))
                    except Exception:
                        pass

            else:  # ORM TransactionModel
                interaction_types.add(getattr(tx, "tx_type", ""))
                from_user = getattr(tx, "from_user", None)
                if from_user is not None:
                    # Check if transaction data contains from_user_display for system transactions
                    tx_data = getattr(tx, "data", None)
                    display_name = None
                    if isinstance(tx_data, str):
                        try:
                            data_dict = json.loads(tx_data)
                            display_name = data_dict.get("from_user_display")
                        except Exception:
                            pass
                    elif isinstance(tx_data, dict):
                        display_name = tx_data.get("from_user_display")
                    
                    if display_name:
                        usernames.add(display_name)
                        user_ids.add(str(from_user))
                    else:
                        usernames.add(getattr(from_user, "username", str(from_user)))
                        user_ids.add(str(getattr(from_user, "id", str(from_user))))
                data = getattr(tx, "data", None)
                if isinstance(data, dict):
                    track_ids.add(str(data.get("track_id", "")))
                elif isinstance(data, str):
                    try:
                        data_dict = json.loads(data)
                        track_ids.add(str(data_dict.get("track_id", "")))
                    except Exception:
                        pass

        if b.get("block_type") in ("action-block", "upload-block", "governance-block"):
            payload = _payload_as_dict(b.get("payload_json"))
            for name_key in (
                "username",
                "invitee_username",
                "inviter_username",
                "track_title",
                "action_type",
                "chain_event",
            ):
                val = payload.get(name_key)
                if val:
                    if name_key.endswith("username") or name_key == "username":
                        usernames.add(str(val))
                    if name_key in ("action_type", "chain_event"):
                        interaction_types.add(str(val))
            for id_key in ("invitee_id", "inviter_id", "actor_user_id", "target_user_id", "track_id"):
                val = payload.get(id_key) or b.get(id_key)
                if val:
                    if id_key == "track_id":
                        track_ids.add(str(val))
                    else:
                        user_ids.add(str(val))

        b["interaction_type"] = ", ".join(filter(None, interaction_types))
        b["username"] = ", ".join(filter(None, usernames))
        b["user_id"] = ", ".join(filter(None, user_ids))
        b["track_id"] = ", ".join(filter(None, track_ids))

    # ----- Step 7c: Build flat searchable text for the blocks we will render -----
    for b in enrich_targets:
        search_chunks = [
            str(b.get("block_type", "")),
            str(b.get("index", "")),
            str(b.get("hash", "")),
            str(b.get("timestamp", "")),
            str(b.get("action_type", "")),
            str(b.get("interaction_type", "")),
            str(b.get("username", "")),
            str(b.get("user_id", "")),
            str(b.get("track_id", "")),
            *_search_aliases(b),
        ]
        raw_data = b.get("data")
        if raw_data not in (None, "", {}):
            try:
                search_chunks.append(
                    raw_data if isinstance(raw_data, str) else json.dumps(raw_data, ensure_ascii=False)
                )
            except Exception:
                search_chunks.append(str(raw_data))
        if b.get("block_type") in ("action-block", "upload-block", "governance-block"):
            search_chunks += _flatten_payload_for_search(b.get("payload_json"))

        # Flatten transaction info
        txs = b.get("transactions_rel", [])
        for tx in txs:
            try:
                if isinstance(tx, dict):
                    search_chunks += [
                        str(tx.get("tx_type", "")),
                        str(tx.get("from_user", "")),
                        str(tx.get("to_user", "")),
                        str(tx.get("amount", "")),
                        str(tx.get("note", "")),
                        json.dumps(tx.get("data", ""), ensure_ascii=False)
                    ]
                else:  # ORM TransactionModel
                    search_chunks += [
                        str(getattr(tx, "tx_type", "")),
                        str(getattr(tx, "from_user", "")),
                        str(getattr(tx, "to_user", "")),
                        str(getattr(tx, "amount", "")),
                        str(getattr(tx, "note", "")),
                        json.dumps(getattr(tx, "data", ""), ensure_ascii=False)
                    ]
            except Exception as e:
                logging.warning(f"Failed to include tx in search index: {e}")

        for tx in parse_transactions_json(b.get("transactions_json")):
            try:
                search_chunks += [
                    str(tx.get("tx_type", "")),
                    str(tx.get("description", "")),
                    str(tx.get("from_user", "")),
                    str(tx.get("to_user", "")),
                    str(tx.get("hash", "")),
                    str(tx.get("block_index", "")),
                    str(tx.get("i3_block_id", "")),
                    str(tx.get("ITC", "")),
                ]
            except Exception as e:
                logging.warning(f"Failed to include main-block tx in search index: {e}")

        # Attach combined search string
        b["search_index"] = " ".join([s for s in search_chunks if s])

    if search_query:
        matched_blocks = filter_blocks_by_search(queue_blocks, search_query)
        total_blocks = len(matched_blocks)
        total_pages = max(1, (total_blocks + BLOCKS_PER_PAGE - 1) // BLOCKS_PER_PAGE)

        if page < 1:
            page = 1
        elif page > total_pages:
            page = total_pages

        start_idx = (page - 1) * BLOCKS_PER_PAGE
        end_idx = start_idx + BLOCKS_PER_PAGE
        paginated_blocks = matched_blocks[start_idx:end_idx]

    logging.info(
        "Pagination: page %s/%s, queue blocks %s-%s of %s (query=%r)",
        page,
        total_pages,
        start_idx + 1 if total_blocks else 0,
        min(end_idx, total_blocks),
        total_blocks,
        search_query,
    )

    # ----- Step 8: Compute balances -----
    musicchain = MusicChain.query.get(1)
    musicchain_balance_itc = musicchain.musicchain_balance_itc if musicchain else 0
    try:
        total_itcs = db.session.query(func.coalesce(func.sum(I3MainBlock.itc_minted), 0)).scalar()
        total_itcs = Decimal(total_itcs) if total_itcs else Decimal("0.0")
    except Exception as exc:
        logging.exception("I3MainBlock itc_minted sum failed (non-fatal): %s", exc)
        db.session.rollback()
        total_itcs = Decimal("0.0")
    total_itcs_display = f"{int(total_itcs + 31)} ITC [With 31-GenesisITC's]" if total_itcs > 31 else str(total_itcs)

    logging.info("=== I3lockchain_view END ===")
    return {
        "title": title,
        "genesis_block": genesis_block,
        "genesis_pentablock": genesis_pentablock,
        "genesis_itcblock": genesis_itcblock,
        "unified_blocks": paginated_blocks,
        "musicchain_balance_itc": musicchain_balance_itc,
        "total_itcs": total_itcs,
        "total_itcs_display": total_itcs_display,
        "current_page": page,
        "total_pages": total_pages,
        "total_blocks": total_blocks,
        "blocks_per_page": BLOCKS_PER_PAGE,
        "has_prev": page > 1,
        "has_next": page < total_pages,
        "search_query": search_query,
    }
