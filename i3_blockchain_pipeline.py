# i3_blockchain_pipeline.py
import hashlib
import json
from datetime import datetime
from collections import defaultdict
from uuid import uuid4
from decimal import Decimal

from extensions import db
from blockchain_transaction import BlockchainTransaction
from blockchain_models import BlockModel as _BlockModel
from blockchain_instance import get_blockchain
from flask import current_app as app

from decimal import Decimal

# ----- Constants -----
ITC_SUBBLOCKS_PER_BLOCK = 30
ITC_BLOCKS_PER_MAIN_BLOCK = 13

SUBBLOCK_REQUIREMENTS = {
    "McCC": Decimal("3.433333333"),
    "FUEL": Decimal("1.7"),
    "GAS": Decimal("1.733333333"),
}

iThreeBlock_REQUIREMENTS = {
    "McCC": Decimal("102.99"),
    "FUEL": Decimal("51.00"),
    "GAS": Decimal("51.99"),
}

# ----- DB models: add migrations for these if you persist -----
# Adapt column types to your project's conventions if needed.
class I3SubBlock(db.Model):
    __tablename__ = "i3_subblock"
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    pentablock_id = db.Column(db.BigInteger, db.ForeignKey("blocks.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    source_pentablock_id = db.Column(db.String(255), nullable=True)
    mc_used = db.Column(db.Numeric(20,9), nullable=False)
    fuel_used = db.Column(db.Numeric(20,9), nullable=False)
    gas_used = db.Column(db.Numeric(20,9), nullable=False)
    meta = db.Column(db.JSON, nullable=True)  # optional metadata
    previous_hash = db.Column(db.String(255), nullable=True)

    # pentablock = db.relationship("BlockModel", back_populates="subblocks")  # Temporarily disabled

    itc_subblocks = db.relationship(
        "ITCSubBlock",
        back_populates="pentablock",
        cascade="all, delete-orphan"
    )


class ITCSubBlock(db.Model):
    __tablename__ = "itc_subblock"
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    pentablock_id = db.Column(db.BigInteger, db.ForeignKey("i3_subblock.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    source_pentablock_id = db.Column(db.String(255), nullable=True)
    mc_used = db.Column(db.Numeric(20,9), nullable=False)
    fuel_used = db.Column(db.Numeric(20,9), nullable=False)
    gas_used = db.Column(db.Numeric(20,9), nullable=False)
    meta = db.Column(db.JSON, nullable=True)  # optional metadata

    hash = db.Column(db.String(255), nullable=True)
    nonce = db.Column(db.Integer, default=1)  # Added
    i3_block_id = db.Column(db.BigInteger, db.ForeignKey('i3_block.id'), nullable=True)
    previous_hash = db.Column(db.String(255), nullable=True)

    used_in_itc_block = db.Column(db.BigInteger, db.ForeignKey("i3_block.id"), nullable=True)

    # Relationship to I3SubBlock
    pentablock = db.relationship(
        "I3SubBlock",
        back_populates="itc_subblocks"
    )

class I3Block(db.Model):
    __tablename__ = "i3_block"
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    block_index = db.Column(db.Integer, nullable=False, unique=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    subblock_ids = db.Column(db.JSON, nullable=False)
    transactions_json = db.Column(db.JSON, nullable=True)  # or db.Text + json.dumps
    mc_used = db.Column(db.Numeric(20, 8), nullable=False, default=0)
    fuel_used = db.Column(db.Numeric(20, 8), nullable=False, default=0)
    gas_used = db.Column(db.Numeric(20, 8), nullable=False, default=0)
    minted_itc = db.Column(db.Numeric(20,8), default=Decimal("1.0"))
    
    hash = db.Column(db.String(255))               # <--- add this
    nonce = db.Column(db.Integer, default=2)  # Added
    previous_hash = db.Column(db.String(255), nullable=True)

    i3_main_block_id = db.Column(db.BigInteger, db.ForeignKey('i3_main_block.id'), nullable=True)

    # Optional relationship
    i3_main_block = db.relationship('I3MainBlock', back_populates='i3_blocks')

class I3MainBlock(db.Model):
    __tablename__ = "i3_main_block"
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    main_index = db.Column(db.Integer, nullable=False, unique=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    i3_block_ids = db.Column(db.JSON, nullable=False)
    transactions_json = db.Column(db.JSON, nullable=True)  # or db.Text + json.dumps
    mc_used = db.Column(db.Numeric(20, 8), nullable=False, default=0)
    fuel_used = db.Column(db.Numeric(20, 8), nullable=False, default=0)
    gas_used = db.Column(db.Numeric(20, 8), nullable=False, default=0)
    itc_minted = db.Column(db.Numeric(20,8), default=Decimal("13.0"))  # e.g. 1 ITC per main-block

    hash = db.Column(db.String(255), nullable=True)
    nonce = db.Column(db.Integer, default=3)  # Added
    previous_hash = db.Column(db.String(255), nullable=True)

    i3_blocks = db.relationship('I3Block', back_populates='i3_main_block')

# ----- In-memory accumulation (optional) -----
# If you prefer persistent counters, store them in DB instead.
i3_resource_pool = defaultdict(lambda: Decimal("0"))

# ----- Helpers -----
import logging
logger = logging.getLogger(__name__)

def add_resources_to_pool(mc: Decimal, fuel: Decimal, gas: Decimal):
    i3_resource_pool["McCC"] += mc
    i3_resource_pool["FUEL"] += fuel
    i3_resource_pool["GAS"] += gas
    logger.debug(f"[i3-pool] +{mc},{fuel},{gas} -> {dict(i3_resource_pool)}")

def calculate_available_subblocks_from_pool():
    # integer division floors correctly for Decimal
    max_mc = int(i3_resource_pool["McCC"] // SUBBLOCK_REQUIREMENTS["McCC"])
    max_fuel = int(i3_resource_pool["FUEL"] // SUBBLOCK_REQUIREMENTS["FUEL"])
    max_gas = int(i3_resource_pool["GAS"] // SUBBLOCK_REQUIREMENTS["GAS"])
    return min(max_mc, max_fuel, max_gas)

def consume_subblocks_from_pool(n):
    """Deduct n subblocks worth of resources from pool."""
    i3_resource_pool["McCC"] -= SUBBLOCK_REQUIREMENTS["McCC"] * n
    i3_resource_pool["FUEL"] -= SUBBLOCK_REQUIREMENTS["FUEL"] * n
    i3_resource_pool["GAS"]  -= SUBBLOCK_REQUIREMENTS["GAS"] * n

# ----- Core pipeline functions -----
def process_mined_pentablock(pentablock):
    """
    Called when a Pentablock is mined. Extract resource totals from the pentablock's reward transactions
    and add them to the i3_resource_pool. Then try to materialize subblocks / itc blocks / main blocks.
    """
    # You already have get_resource_totals_from_pentablock; reuse or inline here.
    total_mc, total_fuel, total_gas = get_resource_totals_from_pentablock(pentablock)
    total_mc = Decimal(str(total_mc))
    total_fuel = Decimal(str(total_fuel))
    total_gas  = Decimal(str(total_gas))

    # 1) add to pool (kept for observability / legacy callers)
    add_resources_to_pool(total_mc, total_fuel, total_gas)

    # 2) Do NOT materialize subblocks from the in-memory pool here.
    # Every caller that mines a pentablock also persists an I3SubBlock with the
    # same resource totals (and the playtime/playlist metadata). Creating more
    # subblocks from the pool would double-count those resources. The scheduled
    # consolidation job turns the persisted I3SubBlocks into ITCSubBlocks and
    # then into I3/main blocks.
    try:
        app.logger.debug(
            "[i3] Pentablock %s fed to pool: McCC=%s FUEL=%s GAS=%s",
            getattr(pentablock, "id", None), total_mc, total_fuel, total_gas
        )
    except RuntimeError:
        pass

def try_materialize_subblocks_and_derive_blocks(pentablock_id=None):
    """
    Keep creating subblocks out of the pool until not enough resources remain
    or until we process to higher-tier blocks.
    """
    # create as many subblocks as possible, but we might prefer to create incremental if you want
    available = calculate_available_subblocks_from_pool()
    if available <= 0:
        return

    # create them in batches up to some limit to avoid locking huge loops
    batch = available
    try:
        app.logger.info(f"[i3] Materializing {batch} subblocks from pool")
    except RuntimeError:
        print(f"[i3] Materializing {batch} subblocks from pool")

    subblock_ids = []
    for _ in range(batch):
        # Get previous subblock hash
        last_subblock = db.session.query(I3SubBlock).order_by(I3SubBlock.id.desc()).first()
        previous_hash = last_subblock.hash if last_subblock else "0" * 64

        sb = I3SubBlock(
            source_pentablock_id=pentablock_id,
            mc_used=SUBBLOCK_REQUIREMENTS["McCC"],
            fuel_used=SUBBLOCK_REQUIREMENTS["FUEL"],
            gas_used=SUBBLOCK_REQUIREMENTS["GAS"],
            meta={"created_from": pentablock_id},
            previous_hash=previous_hash
        )
        db.session.add(sb)
        db.session.flush()  # get id
        subblock_ids.append(sb.id)

    # persist and deduct resources
    consume_subblocks_from_pool(batch)
    db.session.commit()
    try:
        app.logger.info(f"[i3] Created {len(subblock_ids)} subblocks: {subblock_ids}")
    except RuntimeError:
        print(f"[i3] Created {len(subblock_ids)} subblocks: {subblock_ids}")

    # After writing subblocks, try to assemble ITC blocks
    assemble_itc_blocks_if_ready()
    try:
        if "notify_subblocks_change" in globals() and callable(globals()["notify_subblocks_change"]):
            globals()["notify_subblocks_change"]()
    except Exception as exc:
        logger.warning(f"[i3] notify_subblocks_change failed: {exc}")

def _compute_i3_block_hash(payload: dict) -> str:
    """Deterministic SHA-256 hash for I3Block / I3MainBlock."""
    import hashlib

    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _collect_used_ids(rows) -> set:
    used = set()
    for (raw_ids,) in rows:
        if isinstance(raw_ids, list):
            for sid in raw_ids:
                try:
                    used.add(int(sid))
                except (TypeError, ValueError):
                    continue
    return used


def assemble_itc_blocks_if_ready():
    """
    If there are N subblocks not yet consumed by I3Block creation and N >= 30,
    aggregate them into one or more I3Blocks.
    """
    while True:
        used_ids = _collect_used_ids(db.session.query(I3Block.subblock_ids).all())
        query = db.session.query(I3SubBlock)
        if used_ids:
            query = query.filter(~I3SubBlock.id.in_(used_ids))
        candidates = (
            query.order_by(I3SubBlock.id.asc())
            .limit(ITC_SUBBLOCKS_PER_BLOCK)
            .all()
        )
        if len(candidates) < ITC_SUBBLOCKS_PER_BLOCK:
            break

        ids = [int(s.id) for s in candidates]
        total_mc = sum((Decimal(str(s.mc_used or 0)) for s in candidates), Decimal("0"))
        total_fuel = sum((Decimal(str(s.fuel_used or 0)) for s in candidates), Decimal("0"))
        total_gas = sum((Decimal(str(s.gas_used or 0)) for s in candidates), Decimal("0"))

        last_block = db.session.query(I3Block).order_by(I3Block.block_index.desc()).first()
        next_index = (last_block.block_index + 1) if last_block else 1
        previous_hash = (last_block.hash if last_block and last_block.hash else "0" * 64)

        block_hash = _compute_i3_block_hash(
            {
                "block_index": next_index,
                "subblock_ids": ids,
                "mc_used": str(total_mc),
                "fuel_used": str(total_fuel),
                "gas_used": str(total_gas),
                "minted_itc": "1.0",
                "previous_hash": previous_hash,
            }
        )

        i3block = I3Block(
            block_index=next_index,
            subblock_ids=ids,
            mc_used=total_mc,
            fuel_used=total_fuel,
            gas_used=total_gas,
            minted_itc=Decimal("1.0"),
            hash=block_hash,
            previous_hash=previous_hash,
        )
        db.session.add(i3block)
        db.session.commit()
        try:
            app.logger.info(f"[i3] Created I3Block #{next_index} with subblocks {ids}")
        except RuntimeError:
            print(f"[i3] Created I3Block #{next_index} with subblocks {ids}")

        # After creating each I3Block, check for main-block creation
        assemble_main_block_if_ready()


def assemble_main_block_if_ready():
    """
    If we have 13 I3Blocks not yet included in a main block, create a main block.
    """
    while True:
        used_ids = _collect_used_ids(db.session.query(I3MainBlock.i3_block_ids).all())
        query = db.session.query(I3Block)
        if used_ids:
            query = query.filter(~I3Block.id.in_(used_ids))
        candidates = (
            query.order_by(I3Block.block_index.asc())
            .limit(ITC_BLOCKS_PER_MAIN_BLOCK)
            .all()
        )
        if len(candidates) < ITC_BLOCKS_PER_MAIN_BLOCK:
            break

        ids = [int(b.id) for b in candidates]
        total_mc = sum((Decimal(str(b.mc_used or 0)) for b in candidates), Decimal("0"))
        total_fuel = sum((Decimal(str(b.fuel_used or 0)) for b in candidates), Decimal("0"))
        total_gas = sum((Decimal(str(b.gas_used or 0)) for b in candidates), Decimal("0"))

        last_main = db.session.query(I3MainBlock).order_by(I3MainBlock.main_index.desc()).first()
        next_main_index = (last_main.main_index + 1) if last_main else 1
        previous_hash = (last_main.hash if last_main and last_main.hash else "0" * 64)

        main_hash = _compute_i3_block_hash(
            {
                "main_index": next_main_index,
                "i3_block_ids": ids,
                "mc_used": str(total_mc),
                "fuel_used": str(total_fuel),
                "gas_used": str(total_gas),
                "itc_minted": "1.0",
                "previous_hash": previous_hash,
            }
        )

        main = I3MainBlock(
            main_index=next_main_index,
            i3_block_ids=ids,
            mc_used=total_mc,
            fuel_used=total_fuel,
            gas_used=total_gas,
            itc_minted=Decimal("1.0"),
            hash=main_hash,
            previous_hash=previous_hash,
        )
        db.session.add(main)
        db.session.flush()
        for blk in candidates:
            blk.i3_main_block_id = main.id
        db.session.commit()
        try:
            app.logger.info(f"[i3] Created I3MainBlock #{next_main_index} containing blocks {ids}")
        except RuntimeError:
            print(f"[i3] Created I3MainBlock #{next_main_index} containing blocks {ids}")

        # Trigger payout to the main MusicChain (treasury / distribution)
        payout_main_itc_block(main)


def payout_main_itc_block(main_block: I3MainBlock):
    """
    Create TransactionModel payout record moving the minted ITC to MusicChain treasury.
    """
    from blockchain_models import TransactionModel

    treasury_addr = "0xMusicChainTreasury"
    amount = float(main_block.itc_minted)

    tx_id = hashlib.sha256(
        f"itc_main_mint:{main_block.main_index}:{main_block.id}:{main_block.hash}".encode("utf-8")
    ).hexdigest()

    tx = TransactionModel(
        from_user=None,
        to_user=None,
        amount=amount,
        tx_type="itc_main_mint",
        user_id=None,
        timestamp=datetime.utcnow(),
        tx_id=tx_id,
        data=json.dumps({
            "recipient": treasury_addr,
            "main_block_id": main_block.id,
            "main_index": main_block.main_index,
            "mc_used": str(main_block.mc_used),
            "fuel_used": str(main_block.fuel_used),
            "gas_used": str(main_block.gas_used),
        })
    )

    db.session.add(tx)
    db.session.flush()

    bc = get_blockchain()
    bc.add_new_transaction(tx)
    try:
        app.logger.info(f"[i3] Payout tx created for main block #{main_block.main_index} -> {treasury_addr} amount={amount}")
    except RuntimeError:
        print(f"[i3] Payout tx created for main block #{main_block.main_index} -> {treasury_addr} amount={amount}")

    # Optionally mine immediately if the active blockchain instance exposes mine():
    mine_fn = getattr(bc, "mine", None)
    if callable(mine_fn):
        try:
            mine_fn()
        except Exception as e:
            try:
                app.logger.exception(f"[i3] Failed to mine payout tx immediately: {e}")
            except RuntimeError:
                print(f"[i3] Failed to mine payout tx immediately: {e}")


def get_main_block_progress():
    """
    Return progress toward the next I3 main block (13 ITC blocks).
    """
    total_blocks = db.session.query(I3Block).count()
    used_in_main = 0
    for main_block in db.session.query(I3MainBlock).all():
        used_in_main += len(main_block.i3_block_ids or [])

    available = max(0, int(total_blocks - used_in_main))
    percent = min(100, (available / ITC_BLOCKS_PER_MAIN_BLOCK) * 100) if ITC_BLOCKS_PER_MAIN_BLOCK else 0
    remaining = max(0, ITC_BLOCKS_PER_MAIN_BLOCK - available)
    return {
        "available": available,
        "required": ITC_BLOCKS_PER_MAIN_BLOCK,
        "remaining": remaining,
        "percent": round(percent, 2),
    }

# ----- Integration point: call process_mined_pentablock from create_and_mine_pentablock -----
# After you successfully add the pentablock to the iThree chain, call:
# process_mined_pentablock(new_block)
# This will automatically feed the i3 pipeline.

def create_itc_subblocks(session):
    """
    Check all unmined PentaBlocks and create ITC-SubBlocks if resource requirements are met.
    """
    pentablocks = (
        session.query(_BlockModel)
        .filter(_BlockModel.is_mined == False)  # Only unmined
        .all()
    )

    for pb in pentablocks:
        # Check requirements
        meets_requirements = (
            Decimal(str(pb.mccc)) >= SUBBLOCK_REQUIREMENTS["McCC"] and
            Decimal(str(pb.fuel)) >= SUBBLOCK_REQUIREMENTS["FUEL"] and
            Decimal(str(pb.gas)) >= SUBBLOCK_REQUIREMENTS["GAS"]
        )

        if meets_requirements:
            # Create ITC-SubBlock
            # Get previous subblock hash
            last_subblock = session.query(I3SubBlock).order_by(I3SubBlock.id.desc()).first()
            previous_hash = last_subblock.hash if last_subblock else "0" * 64

            subblock = I3SubBlock(
                pentablock_id=pb.id,
                timestamp=datetime.utcnow(),
                mccc=pb.mccc,
                fuel=pb.fuel,
                gas=pb.gas,
                meta={},
                previous_hash=previous_hash
            )
            session.add(subblock)

            # Mark original PentaBlock as mined
            pb.is_mined = True

            print(f"✅ ITC-SubBlock created from PentaBlock {pb.id}")

    session.commit()

def meets_subblock_requirements(pentablock):
    return (
        Decimal(str(pentablock.mccc)) >= SUBBLOCK_REQUIREMENTS["MCCC"] and
        Decimal(str(pentablock.fuel)) >= SUBBLOCK_REQUIREMENTS["FUEL"] and
        Decimal(str(pentablock.gas)) >= SUBBLOCK_REQUIREMENTS["GAS"]
    )

from decimal import Decimal
from datetime import datetime
from sqlalchemy import func

# --- Constants ---
SUBBLOCK_REQUIREMENTS = {
    "McCC": Decimal("3.433333333"),
    "FUEL": Decimal("1.7"),
    "GAS": Decimal("1.733333333"),
}

ITC_SUBBLOCKS_PER_BLOCK = 30
ITC_BLOCKS_PER_MAIN_BLOCK = 13


def process_itc_blocks(session):
    """Check pentablocks, create ITC-SubBlocks, ITC-Blocks, and Main ITC-Blocks."""
    
    # 1. Find eligible pentablocks (not yet mined, meets resource requirements)
    pentablocks = session.query(_BlockModel).filter_by(is_mined=False).all()

    for pb in pentablocks:
        if (
            Decimal(str(pb.mccc)) >= SUBBLOCK_REQUIREMENTS["McCC"]
            and Decimal(str(pb.fuel)) >= SUBBLOCK_REQUIREMENTS["FUEL"]
            and Decimal(str(pb.gas)) >= SUBBLOCK_REQUIREMENTS["GAS"]
        ):
            # Create an ITC-SubBlock
            # Get previous subblock hash
            last_subblock = session.query(I3SubBlock).order_by(I3SubBlock.id.desc()).first()
            previous_hash = last_subblock.hash if last_subblock else "0" * 64

            subblock = I3SubBlock(
                pentablock_id=pb.id,
                mccc=pb.mccc,
                fuel=pb.fuel,
                gas=pb.gas,
                meta={},
                timestamp=datetime.utcnow(),
                previous_hash=previous_hash
            )
            session.add(subblock)

            # Mark pentablock as mined
            pb.is_mined = True
            session.commit()

            # 2. Check if we have enough subblocks to form a new ITC-Block
            subblock_count = session.query(func.count(I3SubBlock.id)).scalar()
            if subblock_count % ITC_SUBBLOCKS_PER_BLOCK == 0:
                # Aggregate last N subblocks
                recent_subblocks = (
                    session.query(I3SubBlock)
                    .order_by(I3SubBlock.timestamp.desc())
                    .limit(ITC_SUBBLOCKS_PER_BLOCK)
                    .all()
                )

                # Get previous block hash
                last_itc_block = session.query(I3Block).order_by(I3Block.timestamp.desc()).first()
                previous_hash = last_itc_block.hash if last_itc_block else "0" * 64

                itc_block = I3Block(
                    mccc=sum(sb.mccc for sb in recent_subblocks),
                    fuel=sum(sb.fuel for sb in recent_subblocks),
                    gas=sum(sb.gas for sb in recent_subblocks),
                    timestamp=datetime.utcnow(),
                    previous_hash=previous_hash
                )
                session.add(itc_block)
                session.commit()

                # 3. Check if we have enough ITC-Blocks to form a Main ITC-Block
                block_count = session.query(func.count(I3Block.id)).scalar()
                if block_count % ITC_BLOCKS_PER_MAIN_BLOCK == 0:
                    recent_blocks = (
                        session.query(I3Block)
                        .order_by(I3Block.timestamp.desc())
                        .limit(ITC_BLOCKS_PER_MAIN_BLOCK)
                        .all()
                    )

                    # Get previous main block hash
                    last_main_block = session.query(I3MainBlock).order_by(I3MainBlock.timestamp.desc()).first()
                    previous_hash = last_main_block.hash if last_main_block else "0" * 64

                    main_block = I3MainBlock(
                        mccc=sum(b.mccc for b in recent_blocks),
                        fuel=sum(b.fuel for b in recent_blocks),
                        gas=sum(b.gas for b in recent_blocks),
                        timestamp=datetime.utcnow(),
                        previous_hash=previous_hash,
                        # You could also attach loot distribution logic here
                    )
                    session.add(main_block)
                    session.commit()

    session.commit()

def get_resource_totals_from_pentablock(pentablock):
    """
    Extract McCC, Fuel and Gas totals from a Pentablock.
    Adjust to your actual schema/transaction format.
    Supports BlockModel instances, in-memory blocks, or block IDs.
    """
    if isinstance(pentablock, (int, str)):
        try:
            from blockchain_models import BlockModel, db
            block_id = int(pentablock)
            pentablock = db.session.get(BlockModel, block_id)
        except Exception:
            return Decimal("0"), Decimal("0"), Decimal("0")
        if not pentablock:
            return Decimal("0"), Decimal("0"), Decimal("0")

    # If the BlockModel has numeric columns
    if all(hasattr(pentablock, attr) for attr in ("mccc", "fuel", "gas")):
        try:
            return (
                Decimal(str(getattr(pentablock, "mccc", 0) or 0)),
                Decimal(str(getattr(pentablock, "fuel", 0) or 0)),
                Decimal(str(getattr(pentablock, "gas", 0) or 0)),
            )
        except Exception:
            pass

    mc_total   = Decimal("0")
    fuel_total = Decimal("0")
    gas_total  = Decimal("0")

    tx_list = getattr(pentablock, "transactions_rel", None) or getattr(pentablock, "transactions", None)
    if not tx_list and hasattr(pentablock, "id"):
        try:
            from blockchain_models import TransactionModel
            tx_list = TransactionModel.query.filter_by(block_id=pentablock.id).all()
        except Exception:
            tx_list = []

    for tx in (tx_list or []):
        try:
            raw_data = getattr(tx, "data", None)
            if isinstance(raw_data, str):
                try:
                    data = json.loads(raw_data)
                except Exception:
                    data = {}
            elif isinstance(raw_data, dict):
                data = raw_data
            else:
                data = {}

            if "McCC" in data:
                mc_total += Decimal(str(abs(float(data["McCC"]))))
            if "FUEL" in data:
                fuel_total += Decimal(str(abs(float(data["FUEL"]))))
            if "GAS" in data:
                gas_total += Decimal(str(abs(float(data["GAS"]))))
        except Exception:
            continue

    return mc_total, fuel_total, gas_total

from sqlalchemy.exc import SQLAlchemyError

def create_i3_subblock(
    source_id: str,
    mc_used=None,
    fuel_used=None,
    gas_used=None,
    mccc=None,
    fuel=None,
    gas=None,
    meta: dict | None = None,
    consume_pool: bool = True
):
    """
    Create I3SubBlock, optionally consuming leftover resources from i3_resource_pool.
    """
    try:
        # Convert all numeric values to Decimal, default 0
        mc_used  = Decimal(str(mc_used or 0))
        fuel_used = Decimal(str(fuel_used or 0))
        gas_used  = Decimal(str(gas_used or 0))
        mccc     = Decimal(str(mccc or 0))
        fuel     = Decimal(str(fuel or 0))
        gas      = Decimal(str(gas or 0))

        # If consume_pool=True, add leftover resources from pool
        if consume_pool:
            mccc += i3_resource_pool["McCC"]
            fuel += i3_resource_pool["FUEL"]
            gas  += i3_resource_pool["GAS"]
            # Deduct resources used from the pool (all leftovers)
            i3_resource_pool["McCC"] = Decimal("0")
            i3_resource_pool["FUEL"] = Decimal("0")
            i3_resource_pool["GAS"]  = Decimal("0")

        # Get previous subblock hash
        last_subblock = db.session.query(I3SubBlock).order_by(I3SubBlock.id.desc()).first()
        previous_hash = last_subblock.hash if last_subblock else "0" * 64

        subblock = I3SubBlock(
            created_at=datetime.utcnow(),
            source_pentablock_id=source_id,
            mc_used=mc_used,
            fuel_used=fuel_used,
            gas_used=gas_used,
            mccc=mccc,
            fuel=fuel,
            gas=gas,
            meta=meta or {},
            previous_hash=previous_hash
        )
        db.session.add(subblock)
        db.session.commit()
        try:
            app.logger.info(f"✅ I3SubBlock created: {subblock.id} | source: {source_id} | rolled-over resources included")
        except RuntimeError:
            print(f"✅ I3SubBlock created: {subblock.id} | source: {source_id} | rolled-over resources included")
        return subblock

    except SQLAlchemyError as e:
        db.session.rollback()
        try:
            app.logger.exception(f"❌ Failed to create I3SubBlock from source {source_id}: {e}")
        except RuntimeError:
            print(f"❌ Failed to create I3SubBlock from source {source_id}: {e}")
        return None
    
def handle_new_pentablock(pentablock):
    # 1) feed pool
    mc, fuel, gas = get_resource_totals_from_pentablock(pentablock)
    add_resources_to_pool(mc, fuel, gas)

    # 2) create subblocks as long as pool allows
    while calculate_available_subblocks_from_pool() > 0:
        create_i3_subblock(
            source_id=pentablock.id,
            mc_used=SUBBLOCK_REQUIREMENTS["McCC"],
            fuel_used=SUBBLOCK_REQUIREMENTS["FUEL"],
            gas_used=SUBBLOCK_REQUIREMENTS["GAS"],
            consume_pool=True,
            meta={"source": f"pentablock_{pentablock.id}"}
        )

def consolidate_min_hidden_subblocks(subblock_ids):
    """
    Continuously convert hidden I3SubBlocks into full ITCSubBlocks.
    Leftover resources in hidden subblocks remain for future consolidation.
    """
    hidden_sbs = I3SubBlock.query.filter(I3SubBlock.id.in_(subblock_ids))\
                                 .order_by(I3SubBlock.id.asc()).all()
    if not hidden_sbs:
        return []

    # Find a valid parent pentablock
    parent_pentablock_id = next((s.pentablock_id for s in hidden_sbs if s.pentablock_id), None)
    if not parent_pentablock_id:
        try:
            app.logger.warning("[i3] No valid pentablock_id found for hidden subblocks")
        except RuntimeError:
            print("[i3] No valid pentablock_id found for hidden subblocks")
        return []

    created_itc_subblocks = []

    while True:
        # Step 1: accumulate available resources
        total_mc = sum(Decimal(s.mc_used) for s in hidden_sbs)
        total_fuel = sum(Decimal(s.fuel_used) for s in hidden_sbs)
        total_gas = sum(Decimal(s.gas_used) for s in hidden_sbs)

        # Step 2: check how many full ITCSubBlocks can be created
        num_full = min(
            int(total_mc // SUBBLOCK_REQUIREMENTS["McCC"]),
            int(total_fuel // SUBBLOCK_REQUIREMENTS["FUEL"]),
            int(total_gas // SUBBLOCK_REQUIREMENTS["GAS"])
        )
        if num_full == 0:
            break  # not enough resources left

        # Create unique group identifier for this batch of hidden subblocks
        import hashlib
        group_ids = sorted([s.id for s in hidden_sbs])  # Sort for consistent hashing
        group_hash = hashlib.md5(f"hidden_group_{','.join(map(str, group_ids))}".encode()).hexdigest()
        source_group_id = f"hg_{group_hash[:12]}"  # Use prefix + short hash for readability
        
        # Step 3: create ITCSubBlocks one by one
        for _ in range(num_full):
            itc_sb = ITCSubBlock(
                pentablock_id=parent_pentablock_id,
                source_pentablock_id=source_group_id,  # Store unique group ID instead of long list
                mc_used=SUBBLOCK_REQUIREMENTS["McCC"],
                fuel_used=SUBBLOCK_REQUIREMENTS["FUEL"],
                gas_used=SUBBLOCK_REQUIREMENTS["GAS"],
                previous_hash=(
                    ITCSubBlock.query.order_by(ITCSubBlock.id.desc()).first()
                ).hash if ITCSubBlock.query.count() else None,
                meta={"source": "hidden_subblocks", "group_id": source_group_id, "original_ids": group_ids},
                created_at=datetime.utcnow(),
            )
            db.session.add(itc_sb)
            db.session.flush()
            created_itc_subblocks.append(itc_sb)

            # Deduct resources from hidden subblocks incrementally
            remaining_mc = SUBBLOCK_REQUIREMENTS["McCC"]
            remaining_fuel = SUBBLOCK_REQUIREMENTS["FUEL"]
            remaining_gas = SUBBLOCK_REQUIREMENTS["GAS"]

            for sb in hidden_sbs:
                deduct_mc = min(Decimal(sb.mc_used), remaining_mc)
                deduct_fuel = min(Decimal(sb.fuel_used), remaining_fuel)
                deduct_gas = min(Decimal(sb.gas_used), remaining_gas)

                sb.mc_used -= deduct_mc
                sb.fuel_used -= deduct_fuel
                sb.gas_used -= deduct_gas

                remaining_mc -= deduct_mc
                remaining_fuel -= deduct_fuel
                remaining_gas -= deduct_gas

                if remaining_mc <= 0 and remaining_fuel <= 0 and remaining_gas <= 0:
                    break

    hidden_ids = [s.id for s in hidden_sbs]
    created_ids = [s.id for s in created_itc_subblocks]
    db.session.commit()
    try:
        app.logger.info(
            "[i3] Consolidated %d hidden subblocks (ids %s ... %s). Created ITCSubBlocks: %s",
            len(hidden_ids),
            hidden_ids[:5],
            hidden_ids[-5:],
            created_ids,
        )
    except RuntimeError:
        print(
            f"[i3] Consolidated {len(hidden_ids)} hidden subblocks "
            f"(ids {hidden_ids[:5]} ... {hidden_ids[-5:]}). "
            f"Created ITCSubBlocks: {created_ids}"
        )

    return created_itc_subblocks

def create_itc_blocks_from_subblocks(session):

    ITC_SUBBLOCKS_PER_BLOCK = 30

    # fetch subblocks that are not yet packed
    unprocessed = ITCSubBlock.query.filter(
        ITCSubBlock.pentablock_id.isnot(None)  # or however you filter them
    ).all()

    # group them into chunks of 30
    for i in range(0, len(unprocessed), ITC_SUBBLOCKS_PER_BLOCK):
        subblocks = unprocessed[i:i + ITC_SUBBLOCKS_PER_BLOCK]

        if not subblocks:
            continue

        # find last i3-block to get previous hash
        last_block = I3Block.query.order_by(I3Block.block_index.desc()).first()
        prev_hash = f"i3-block_{last_block.block_index}" if last_block else None

        new_block = I3Block(
            block_index=(last_block.block_index + 1) if last_block else 1,
            created_at=datetime.utcnow(),
            nonce=2,
            previous_hash=prev_hash,
        )

        session.add(new_block)
        session.flush()  # get new_block.id

        for sb in subblocks:
            sb.i3_block_id = new_block.id

    session.commit()


def create_main_itc_blocks(session):

    ITC_BLOCKS_PER_MAIN_BLOCK = 13

    # fetch blocks that are not yet packed into main-blocks
    unprocessed = I3Block.query.filter(
        I3Block.i3_main_block_id.is_(None)
    ).all()

    for i in range(0, len(unprocessed), ITC_BLOCKS_PER_MAIN_BLOCK):
        blocks = unprocessed[i:i + ITC_BLOCKS_PER_MAIN_BLOCK]

        if not blocks:
            continue

        # find last main-block to get previous hash
        last_main = I3MainBlock.query.order_by(I3MainBlock.main_index.desc()).first()
        prev_hash = f"i3-main-block_{last_main.main_index}" if last_main else None

        new_main = I3MainBlock(
            main_index=(last_main.main_index + 1) if last_main else 1,
            created_at=datetime.utcnow(),
            nonce=3,
            previous_hash=prev_hash,
        )

        session.add(new_main)
        session.flush()

        for blk in blocks:
            blk.i3_main_block_id = new_main.id

    session.commit()
