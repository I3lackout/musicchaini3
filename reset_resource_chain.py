from sqlalchemy import text
from extensions import db
from blockchain_models import Advertiser, AdvertisingCampaign, AdvertisingView, CampaignRating, AIAExchange, CreatorsFastTrackContract, create_notification, notify_creator_watchers, ReservoirEvent, ActionBlock, Notification, TrackBlock, TrackSubBlock, BlockchainTransaction, MusicChain, BlockchainBlock
import blockchain_models
from tx_blockchain import TxBlockchain
from app import MotorXProblemSolver, init_genesis_blocks


def reset_chain_and_bootstrap(system_user_id=1, burn_user_id=2):
    """
    Safely resets chain-related tables, zeroes MusicChain balances, seeds genesis,
    and initializes genesis blocks + MotorX engine.
    """
    tables_to_truncate = [
        "ty_blockchain"
        "transactions",
        "blocks",  
        "i3_subblock",
        "i3_block",
        "i3_main_block",
        "itc_subblock",
    ]

    # --- 1️⃣ Truncate chain tables safely ---
    db.session.execute(text("SET FOREIGN_KEY_CHECKS = 0;"))
    for table in tables_to_truncate:
        print(f"Truncating {table}…")
        db.session.execute(text(f"TRUNCATE TABLE {table};"))
    db.session.execute(text("SET FOREIGN_KEY_CHECKS = 1;"))
    db.session.commit()
    print("✅ Chain state cleared.")

    # --- 2️⃣ Reset MusicChain balances ---
    mc = db.session.query(MusicChain).first()
    if not mc:
        mc = MusicChain()
        db.session.add(mc)

    for field in [
        "musicchain_balance_money", "musicchain_balance_mccc", "musicchain_balance_fuel",
        "musicchain_balance_gas", "musicchain_balance_itc", "musicchain_generation",
        "musicchain_generation_itc", "musicchain_generation_mccc", "musicchain_generation_fuel",
        "musicchain_generation_pia", "musicchain_generation_tia", "musicchain_generation_gas",
        "musicchain_activated_itc", "musicchain_activated_mccc", "burned_total",
        "burned_fuel", "burned_gas", "burned_mccc"
    ]:
        setattr(mc, field, 0.0)
    mc.musicchain_genesis_rewarded = False
    mc.last_updated = db.func.now()
    db.session.commit()
    print("💠 MusicChain balances reset to 0.")

    # --- 3️⃣ Seed genesis transactions ---
    blockchain_models.TransactionModel.add_genesis_transactions(db.session, system_user_id, burn_user_id)
    print("🌱 Genesis transactions seeded.")

    # --- 4️⃣ Initialize missing genesis blocks ---
    init_genesis_blocks()
    print("🧱 Genesis blocks checked/initialized.")

    # --- 5️⃣ Kickstart MotorXEngine ---
    engine = MotorXProblemSolver(db.session, logger=print)
    if hasattr(engine, "build_next_block"):
        engine.build_next_block()
        print("🚀 First pentablock + subblocks created.")
    else:
        engine.run()
        print("🚀 MotorXProblemSolver run completed.")

    print("✅ Chain reset & bootstrap complete.")# Use aliased blockchain_models._BlockModel to avoid conflicts
