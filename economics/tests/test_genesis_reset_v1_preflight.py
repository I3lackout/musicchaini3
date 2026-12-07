"""Isolated Preflight & 6-Chain Rebuild Simulation Tests for Genesis Reset V1.

Runs strictly against an isolated SQLite database (no `app.py` import, no production DB access).
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
import sqlite3
import sys
from pathlib import Path

from flask import Flask
import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from extensions import db
import blockchain_models as bm
from economics.catalog import seed_catalog
from economics.models import (
    ECONOMICS_TABLES,
    EconomicsFulfillment,
    EconomicsLedgerEntry,
    EconomicsOrder,
    EconomicsProduct,
    EntitlementStatus,
    OrderStatus,
    PlaylistEntitlement,
    TrackSpotlight,
    UploadEntitlement,
)
from hybrid_bridge_models import (
    BridgeTransaction,
    IX3ChunkAuditLog,
    IX3ConsensusNode,
    IX3RuleSet,
    IX3SmartContract,
)
from i3_blockchain_pipeline import (
    I3Block,
    I3MainBlock,
    I3SubBlock,
    ITCSubBlock,
    SUBBLOCK_REQUIREMENTS,
    assemble_itc_blocks_if_ready,
)
from musicchain.core.user_trust_ledger import build_user_trust_profile
from musicchain.models.identity_chain_store import (
    CreatorAttestationRow,
    CreatorIdentityProofRow,
    CreatorIdentityRow,
)
from musicchain.models.triad_soul_store import ListenTriadEventRow, TrackSoulSnapshotRow
from routes.playtime.listen_commit_reducer import (
    persist_listen_triad_event,
    prepare_listen_commit,
    refresh_track_soul_snapshot,
)
from scripts.soft_reset_i3lockchain import (
    DEFAULT_KEEP_USER_IDS,
    create_genesis_blocks_atomic,
    execute_soft_reset,
)


def _create_isolated_app(db_path: Path) -> Flask:
    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{db_path}"
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["TESTING"] = True
    app.config["SECRET_KEY"] = "preflight-test-secret"
    db.init_app(app)

    tables = [
        bm.User.__table__,
        bm.Track.__table__,
        bm.UserListening.__table__,
        bm.TInteraction.__table__,
        bm.BlockModel.__table__,
        bm.TransactionModel.__table__,
        bm.ActionBlock.__table__,
        bm.TrackChain.__table__,
        bm.TrackBlock.__table__,
        bm.TrackSubBlock.__table__,
        bm.MusicChain.__table__,
        bm.MusicChainOnchainTreasury.__table__,
        bm.MusicChainLog.__table__,
        bm.UserTrustBlock.__table__,
        bm.UserTrustLedgerBlock.__table__,
        bm.UserI3Profile.__table__,
        bm.BannedIP.__table__,
        CreatorIdentityRow.__table__,
        CreatorIdentityProofRow.__table__,
        CreatorAttestationRow.__table__,
        ListenTriadEventRow.__table__,
        TrackSoulSnapshotRow.__table__,
        I3SubBlock.__table__,
        ITCSubBlock.__table__,
        I3Block.__table__,
        I3MainBlock.__table__,
        IX3RuleSet.__table__,
        IX3SmartContract.__table__,
        IX3ConsensusNode.__table__,
        IX3ChunkAuditLog.__table__,
        BridgeTransaction.__table__,
        *ECONOMICS_TABLES,
    ]
    with app.app_context():
        for tbl in tables:
            for col in tbl.primary_key.columns:
                if isinstance(col.type, db.BigInteger) and len(tbl.primary_key.columns) == 1:
                    col.type = db.BigInteger().with_variant(db.Integer, "sqlite")
            tbl.create(bind=db.engine, checkfirst=True)
    return app


def _seed_preflight_fixture(session) -> None:
    seed_catalog(session, update_existing=True)

    keep_usernames = {13: "MusicChain", 31: "I3LACKOUT", 103: "I3oOoMeR", 215: "!iThreei3!"}
    for uid in DEFAULT_KEEP_USER_IDS:
        is_bronze = uid == 31
        u = bm.User(
            id=uid,
            username=keep_usernames.get(uid, f"User_{uid}"),
            email=f"user{uid}@example.test",
            password_hash=f"scrypt-hash-{uid}",
            badge="Bronze" if is_bronze else "Iron",
            tier="Bronze" if is_bronze else "Iron",
            tier_history='{"Bronze":"2026-11-11T13:00:00+00:00"}' if is_bronze else "{}",
            membership_iron=not is_bronze,
            membership_bronze=is_bronze,
            is_admin=uid in (13, 31, 103),
            is_verified=uid != 224,
            email_verified=uid not in (13, 215, 218, 224),
            twofa_enabled=is_bronze,
            twofa_secret="BASE32SECRET" if is_bronze else None,
            telegram_verified=is_bronze,
            phone_verified=is_bronze,
            soundcloud="https://soundcloud.com/i3lackout" if is_bronze else None,
            mccc_balance=4.2 if uid != 13 else 287.9,
            fuel_balance=10.0,
            gas_balance=-68.7 if uid == 13 else 14.0,
            itc_balance=62.0 if uid == 13 else 0.01,
            mc_balance=Decimal("0.212") if is_bronze else Decimal("0"),
            total_uploads=9 if is_bronze else 0,
            user_total_received_listenings=12,
        )
        session.add(u)

    # Deleted tombstone (must stay preserved unless --purge-deleted-users)
    session.add(
        bm.User(
            id=104,
            username="deleted_user_104",
            email="deleted_104@example.invalid",
            password_hash="!",
            is_deleted=True,
            is_active=False,
            mccc_balance=1.03,
            fuel_balance=13.0,
            gas_balance=13.0,
        )
    )
    session.flush()

    # Creator identity + verified social proof on user 31
    session.add(
        CreatorIdentityRow(
            user_id=31,
            challenge_token="i3-proof-token-31",
            level=2,
            level_label="proof_of_control",
            social_verified=True,
        )
    )
    session.add(
        CreatorIdentityProofRow(
            id=1,
            user_id=31,
            proof_type="social",
            proof_url="https://www.instagram.com/ithreelackout/",
            platform="instagram",
            status="verified",
            verified_at=datetime.utcnow(),
        )
    )

    # Real economics order, fulfillment, entitlements & audit ledger entry
    product = session.query(EconomicsProduct).filter_by(sku="upload-pass-1").first()
    order = EconomicsOrder(
        reference="I3-ORD-TEST-31",
        user_id=31,
        product_id=product.id,
        quantity=1,
        currency="MCCC",
        unit_price_minor=33,
        base_amount_minor=33,
        amount_minor=33,
        status=OrderStatus.FULFILLED,
        paid_at=datetime.now(timezone.utc),
        fulfilled_at=datetime.now(timezone.utc),
    )
    session.add(order)
    session.flush()
    session.add(
        EconomicsFulfillment(
            order_id=order.id,
            user_id=31,
            fulfillment_type="upload_entitlement",
            details_json={"upload_credits": 1},
        )
    )
    session.add(
        UploadEntitlement(
            user_id=31,
            order_id=order.id,
            quantity=1,
            status=EntitlementStatus.ACTIVE,
            source="purchase",
        )
    )
    session.add(
        PlaylistEntitlement(
            user_id=103,
            order_id=order.id,
            quantity=1,
            status=EntitlementStatus.ACTIVE,
            source="purchase",
        )
    )
    session.add(
        EconomicsLedgerEntry(
            user_id=31,
            order_id=order.id,
            resource="mccc",
            delta=-0.33,
            balance_before=1.0,
            balance_after=0.67,
            note="Upload pass order",
        )
    )

    # WAF ban + iX3 config/consensus
    session.add(bm.BannedIP(ip="203.0.113.99", reason="WAF preflight test"))
    session.add(IX3RuleSet())
    contract = IX3SmartContract(
        owner_id=31,
        contract_type="tunnel",
        tunnel_address="ix3:test31",
        pow_difficulty=2,
        pos_requirement=Decimal("10"),
        status="cancelled",
    )
    session.add(contract)
    session.flush()
    session.add(IX3ConsensusNode(user_id=31, contract_id=contract.id, mode="pow", work_submitted=2))

    # Runtime test data (must be cleared during soft reset)
    track = bm.Track(
        id=10,
        user_id=31,
        artist_id=31,
        title="Test Track",
        trackname="test_track",
        artistname="I3LACKOUT",
        audio_filename="test.mp3",
        track_image_filename="test.png",
    )
    session.add(track)
    session.flush()
    session.add(
        TrackSpotlight(
            track_id=track.id,
            user_id=31,
            source="paid",
            order_id=order.id,
            starts_at=datetime.now(timezone.utc) - timedelta(hours=1),
            ends_at=datetime.now(timezone.utc) + timedelta(days=2),
        )
    )
    session.add(
        bm.ActionBlock(
            action_type="UPLOAD_TRACK",
            actor_user_id=31,
            payload={"track_id": track.id},
            block_hash="a" * 64,
            previous_confirmation_hash="0" * 64,
            confirmation_hash="b" * 64,
        )
    )
    tb = bm.TrackBlock(
        previous_hash="0" * 64,
        block_hash="c" * 64,
        track_count=1,
        type="snapshot",
        reason="test",
    )
    session.add(tb)
    session.flush()
    session.add(bm.TrackChain(block_id=tb.id, track_id=track.id, reason="test"))
    session.add(
        bm.BlockModel(
            index=0,
            block_type="genesis",
            previous_hash="0",
            proof="100",
            nonce=13,
            hash="g0" * 32,
        )
    )
    session.add(
        bm.BlockModel(
            index=3,
            block_type="listenings",
            previous_hash="g0" * 32,
            proof="100",
            nonce=1,
            hash="runtime3" * 8,
            user_id=103,
            creator_id=31,
            track_id=track.id,
            committed_playtime=45.0,
            is_mined=True,
        )
    )
    session.add(bm.I3SubBlock(id=1, mc_used=Decimal("1"), fuel_used=Decimal("1"), gas_used=Decimal("1"), previous_hash="0" * 64))
    session.add(
        bm.UserTrustBlock(
            id=1,
            user_id=31,
            block_index=0,
            event_type="upload",
            category="creator",
            score_delta=1.0,
            block_hash="t" * 64,
        )
    )
    session.add(
        bm.UserTrustLedgerBlock(
            id=1,
            user_id=31,
            block_index=0,
            window_days=13,
            timestamp_start=datetime.utcnow() - timedelta(days=13),
            timestamp_end=datetime.utcnow(),
            block_hash="l" * 64,
        )
    )
    session.commit()


def test_sqlite_backup_and_restore_roundtrip(tmp_path: Path):
    primary_db = tmp_path / "primary.sqlite"
    backup_sql = tmp_path / "backup.sql"
    restored_db = tmp_path / "restored.sqlite"

    app = _create_isolated_app(primary_db)
    with app.app_context():
        _seed_preflight_fixture(db.session)
        db.session.remove()
        db.engine.dispose()

    # Backup primary DB to SQL script
    src_conn = sqlite3.connect(primary_db)
    backup_sql.write_text("\n".join(src_conn.iterdump()), encoding="utf-8")
    src_conn.close()
    assert backup_sql.stat().st_size > 1000

    # Restore backup into fresh isolated DB
    dst_conn = sqlite3.connect(restored_db)
    dst_conn.executescript(backup_sql.read_text(encoding="utf-8"))
    dst_conn.commit()
    user_cnt = dst_conn.execute('SELECT COUNT(*) FROM "user"').fetchone()[0]
    bronze = dst_conn.execute('SELECT tier, twofa_enabled FROM "user" WHERE id = 31').fetchone()
    order_cnt = dst_conn.execute("SELECT COUNT(*) FROM economics_order").fetchone()[0]
    ban_cnt = dst_conn.execute("SELECT COUNT(*) FROM banned_ips").fetchone()[0]
    dst_conn.close()

    assert user_cnt == 11  # 10 kept + 1 deleted_user_104
    assert tuple(bronze) == ("Bronze", 1)
    assert order_cnt == 1
    assert ban_cnt == 1


def test_soft_reset_preserves_memberships_2fa_socials_economics_tombstones_and_waf(tmp_path: Path):
    db_file = tmp_path / "preflight_reset.sqlite"
    app = _create_isolated_app(db_file)
    try:
        with app.app_context():
            _seed_preflight_fixture(db.session)
            before_blocks = db.session.query(bm.BlockModel).count()

            # Dry-run MUST NOT mutate runtime rows
            dry = execute_soft_reset(db.session, keep_user_ids=DEFAULT_KEEP_USER_IDS, execute=False)
            assert dry["executed"] is False
            assert db.session.query(bm.Track).count() == 1
            assert db.session.query(bm.BlockModel).count() == before_blocks

            # Live isolated soft reset
            res = execute_soft_reset(db.session, keep_user_ids=DEFAULT_KEEP_USER_IDS, execute=True)
            assert res["executed"] is True

            # Runtime test tables cleared
            assert db.session.query(bm.Track).count() == 0
            assert db.session.query(bm.ActionBlock).count() == 0
            assert db.session.query(bm.TrackChain).count() == 0
            assert db.session.query(bm.TrackBlock).count() == 0
            assert db.session.query(I3SubBlock).count() == 0
            assert db.session.query(bm.UserTrustBlock).count() == 0
            assert db.session.query(bm.UserTrustLedgerBlock).count() == 0
            assert db.session.query(TrackSpotlight).count() == 0

            # Genesis Blocks 0, 1, 2 + 9 txs + MusicChain + Treasury cleanly built
            blocks = db.session.query(bm.BlockModel).order_by(bm.BlockModel.index.asc()).all()
            assert [(b.index, b.block_type) for b in blocks] == [
                (0, "genesis"),
                (1, "pentablock-genesis"),
                (2, "itc-genesis"),
            ]
            assert db.session.query(bm.TransactionModel).count() == 9
            mc = db.session.query(bm.MusicChain).filter_by(id=1).one()
            assert mc.musicchain_balance_mccc == pytest.approx(322.0)
            assert mc.musicchain_balance_itc == pytest.approx(31.0)
            treasury = db.session.query(bm.MusicChainOnchainTreasury).first()
            assert treasury is not None and Decimal(treasury.balance_mccc) == Decimal("0")

            # Membership, 2FA, Telegram, Phone, Socials & Auth on User #31 preserved
            u31 = db.session.get(bm.User, 31)
            assert u31.badge == "Bronze"
            assert u31.tier == "Bronze"
            assert u31.membership_bronze is True
            assert "c" in u31.tier_history or "Bronze" in u31.tier_history
            assert u31.twofa_enabled is True
            assert u31.twofa_secret == "BASE32SECRET"
            assert u31.telegram_verified is True
            assert u31.phone_verified is True
            assert u31.soundcloud == "https://soundcloud.com/i3lackout"
            assert u31.password_hash == "scrypt-hash-31"
            # Test counters & unbacked negative/gameplay balances reconciled
            assert u31.total_uploads == 0
            assert u31.mccc_balance == pytest.approx(0.0)
            assert u31.free_mccc == pytest.approx(3.1333)
            assert u31.free_fuel == pytest.approx(15.0)
            assert u31.free_gas == pytest.approx(31.0)
            assert u31.freebie_claimed_at is None
            u13 = db.session.get(bm.User, 13)
            assert u13.gas_balance == pytest.approx(0.0)

            # Creator Identity, Deleted Tombstones, Real Economics, WAF & iX3 preserved
            assert db.session.query(CreatorIdentityRow).count() == 1
            assert db.session.query(CreatorIdentityProofRow).filter_by(status="verified").count() == 1
            assert db.session.get(bm.User, 104).is_deleted is True
            assert db.session.query(EconomicsOrder).count() == 1
            assert db.session.query(EconomicsFulfillment).count() == 1
            assert db.session.query(UploadEntitlement).filter_by(status=EntitlementStatus.ACTIVE).count() == 1
            assert db.session.query(PlaylistEntitlement).filter_by(status=EntitlementStatus.ACTIVE).count() == 1
            assert db.session.query(EconomicsLedgerEntry).count() == 1
            assert db.session.query(EconomicsProduct).count() >= 10
            assert db.session.query(bm.BannedIP).count() == 1
            assert db.session.query(IX3RuleSet).count() == 1
            assert db.session.query(IX3SmartContract).filter_by(owner_id=31).count() == 1
            assert db.session.query(IX3ConsensusNode).count() == 1

            db.session.remove()
            db.engine.dispose()
    finally:
        pass


def test_genesis_atomic_rollback_and_idempotency(tmp_path: Path):
    db_file = tmp_path / "atomic_test.sqlite"
    app = _create_isolated_app(db_file)
    with app.app_context():
        _seed_preflight_fixture(db.session)
        before_tracks = db.session.query(bm.Track).count()
        before_blocks = db.session.query(bm.BlockModel).count()

        with pytest.raises(RuntimeError, match="Simulated mid-genesis failure"):
            execute_soft_reset(
                db.session,
                keep_user_ids=DEFAULT_KEEP_USER_IDS,
                execute=True,
                simulate_genesis_error=True,
            )

        # Full rollback verified: zero partial genesis, original rows intact
        assert db.session.query(bm.Track).count() == before_tracks
        assert db.session.query(bm.BlockModel).count() == before_blocks

        # Execute cleanly then test idempotency
        execute_soft_reset(db.session, keep_user_ids=DEFAULT_KEEP_USER_IDS, execute=True)
        b_first = [b.hash for b in db.session.query(bm.BlockModel).order_by(bm.BlockModel.index.asc()).all()]
        create_genesis_blocks_atomic(db.session, force_replace=False)
        db.session.commit()
        b_second = [b.hash for b in db.session.query(bm.BlockModel).order_by(bm.BlockModel.index.asc()).all()]
        assert b_first == b_second
        assert db.session.query(bm.TransactionModel).count() == 9

        db.session.remove()
        db.engine.dispose()


def test_six_chains_auto_rebuild_after_soft_reset(tmp_path: Path):
    db_file = tmp_path / "six_chains.sqlite"
    app = _create_isolated_app(db_file)
    with app.app_context():
        _seed_preflight_fixture(db.session)
        execute_soft_reset(db.session, keep_user_ids=DEFAULT_KEEP_USER_IDS, execute=True)

        # Chain 1: Core Block #3 chaining from Block #2 + I3SubBlock chaining from "0"*64
        b2 = db.session.query(bm.BlockModel).filter_by(index=2).one()
        b3 = bm.BlockModel(
            index=3,
            block_type="listenings",
            previous_hash=b2.hash,
            proof="100",
            nonce=1,
            hash="b3_" + "0" * 61,
            user_id=103,
            creator_id=31,
            committed_playtime=60.0,
            is_mined=True,
        )
        db.session.add(b3)
        db.session.flush()
        sub1 = I3SubBlock(
            id=1,
            pentablock_id=b3.id,
            mc_used=Decimal("3.433333333"),
            fuel_used=Decimal("1.7"),
            gas_used=Decimal("1.733333333"),
            previous_hash="0" * 64,
        )
        db.session.add(sub1)

        # Chain 2: ActionBlock chains cleanly from Block #3 and links ab1 -> ab2 via confirmation_hash
        ab1 = bm.ActionBlock(
            action_type="UPLOAD_TRACK",
            actor_user_id=31,
            block_hash="ab1_" + "0" * 60,
            confirmation_hash="cf1_" + "0" * 60,
        )
        db.session.add(ab1)
        db.session.flush()
        assert ab1.previous_confirmation_hash in (None, "0" * 64)
        assert ab1.prev_hash == b3.hash

        ab2 = bm.ActionBlock(
            action_type="LIKE_TRACK",
            actor_user_id=103,
            target_user_id=31,
            block_hash="ab2_" + "0" * 60,
            confirmation_hash="cf2_" + "0" * 60,
        )
        db.session.add(ab2)
        db.session.flush()
        assert ab2.previous_confirmation_hash == ab1.confirmation_hash
        assert ab2.prev_hash == ab1.confirmation_hash

        # Chain 3: Track + TrackBlock + TrackChain + ListenTriad + TrackSoulSnapshot
        new_track = bm.Track(
            id=1,
            user_id=31,
            artist_id=31,
            title="Post-Reset Premiere",
            trackname="post_reset_premiere",
            artistname="I3LACKOUT",
            audio_filename="premiere.mp3",
            track_image_filename="premiere.png",
            genre="Electronic",
        )
        db.session.add(new_track)
        db.session.flush()
        tb1 = bm.TrackBlock(
            block_hash="tb1_" + "0" * 60,
            track_count=1,
            type="upload",
            reason="first_upload_after_reset",
        )
        db.session.add(tb1)
        db.session.flush()
        assert tb1.previous_hash is not None
        tc1 = bm.TrackChain(block_id=tb1.id, track_id=new_track.id, reason="first_upload_after_reset")
        db.session.add(tc1)
        commit = prepare_listen_commit(
            track_id=new_track.id,
            listener_id=103,
            creator_id=31,
            seconds=45.0,
            rewards_flat={"creator_mccc": 0.1, "listener_mccc": 0.05},
        )
        assert persist_listen_triad_event(db.session, commit) is True
        refresh_track_soul_snapshot(db.session, new_track.id)

        # Chain 4: UserTrustLedgerBlock rebuilds cleanly with verified signals preserved
        trust_profile = build_user_trust_profile(db.session, 31)
        assert trust_profile["ledger_block"] is not None
        assert trust_profile["ledger_block"]["block_index"] == 0
        assert trust_profile["verification"]["twofa_enabled"] is True

        # Chain 5: IX3 RuleSet & Chunk/Bridge post-reset operation without phantom user_id=1
        ruleset = db.session.query(IX3RuleSet).first()
        assert ruleset is not None and float(ruleset.itc_to_mccc_rate) == pytest.approx(0.65)
        db.session.add(IX3ChunkAuditLog(block_id=b2.id))
        db.session.add(
            BridgeTransaction(
                user_id=31,
                direction="ascend",
                mccc_used=Decimal("10"),
                fuel_used=Decimal("5"),
                gas_used=Decimal("5"),
                itc_generated=Decimal("1"),
                mc_generated=Decimal("1"),
                tunnel_hash="th_" + "0" * 61,
            )
        )

        # Chain 6: Preserved Economics Catalog & UploadEntitlement consumption post-reset
        ent = (
            db.session.query(UploadEntitlement)
            .filter_by(user_id=31, status=EntitlementStatus.ACTIVE)
            .first()
        )
        assert ent is not None
        ent.status = EntitlementStatus.CONSUMED
        ent.consumed_track_id = new_track.id
        ent.consumed_at = datetime.now(timezone.utc)
        db.session.commit()

        assert db.session.query(bm.BlockModel).count() >= 4
        assert db.session.query(bm.TrackChain).count() == 1
        assert db.session.query(bm.UserTrustLedgerBlock).filter_by(user_id=31).count() == 1
        assert db.session.query(TrackSoulSnapshotRow).filter_by(track_id=new_track.id).count() == 1
        assert db.session.query(UploadEntitlement).filter_by(user_id=31, status=EntitlementStatus.CONSUMED).count() == 1

        db.session.remove()
        db.engine.dispose()


def test_subblock_to_i3block_and_mainblock_aggregation(tmp_path: Path):
    """Verify 30 I3SubBlocks -> 1 I3Block and 13 I3Blocks -> 1 I3MainBlock using real mc_used fields."""
    db_file = tmp_path / "i3_agg.sqlite"
    app = _create_isolated_app(db_file)
    with app.app_context():
        _seed_preflight_fixture(db.session)
        execute_soft_reset(db.session, keep_user_ids=DEFAULT_KEEP_USER_IDS, execute=True)

        # Phase A: Insert 30 subblocks and verify 1 I3Block is assembled
        prev_sb_hash = "0" * 64
        for idx in range(1, 31):
            sb = I3SubBlock(
                mc_used=SUBBLOCK_REQUIREMENTS["McCC"],
                fuel_used=SUBBLOCK_REQUIREMENTS["FUEL"],
                gas_used=SUBBLOCK_REQUIREMENTS["GAS"],
                previous_hash=prev_sb_hash,
            )
            db.session.add(sb)
        db.session.commit()

        assemble_itc_blocks_if_ready()

        i3_blocks = db.session.query(I3Block).order_by(I3Block.block_index.asc()).all()
        assert len(i3_blocks) == 1
        assert len(i3_blocks[0].subblock_ids) == 30
        assert i3_blocks[0].mc_used > Decimal("102")
        assert i3_blocks[0].fuel_used == Decimal("51.000000000")
        assert i3_blocks[0].hash and len(i3_blocks[0].hash) == 64
        assert db.session.query(I3MainBlock).count() == 0

        # Phase B: Insert 12 * 30 = 360 more subblocks (total 390 -> 13 I3Blocks -> 1 I3MainBlock)
        for _ in range(360):
            db.session.add(
                I3SubBlock(
                    mc_used=SUBBLOCK_REQUIREMENTS["McCC"],
                    fuel_used=SUBBLOCK_REQUIREMENTS["FUEL"],
                    gas_used=SUBBLOCK_REQUIREMENTS["GAS"],
                    previous_hash=prev_sb_hash,
                )
            )
        db.session.commit()

        assemble_itc_blocks_if_ready()

        all_i3 = db.session.query(I3Block).order_by(I3Block.block_index.asc()).all()
        mains = db.session.query(I3MainBlock).order_by(I3MainBlock.main_index.asc()).all()
        assert len(all_i3) == 13
        assert len(mains) == 1
        assert len(mains[0].i3_block_ids) == 13
        assert all(b.i3_main_block_id == mains[0].id for b in all_i3)
        assert mains[0].mc_used == sum(b.mc_used for b in all_i3)
        assert mains[0].hash and len(mains[0].hash) == 64

        db.session.remove()
        db.engine.dispose()


def test_reconcile_mode_preserves_paid_ledger_obligations_and_reports_unfulfilled(tmp_path: Path):
    """Verify --balance-mode=reconcile keeps net positive ledger claims & flags unfulfilled PAID orders."""
    db_file = tmp_path / "reconcile_obligations.sqlite"
    app = _create_isolated_app(db_file)
    with app.app_context():
        _seed_preflight_fixture(db.session)
        # User 103 (I3oOoMeR) had test/gameplay 4.2 McCC, receives +25 McCC resource pack + +5 pinteractions,
        # and spent -5 McCC internally -> net paid ledger claim MUST preserve 20.0 McCC + 5 pinteractions!
        prod = db.session.query(EconomicsProduct).filter_by(sku="upload-pass-1").first()
        paid_unfulfilled = EconomicsOrder(
            reference="I3-ORD-PAID-OPEN-103",
            user_id=103,
            product_id=prod.id,
            quantity=1,
            currency="EUR",
            unit_price_minor=499,
            base_amount_minor=499,
            amount_minor=499,
            status=OrderStatus.PAID,
            paid_at=datetime.now(timezone.utc),
        )
        db.session.add(paid_unfulfilled)
        db.session.flush()
        db.session.add_all([
            EconomicsLedgerEntry(
                user_id=103,
                order_id=paid_unfulfilled.id,
                resource="mccc",
                delta=25.0,
                note="Paid resource pack credit",
            ),
            EconomicsLedgerEntry(
                user_id=103,
                order_id=paid_unfulfilled.id,
                resource="mccc",
                delta=-5.0,
                note="Subsequent internal spend",
            ),
            EconomicsLedgerEntry(
                user_id=103,
                order_id=paid_unfulfilled.id,
                resource="pinteractions",
                delta=5.0,
                note="Paid PIA credit",
            ),
        ])
        db.session.commit()

        plan = execute_soft_reset(db.session, keep_user_ids=DEFAULT_KEEP_USER_IDS, execute=True)
        assert any("I3-ORD-PAID-OPEN-103" in w for w in plan["economic_warnings"])

        u103 = db.session.get(bm.User, 103)
        assert u103.mccc_balance == pytest.approx(20.0)
        assert u103.purchased_pinteractions == 5
        assert u103.pinteraction_balance == 5
        assert db.session.query(EconomicsOrder).filter_by(reference="I3-ORD-PAID-OPEN-103", status=OrderStatus.PAID).count() == 1
        assert db.session.query(PlaylistEntitlement).filter_by(user_id=103, status=EntitlementStatus.ACTIVE).count() == 1

        db.session.remove()
        db.engine.dispose()
