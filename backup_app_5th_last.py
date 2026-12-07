from flask import Flask, session, request, jsonify, render_template, redirect, url_for, flash, send_file, make_response, g, current_app, has_app_context
from flask_login import LoginManager, login_user, current_user, logout_user, login_required, UserMixin
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from flask_migrate import Migrate
from flask_cors import CORS
from flask_session import Session
from flask_caching import Cache
from flask_talisman import Talisman
from werkzeug.utils import secure_filename
from werkzeug.exceptions import NotFound
from dotenv import load_dotenv
from datetime import datetime, timezone, timedelta
from pydub import AudioSegment
from sqlalchemy.exc import IntegrityError
from sqlalchemy.dialects.mysql import JSON
from sqlalchemy import DECIMAL
from sqlalchemy import CheckConstraint
from sqlalchemy.orm import joinedload, aliased
import os
import redis
import uuid
import logging
from celery import Celery
from functools import wraps
from urllib.parse import quote_plus
from sqlalchemy import or_
import decimal
from decimal import Decimal, InvalidOperation
from math import ceil
from celery.schedules import crontab
from mutagen import File as MutagenFile
import pytz
from urllib.parse import unquote_plus
from jinja2 import TemplateNotFound, UndefinedError
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy import func, case
from sqlalchemy import event
from sqlalchemy.orm import mapper
from sqlalchemy.orm import aliased
from sqlalchemy.orm import validates
import time
from sqlalchemy import Column, Integer, String, DateTime, Text
from sqlalchemy.dialects.mysql import LONGTEXT
from flask import has_app_context
import hashlib
import json
from datetime import datetime, timedelta
from sqlalchemy import Column, Integer, String, Float, ForeignKey, DateTime, Text, and_
from sqlalchemy.orm import relationship
from datetime import datetime
from collections import defaultdict
from time import time
from flask import Flask, request, send_from_directory, abort, redirect, url_for
from werkzeug.utils import secure_filename
from sqlalchemy.orm import sessionmaker
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
import os
import subprocess  # Ensure subprocess is imported
import matplotlib
matplotlib.use('Agg')  # Use a non-GUI backend
import matplotlib.pyplot as plt
import numpy as np
from pydub import AudioSegment
import librosa
from scipy.ndimage import uniform_filter1d
import soundfile as sf
import numpy as np
import librosa
import matplotlib.pyplot as plt
from scipy.ndimage import uniform_filter1d
import soundfile as sf
import sqlite3
from tx_blockchain import TxBlockchain
from blockchain_base import Blockchaini3, BlockchainBlock
from blockchain_transaction import BlockchainTransaction
from blockchain_models import (User, Artist, Track, TrackChain, TrackBlock, TrackSubBlock, BlockModel, TransactionModel, NodeModel, UserContributionModel, PInteraction, TInteraction,
                            Generation, Trade, ShopPurchase, CoinPurchase, TradeOffer, TradeHistory, FeatureRequest, UserPurchase,
                            TopUp, McCC, StreamInteraction, LiveSession, Fuel, Gas, UserEffectificienty, UserReposts, UserReposting,
                            TrackLikenings, LikedTracks, UserComments, Notification, UserLike, UserListening, UserRepost, TrackFollower,
                            Downloadings, Commentings, UserFavourite, UserFollower, MusicChain)
from mining import (create_and_mine_pentablock, perform_resource_generation, pentapool, mine_tx_block_from_pentapool, get_pentapool_activity_progress,
                    get_pentapool_activity_status )
from itc_block_helper import initialize_genesis_blocks
from i3_blockchain_pipeline import I3SubBlock, ITCSubBlock, I3Block, I3MainBlock, process_mined_pentablock, consolidate_min_hidden_subblocks, create_itc_blocks_from_subblocks, create_main_itc_blocks
from extensions import db 
from uuid import uuid4
from flask_apscheduler import APScheduler

# Load environment variables
load_dotenv()

# Initialize Flask app
app = Flask(__name__, static_url_path='/static', static_folder='static', template_folder='templates')

# Base Config
app.config['ENV'] = os.getenv("FLASK_ENV", "development")
app.config['DEBUG'] = app.config['ENV'] == "development"
app.config['SECRET_KEY'] = os.getenv("SECRET_KEY", "fallback-default-key")

# Static/Upload
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'static', 'uploads')
AudioSegment.converter = "/usr/bin/ffmpeg"

# Database Config
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv("DATABASE_URL", 'mysql+mysqlconnector://MusicChainiThreeUser:TestZ123@localhost/MusicChainDatabase')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SQLALCHEMY_POOL_RECYCLE'] = 3600

# Session Config (Redis)
app.config['SESSION_TYPE'] = 'redis'
app.config['SESSION_PERMANENT'] = False
app.config['SESSION_USE_SIGNER'] = True
app.config['SESSION_KEY_PREFIX'] = "flask_session:"
app.config['SESSION_REDIS'] = redis.Redis(host='localhost', port=6380, db=0)
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(minutes=13)
app.config['MAX_CONTENT_LENGTH'] = 200 * 1024 * 1024
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SECURE'] = app.config['ENV'] == 'production'
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

# CORS
CORS(app, supports_credentials=True, origins="http://musicchaini3.com")

# Redis + Caching
cache = Cache(app, config={'CACHE_TYPE': 'simple'})

# Security
talisman = Talisman(app, content_security_policy=None)

# Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Ensure Celery configuration is set
app.config.update(
    BROKER_URL='redis://localhost:6380/0',  # Correct key for broker URL
    RESULT_BACKEND='redis://localhost:6380/0',  # Correct key for result backend
    TASK_SERIALIZER='json',
    RESULT_SERIALIZER='json',
    ACCEPT_CONTENT=['json'],
    TIMEZONE='UTC',
    ENABLE_UTC=True
)

# Initialize Extensions
db.init_app(app)


with app.app_context():
    blockchain = TxBlockchain(db.session)
    # optionally load chain from DB here, if separate method:
    blockchain.load_chain_from_db()

# Assign blockchain instance to app for global access
app.blockchain = blockchain


with app.app_context():
    blockchain.load_chain_from_db()
    blockchain.maybe_award_genesis_rewards(db.session)


bcrypt = Bcrypt(app)
migrate = Migrate(app, db)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
session_ext = Session(app)
session_ext.init_app(app)

from sqlalchemy import event
@event.listens_for(BlockModel, "before_update")
def prevent_genesis_update(mapper, connection, target):
    if target.index in (0, 1, 2):
        raise Exception("Genesis blocks cannot be modified.")


# app.py
if os.getenv("INIT_GENESIS") == "true":
    with app.app_context():
        db_session = db.session
        initialize_genesis_blocks(db_session)

import atexit

ITC_SUBBLOCKS_PER_BLOCK = 30
ITC_BLOCKS_PER_MAIN_BLOCK = 13 

import json
from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler
import atexit

def create_itc_blocks_from_subblocks(app):
    ITC_SUBBLOCKS_PER_BLOCK = 30
    with app.app_context():
        unprocessed = ITCSubBlock.query.filter(
            ITCSubBlock.i3_block_id.is_(None)
        ).order_by(ITCSubBlock.id.asc()).all()

        if not unprocessed:
            app.logger.info("[i3] No unprocessed ITCSubBlocks available")
            return

        last_block = I3Block.query.order_by(I3Block.block_index.desc()).first()
        prev_hash = last_block.hash if last_block else None
        new_block_index = (last_block.block_index + 1) if last_block else 1

        if len(unprocessed) < ITC_SUBBLOCKS_PER_BLOCK:
            app.logger.info(
                f"[i3] Not enough ITCSubBlocks to form a full I3Block "
                f"({len(unprocessed)}/{ITC_SUBBLOCKS_PER_BLOCK})"
            )
            return

        subblocks = unprocessed[:ITC_SUBBLOCKS_PER_BLOCK]

        # JSON transactions
        tx_json = [
            {
                "subblock_id": sb.id,
                "McCC": float(sb.mc_used),
                "FUEL": float(sb.fuel_used),
                "GAS": float(sb.gas_used),
                "ITC": 0.033333333
            }
            for sb in subblocks
        ]

        # 🔥 aggregate subblock usage
        total_mc = sum(float(sb.mc_used) for sb in subblocks)
        total_fuel = sum(float(sb.fuel_used) for sb in subblocks)
        total_gas = sum(float(sb.gas_used) for sb in subblocks)
        minted_itc = 1.0   # 30 × 0.0333…

        new_block = I3Block(
            block_index=new_block_index,
            created_at=datetime.utcnow(),
            nonce=2,
            previous_hash=prev_hash,
            hash=f"i3-block_{new_block_index}",
            transactions_json=tx_json,
            mc_used=total_mc,        # ✅ now stored
            fuel_used=total_fuel,    # ✅ now stored
            gas_used=total_gas,      # ✅ now stored
            minted_itc=minted_itc    # ✅ now stored
        )
        db.session.add(new_block)
        db.session.flush()

        first_sb_hash = None
        subblock_ids = []
        for idx, sb in enumerate(subblocks):
            sb.i3_block_id = new_block.id
            sb.hash = f"itc-subblock_{sb.id}"
            sb.previous_hash = prev_hash if idx == 0 else first_sb_hash
            if idx == 0:
                first_sb_hash = sb.hash
            subblock_ids.append(sb.id)
            db.session.add(sb)

        new_block.subblock_ids = json.dumps(subblock_ids)
        db.session.commit()

        app.logger.info(
            f"[i3] Created I3Block {new_block.hash} with {len(subblocks)} subblocks\n"
            f"    Totals — McCC: {total_mc}, FUEL: {total_fuel}, GAS: {total_gas}, ITC: {minted_itc}\n"
            f"    🟧 ITC Subblocks:\n" +
            "\n".join(
                f"        SubBlock #{sb.id} — McCC: {float(sb.mc_used)}, "
                f"FUEL: {float(sb.fuel_used)}, GAS: {float(sb.gas_used)}"
                for sb in subblocks
            )
        )


def create_main_itc_blocks(app):
    ITC_BLOCKS_PER_MAIN_BLOCK = 13
    with app.app_context():
        unprocessed = I3Block.query.filter(
            I3Block.i3_main_block_id.is_(None)
        ).order_by(I3Block.block_index.asc()).all()

        if not unprocessed:
            app.logger.info("[i3] No unprocessed I3Blocks for Main block creation")
            return

        last_main = I3MainBlock.query.order_by(I3MainBlock.main_index.desc()).first()
        prev_hash = last_main.hash if last_main else None
        new_main_index = (last_main.main_index + 1) if last_main else 1

        # Fetch the MusicChain row (assuming only one)
        musicchain = MusicChain.query.first()
        if not musicchain:
            musicchain = MusicChain()
            db.session.add(musicchain)
            db.session.commit()

        for i in range(0, len(unprocessed), ITC_BLOCKS_PER_MAIN_BLOCK):
            blocks = unprocessed[i:i + ITC_BLOCKS_PER_MAIN_BLOCK]
            if len(blocks) < ITC_BLOCKS_PER_MAIN_BLOCK:
                app.logger.info(f"[i3] Not enough I3Blocks to form a full Main block ({len(blocks)}/{ITC_BLOCKS_PER_MAIN_BLOCK})")
                break

            # Aggregate totals
            total_mc = float(sum(b.mc_used for b in blocks))
            total_fuel = float(sum(b.fuel_used for b in blocks))
            total_gas = float(sum(b.gas_used for b in blocks))
            total_itc = float(sum(b.minted_itc for b in blocks))

            # Summary transaction for main block
            aggregated_tx = [{
                "description": f"{len(blocks)} new ITC(s) minted",
                "ITC": 13,
                "mc_used": total_mc,
                "fuel_used": total_fuel,
                "gas_used": total_gas
            }]

            # Update MusicChain balances
            musicchain.musicchain_balance_itc += 13

            new_main = I3MainBlock(
                main_index=new_main_index,
                created_at=datetime.utcnow(),
                mc_used=total_mc,
                fuel_used=total_fuel,
                gas_used=total_gas,
                itc_minted=13,
                nonce=3,
                previous_hash=prev_hash,
                hash=f"i3-main-block_{new_main_index}",
                transactions_json=json.dumps(aggregated_tx)
            )
            db.session.add(new_main)
            db.session.flush()

            first_block_hash = None
            block_ids = []
            for idx, blk in enumerate(blocks):
                blk.i3_main_block_id = new_main.id
                block_ids.append(blk.id)
                blk.previous_hash = prev_hash if idx == 0 else first_block_hash
                if idx == 0:
                    first_block_hash = blk.hash
                db.session.add(blk)

            new_main.i3_block_ids = json.dumps(block_ids)
            db.session.commit()

            app.logger.info(
                f"[i3] Created I3MainBlock {new_main.hash} with I3Blocks {[b.block_index for b in blocks]}\n"
                f"    Aggregated totals — McCC: {total_mc}, FUEL: {total_fuel}, GAS: {total_gas}, ITC: {total_itc}\n"
                f"    Transactions included: {len(aggregated_tx)} summary transaction(s)\n"
                f"    Updated MusicChain Balance — ITC: {musicchain.musicchain_balance_itc}"
            )

            prev_hash = new_main.hash
            new_main_index += 1

def init_i3_scheduler(app):
    scheduler = BackgroundScheduler()

    def job_create_itc_blocks():
        try:
            app.logger.info("[i3-scheduler] Running ITC block creation task...")
            create_itc_blocks_from_subblocks(app)
            create_main_itc_blocks(app)
        except Exception as e:
            app.logger.exception(f"[i3-scheduler] Error during ITC block creation: {e}")

    def job_hidden_subblocks():
        with app.app_context():
            try:
                hidden_ids = [
                    s.id for s in I3SubBlock.query.filter(
                        (I3SubBlock.mc_used > 0) |
                        (I3SubBlock.fuel_used > 0) |
                        (I3SubBlock.gas_used > 0)
                    ).all()
                ]
                if hidden_ids:
                    consolidate_min_hidden_subblocks(hidden_ids)
            except Exception as e:
                app.logger.exception(f"[i3-scheduler] Error during hidden subblock consolidation: {e}")

    # Add jobs
    scheduler.add_job(job_create_itc_blocks, trigger='interval', minutes=1, id='i3_blockchain_job')
    scheduler.add_job(job_hidden_subblocks, trigger='interval', minutes=1, id='hidden_subblocks_job')

    scheduler.start()
    atexit.register(lambda: scheduler.shutdown())
    app.logger.info("[i3-scheduler] Scheduler initialized with ITC + hidden subblock tasks")
    return app

def initialize_genesis_blocks(db_session):
    existing_blocks = db_session.query(BlockModel).order_by(BlockModel.index.asc()).all()
    if existing_blocks and existing_blocks[0].index == 0:
        print("Genesis blocks already initialized.")
        return
    # create genesis blocks here

def initialize_genesis_blocks(db_session):
    existing_blocks = db_session.query(BlockModel).filter_by(index=0).all()
    
    if len(existing_blocks) >= 3:
        print("3 genesis blocks exist.")

        # Check if reward was already given
        existing_reward = db_session.query(BlockchainTransaction).filter_by(
            tx_type='reward',
            amount=31,
            to_user=0  # or your system user ID
        ).first()

        if not existing_reward:
            print("Granting 31 ITC reward to system.")
            reward_tx = BlockchainTransaction(
                from_user=None,
                to_user=0,  # system or admin user ID
                amount=31,
                tx_type='reward',
                data='One-time ITC reward for chain creation',
                timestamp=datetime.utcnow()
            )
            db_session.add(reward_tx)

            # Optionally commit to a dummy block or leave unmined
            db_session.commit()
        else:
            print("31 ITC reward already granted.")

# --- Constants ---
MCCC_PER_SEC = {'listener': 0.0000003521316, 'creator': 0.00000000361, 'chain': 0.00000000301}
FUEL_PER_SEC = {'listener': -0.0000007, 'creator': 0.0000000045313, 'chain': 0.0000000274}
GAS_PER_SEC = {'listener': 0.0000003, 'creator': -0.0000000131, 'chain': 0.0000000381}

MCCC_PER_Like = {'listener': 0.00023, 'creator': 0.00016, 'chain': 0.0000466}
FUEL_PER_Like = {'listener': -0.00850, 'creator': 0.00620, 'chain': 0.0012}
GAS_PER_Like = {'listener': -0.00380, 'creator': 0.00220, 'chain': 0.0012}

MCCC_PER_Boost = {'listener': 0.00023, 'creator': 0.00016, 'chain': 0.000046}
FUEL_PER_Boost = {'listener': -0.00350, 'creator': 0.00120, 'chain': 0.0012}
GAS_PER_Boost = {'listener': -0.00380, 'creator': 0.00220, 'chain': 0.0012}

MCCC_PER_TrackFollow = {'listener': -0.02477, 'creator': 0.02516, 'chain': 0.000466}
FUEL_PER_TrackFollow = {'listener': -0.00350, 'creator': 0.00120, 'chain': 0.0012}
GAS_PER_TrackFollow = {'listener': 0.00120, 'creator': -0.00280, 'chain': 0.0012}

MCCC_PER_Download = {'listener': -0.33277, 'creator': 0.33316, 'chain': 0.076}
FUEL_PER_Download = {'listener': -0.00350, 'creator': 0.00120, 'chain': 0.0166}
GAS_PER_Download = {'listener': 0.00120, 'creator': -0.00280, 'chain': 0.0166}

MCCC_PER_Comment = {'listener': 0.00023, 'creator': 0.00016, 'chain': 0.000466}
FUEL_PER_Comment = {'listener': -0.00100, 'creator': 0.00370, 'chain': 0.0012}
GAS_PER_Comment = {'listener': -0.00130, 'creator': -0.00030, 'chain': 0.0012}


def compute_progression_json(session, track_id, since_date=None):
    """Compute playtime- and interaction-based resource metrics + base track values."""

    # --- Load track (needed for stored resource values, follower count, fallback) ---
    track = session.query(Track).filter(Track.id == track_id).first()

    if not track:
        return {
            "listenings": 0,
            "playtime": 0.0,
            "likes": 0,
            "reposts": 0,
            "follows": 0,
            "comments": 0,
            "downloads": 0,
            "mccc": 0.0,
            "fuel": 0.0,
            "gas": 0.0,
            "roi": 0.0,
            "attraction_score": 0.0,
        }

    # --- Build listenings query ---
    listenings_query = session.query(
        func.count(UserListening.id),
        func.sum(UserListening.playtime)
    ).filter(UserListening.track_id == track_id)

    if since_date is not None:
        listenings_query = listenings_query.filter(UserListening.timestamp >= since_date)

    listenings_data = listenings_query.one()
    listenings = listenings_data[0] or 0
    playtime = float(listenings_data[1] or 0)

    # --- Build interactions query ---
    interactions_query = session.query(
        func.sum(func.if_(TInteraction.interaction_type == 'like', 1, 0)),
        func.sum(func.if_(TInteraction.interaction_type == 'boost', 1, 0)),
        func.sum(func.if_(TInteraction.interaction_type == 'follow', 1, 0)),
        func.sum(func.if_(TInteraction.interaction_type == 'download', 1, 0)),
        func.sum(func.if_(TInteraction.interaction_type == 'comment', 1, 0))
    ).filter(TInteraction.track_id == track_id)

    if since_date is not None:
        interactions_query = interactions_query.filter(TInteraction.timestamp >= since_date)

    interactions_data = interactions_query.one()
    likes, boosts, follows, downloads, comments = (int(v or 0) for v in interactions_data)

    # --- Calculate resources ---
    total_mccc = (
        playtime * sum(MCCC_PER_SEC.values()) +
        likes * sum(MCCC_PER_Like.values()) +
        boosts * sum(MCCC_PER_Boost.values()) +
        follows * sum(MCCC_PER_TrackFollow.values()) +
        downloads * sum(MCCC_PER_Download.values()) +
        comments * sum(MCCC_PER_Comment.values())
    )
    total_fuel = (
        playtime * sum(FUEL_PER_SEC.values()) +
        likes * sum(FUEL_PER_Like.values()) +
        boosts * sum(FUEL_PER_Boost.values()) +
        follows * sum(FUEL_PER_TrackFollow.values()) +
        downloads * sum(FUEL_PER_Download.values()) +
        comments * sum(FUEL_PER_Comment.values())
    )
    total_gas = (
        playtime * sum(GAS_PER_SEC.values()) +
        likes * sum(GAS_PER_Like.values()) +
        boosts * sum(GAS_PER_Boost.values()) +
        follows * sum(GAS_PER_TrackFollow.values()) +
        downloads * sum(GAS_PER_Download.values()) +
        comments * sum(GAS_PER_Comment.values())
    )

    # --- ROI + Attraction Score ---
    roi = (total_mccc / total_fuel) if total_fuel else 0.0
    attraction_score = (
        0.0000003 * likes +
        0.0000005 * (follows or track.track_followers_count or 0) +
        0.0000003 * boosts +
        0.0000002 * comments +
        0.0000007 * downloads +
        0.0000001 * playtime +
        0.0000001 * listenings
    )

    return {
        "listenings": listenings,
        "playtime": playtime,
        "likes": likes,
        "reposts": boosts,
        "follows": follows,
        "comments": comments,
        "downloads": downloads,
        "mccc": float(total_mccc),
        "fuel": float(total_fuel),
        "gas": float(total_gas),
        "roi": float(roi),
        "attraction_score": float(attraction_score),
    }
def create_new_genesis_track_blocks(session):
    # Get last genesis block (highest genesis_index)
    last_genesis = session.query(TrackBlock) \
        .filter_by(is_genesis=True) \
        .order_by(TrackBlock.genesis_index.desc()) \
        .first()

    now = datetime.utcnow()

    # Skip if genesis created less than 13 days ago
    if last_genesis and last_genesis.created_at > now - timedelta(days=13):
        print("Genesis block created less than 13 days ago. Skipping creation.")
        return last_genesis  # or return list of existing blocks if needed

    new_index = (last_genesis.genesis_index + 1) if last_genesis else 1

    # Query latest TrackChain entries, assuming one per track per day or latest snapshot
    latest_chain_entries = session.query(TrackChain) \
        .order_by(TrackChain.timestamp.desc()) \
        .all()

    # Deduplicate: keep best entry by attraction_score per track
    track_map = {}
    for chain in latest_chain_entries:
        tid = chain.track_id
        if tid not in track_map or (chain.attraction_score or 0) > (track_map[tid].attraction_score or 0):
            track_map[tid] = chain
    deduped_entries = list(track_map.values())

    # Sort by attraction_score descending for rank
    deduped_entries.sort(key=lambda e: e.attraction_score or 0, reverse=True)

    created_blocks = []
    for rank, chain in enumerate(deduped_entries, start=1):
        track = session.query(Track).filter_by(id=chain.track_id).first()
        if not track:
            continue  # skip if track missing

        progression_json = compute_progression_json(session, track.id)  # or use chain data if preferred

        new_block = TrackBlock(
            is_genesis=True,
            genesis_index=new_index,
            timestamp=now,
            index=0,  # Genesis block index can be 0 or per your convention
            block_id=str(uuid.uuid4()),  # or generate new id, or leave None
            track_id=track.id,
            title=track.title,
            genre=track.genre,
            nonce=track.id,
            artistname=track.artistname or (track.user.username if track.user else "Unknown"),
            rank=rank,
            listenings=progression_json['listenings'],
            playtime=progression_json['playtime'],
            likes=progression_json['likes'],
            boosts=progression_json['reposts'],
            track_follows=progression_json['follows'],
            downloads=progression_json['downloads'],
            comments=progression_json['comments'],
            mccc=progression_json['mccc'],
            fuel=progression_json['fuel'],
            gas=progression_json['gas'],
            roi=progression_json['roi'],
            progression_json=progression_json,
            # Add any other required fields like previous_hash, data, etc.
        )

        session.add(new_block)
        created_blocks.append(new_block)

    session.commit()
    print(f"Created {len(created_blocks)} new genesis blocks with index {new_index}")
    return created_blocks

scheduler = APScheduler()

@scheduler.task('interval', id='daily_progression_job', minutes=1)
def daily_progression_job():
    with app.app_context():
        session = Session()
        try:
            print(">> Starting daily progression computation...")
            since_date = datetime.utcnow() - timedelta(days=1)
            track_ids = [t.id for t in session.query(Track.id).all()]
            
            for track_id in track_ids:
                progression = compute_progression_json(session, track_id, since_date=since_date)
                # Store or log the progression as needed
                print(f"[{track_id}] {progression}")  # Replace with actual DB update if needed

            session.commit()
            print(">> Daily progression computation completed.")
        except Exception as e:
            session.rollback()
            print(">> ERROR in update_daily_progression:", e)
        finally:
            session.close()

@scheduler.task('interval', id='genesis_block_task', days=13)
def scheduled_genesis_block_creation():
    with app.app_context():
        create_new_genesis_track_blocks(db.session)

@scheduler.task('interval', id='update_progression_json', minutes=1)
def update_progression_json_task():
    with app.app_context():
        tracks = db.session.query(Track).all()
        for track in tracks:
            progression_json = compute_progression_json(db.session, track.id)
            chain = db.session.query(TrackChain).filter_by(track_id=track.id).first()
            if chain:
                chain.progression_json = progression_json
                chain.total_mccc = progression_json.get('mccc', 0)
                chain.total_fuel = progression_json.get('fuel', 0)
                chain.total_gas = progression_json.get('gas', 0)
                chain.roi = progression_json.get('roi', 0)
        db.session.commit()

def create_track_block(session, track, previous_hash, block_time, genesis_block, progression_json):
    data = {
        "track_id": track.id,
        "title": track.title,
        "nonce": track.id,
        "likes": progression_json.get("likes", 0),
        "reposts": progression_json.get("reposts", 0),
        "follows": progression_json.get("follows", 0),
        "downloads": progression_json.get("downloads", 0),
        "comments": progression_json.get("comments", 0),
        "mccc": progression_json.get("mccc", 0.0),
        "fuel": progression_json.get("fuel", 0.0),
        "gas": progression_json.get("gas", 0.0),
        "roi": progression_json.get("roi", 0.0),
        "artistname": track.artistname or (track.user.username if track.user else "Unknown"),
        "user_id": track.user_id,
        # Optionally include other progression_json fields or summary stats
    }

    data_str = json.dumps(data, sort_keys=True)
    hash_input = (previous_hash or "") + data_str + block_time.isoformat() + str(track.id)
    block_hash = sha256(hash_input.encode()).hexdigest()

    block = TrackBlock(
        timestamp=block_time,
        previous_hash=previous_hash,
        block_hash=block_hash,
        data=data,
        nonce=track.id,
        is_genesis=False,
        track_id=track.id,     # make sure this column exists in TrackBlock model!
        title=track.title,
        genre=track.genre,
        artistname=data["artistname"],
        listenings=progression_json.get("listenings", 0),
        playtime=progression_json.get("playtime", 0),
        like_count=progression_json.get("likes", 0),
        repost_count=progression_json.get("reposts", 0),
        track_followers_count=progression_json.get("follows", 0),
        downloads_count=progression_json.get("downloads", 0),
        comment_count=progression_json.get("comments", 0),
        mccc=progression_json.get("mccc", 0.0),
        fuel=progression_json.get("fuel", 0.0),
        gas=progression_json.get("gas", 0.0),
        roi=progression_json.get("roi", 0.0),
        progression_json=json.dumps(progression_json),  # <-- serialize dict to JSON string here
    )
    session.add(block)
    return block

scheduler = APScheduler()

@scheduler.task('interval', id='genesis_block_task', days=1)
def scheduled_genesis_block_creation():
    with app.app_context():
        build_fresh_track_blockchain(db.session)

@scheduler.task('interval', id='genesis_block_task', minutes=1)
def scheduled_genesis_block_creation():
    with app.app_context():
        print("🔁 [Scheduler] Running daily genesis block creation...")

        from yourapp.models import Track, TrackBlock  # Adjust path
        from yourapp.utils import get_track_progression_json  # You must define this

        previous_hash = None  # Or fetch from latest TrackBlock
        block_time = datetime.utcnow()

        tracks = Track.query.all()
        for track in tracks:
            progression_json = get_track_progression_json(track)  # Should return a dict
            block = create_track_block(
                session=db.session,
                track=track,
                previous_hash=previous_hash,
                block_time=block_time,
                genesis_block=False,
                progression_json=progression_json,
            )
            previous_hash = block.block_hash  # Chain continues
        db.session.commit()

        print(f"✅ [Scheduler] Created {len(tracks)} new track blocks.")

from datetime import datetime, timedelta

def build_fresh_track_blockchain(session):
    from datetime import datetime
    import hashlib, json
    from sqlalchemy import func

    print(">> Building fresh music blockchain...")

    now = datetime.utcnow()

    # Step 1: Delete old genesis blocks and subblocks safely
    session.query(TrackSubBlock).delete()
    session.query(TrackBlock).filter(TrackBlock.is_genesis == True).delete()
    session.commit()
    session.expire_all()

    # Step 2: Get top 13 unique tracks by highest non-zero attraction_score
    subquery = (
        session.query(
            TrackChain.track_id,
            func.max(TrackChain.attraction_score).label('max_score')
        )
        .filter(TrackChain.attraction_score > 0.0)
        .group_by(TrackChain.track_id)
        .subquery()
    )

    top_chains = (
        session.query(TrackChain)
        .join(
            subquery,
            (TrackChain.track_id == subquery.c.track_id) &
            (TrackChain.attraction_score == subquery.c.max_score)
        )
        .order_by(TrackChain.attraction_score.desc())
        .limit(26)  # safer margin in case of duplicates
        .all()
    )

    # Deduplicate tracks
    seen_ids = set()
    deduped_chains = []
    for chain in top_chains:
        if chain.track_id not in seen_ids:
            seen_ids.add(chain.track_id)
            deduped_chains.append(chain)

    top_chains = deduped_chains[:13]  # Keep only top 13

    # Step 3: Aggregate global resource totals
    global_totals = {
        "mccc": sum(c.mccc or 0 for c in top_chains),
        "fuel": sum(c.fuel or 0 for c in top_chains),
        "gas": sum(c.gas or 0 for c in top_chains),
        "roi": sum(c.roi or 0 for c in top_chains),
        "attraction_score": sum(c.attraction_score or 0 for c in top_chains),
    }

    # Step 4: Create genesis block
    genesis_block = TrackBlock(
        timestamp=now,
        previous_hash=None,
        block_hash="GENESIS_HASH",
        data={"type": "genesis"},
        nonce=0,
        is_genesis=True,
        track_id=None,
        title="GENESIS",
        genre="None",
        artistname="None",
        listenings=0,
        playtime=0,
        like_count=0,
        repost_count=0,
        track_followers_count=0,
        downloads_count=0,
        comment_count=0,
        mccc=global_totals["mccc"],
        fuel=global_totals["fuel"],
        gas=global_totals["gas"],
        roi=global_totals["roi"],
        progression_json=json.dumps(global_totals),
    )
    session.add(genesis_block)
    session.flush()  # ✅ ensures genesis_block.id is available

    # Step 5: Create TrackBlocks and TrackSubBlocks for top 13 tracks
    for rank, chain in enumerate(top_chains, start=1):
        track = session.query(Track).filter_by(id=chain.track_id).first()
        if not track:
            continue

        progression_json = compute_progression_json(session, track.id)
        block_time = datetime.utcnow()
        block_hash = hashlib.sha256(f"{track.id}{block_time}".encode()).hexdigest()

        # Create TrackBlock
        new_block = TrackBlock(
            timestamp=block_time,
            previous_hash=genesis_block.block_hash,
            block_hash=block_hash,
            data={"artistname": track.artistname},
            nonce=track.id,
            is_genesis=False,
            track_id=track.id,
            title=track.title,
            genre=track.genre,
            artistname=track.artistname,
            listenings=progression_json.get("listenings", 0),
            playtime=progression_json.get("playtime", 0),
            like_count=progression_json.get("likes", 0),
            repost_count=progression_json.get("reposts", 0),
            track_followers_count=progression_json.get("follows", 0),
            downloads_count=progression_json.get("downloads", 0),
            comment_count=progression_json.get("comments", 0),
            mccc=progression_json.get("mccc", 0.0),
            fuel=progression_json.get("fuel", 0.0),
            gas=progression_json.get("gas", 0.0),
            roi=progression_json.get("roi", 0.0),
            progression_json=json.dumps(progression_json),
        )
        session.add(new_block)
        session.flush()  # ✅ ensures new_block.id exists

        # Create corresponding TrackSubBlock
        subblock = TrackSubBlock(
            block_id=new_block.id,
            track_id=track.id,
            title=track.title,
            genre=track.genre,
            artistname=track.artistname or (track.user.username if track.user else "Unknown"),
            rank=rank,
            listenings=progression_json.get("listenings", 0),
            playtime=progression_json.get("playtime", 0),
            likes=progression_json.get("likes", 0),
            boosts=progression_json.get("reposts", 0),
            track_follows=progression_json.get("follows", 0),
            downloads=progression_json.get("downloads", 0),
            comments=progression_json.get("comments", 0),
            mccc=progression_json.get("mccc", 0.0),
            fuel=progression_json.get("fuel", 0.0),
            gas=progression_json.get("gas", 0.0),
            roi=progression_json.get("roi", 0.0),
            attraction_score=progression_json.get("attraction_score", 0.0),
            timestamp=block_time,
        )
        session.add(subblock)

    session.commit()
    print("✔ Genesis block and top 13 track blocks + subblocks created successfully.")

import click

@app.cli.command("create-blockchain")
def create_blockchain():
    """Build fresh blockchain safely."""
    build_fresh_track_blockchain(db.session)
    click.echo("✅ Blockchain created.")

def validate_genesis_blocks(db_session):
    blocks = db_session.query(BlockModel).order_by(BlockModel.index.asc()).limit(3).all()
    for i, expected_hash in enumerate(GENESIS_HASHES):
        if blocks[i].hash != expected_hash:
            raise Exception("Genesis block hash mismatch!")

with app.app_context():
    db_session = db.session
    initialize_genesis_blocks(db_session)

def get_last_block(self):
    return self.db_session.query(BlockModel)\
        .options(joinedload(BlockModel.transactions_rel))\
        .order_by(BlockModel.index.desc())\
        .first()

def has_enough_resources(user, min_mccc=-0.03, min_fuel=-0.03, min_gas=-0.03):
    return (
        (user.mccc_balance or 0) >= min_mccc and
        (user.fuel_balance or 0) >= min_fuel and
        (user.gas_balance or 0) >= min_gas
    )

from functools import wraps
from flask import jsonify

def enforce_min_resources_or_abort(user, min_mccc=-0.03, min_fuel=-0.03, min_gas=-0.03):
    errors = []

    if (user.fuel_balance or 0) < min_fuel:
        errors.append("⛽ Not enough FUEL. Try boosting, commenting, or trading.")
    if (user.gas_balance or 0) < min_gas:
        errors.append("🛢️ Low GAS. Play more tracks, or get some from trades.")
    if (user.mccc_balance or 0) < min_mccc:
        errors.append("💰 Low MCCC. Mine more by being active.")

    if errors:
        return jsonify({
            'error': '🛑 Resource limit reached',
            'mccc_balance': round(user.mccc_balance or 0, 8),
            'fuel_balance': round(user.fuel_balance or 0, 8),
            'gas_balance': round(user.gas_balance or 0, 8),
            'messages': errors
        }), 403

    return None  # All good

def requires_min_resources(min_mccc=-0.03, min_fuel=-0.03, min_gas=-0.03):
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            response = enforce_min_resources_or_abort(
                current_user,
                min_mccc=min_mccc,
                min_fuel=min_fuel,
                min_gas=min_gas
            )
            if response:
                return response
            return f(*args, **kwargs)
        return wrapper
    return decorator

def get_resource_messages(user, min_mccc, min_fuel, min_gas):
    messages = []
    if (user.fuel_balance or 0) < min_fuel:
        messages.append("⛽ Not enough FUEL. Try boosting, commenting, or trading.")
    if (user.gas_balance or 0) < min_gas:
        messages.append("🛢️ Low GAS. Play more tracks, or get some from trades.")
    if (user.mccc_balance or 0) < min_mccc:
        messages.append("💰 Low MCCC. Mine more by being active.")
    return messages


class EnhancedJSONEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, datetime):
            return obj.isoformat()
        return super().default(obj)

# Then use this when dumping:
#json.dumps(some_object, cls=EnhancedJSONEncoder)

class ClaimHistory(db.Model):
    id = db.Column(db.BigInteger, primary_key=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), nullable=True)  # optional
    type = db.Column(db.String(20))  # e.g., "track_passive", "profile_bonus"
    amount = db.Column(db.Float)
    claimed_at = db.Column(db.DateTime, default=datetime.now(timezone.utc))

class ITCConversion(db.Model):
    id = db.Column(db.BigInteger, primary_key=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    mccc_spent = db.Column(db.Float)
    itc_earned = db.Column(db.Float)
    converted_at = db.Column(db.DateTime, default=datetime.now(timezone.utc))

DAILY_McCC_AMOUNT = 0.01
DAILY_PIA_AMOUNT = 2
DAILY_TIA_AMOUNT = 2
DAILY_FUEL_AMOUNT = 0.02
DAILY_GAS_AMOUNT = 0.0333
CLAIM_COOLDOWN = timedelta(hours=24)
GENERATION_INTERVAL = timedelta(days=3)  # Adjust the interval as needed
McCC_PER_GEN = 0.0431
PINTERACTIONS_PER_GEN = 4
TINTERACTIONS_PER_GEN = 6
FUEL_PER_GEN = 0.03
GAS_PER_GEN = 0.06
McCC_PER_ITC = 103  # 103 McCC = 1 ITC
iTHREE_COIN_CAP = 1_300_030_030_030_300_030_003  # Max ITC supply
# Value per interaction
INTERACTION_VALUE = 0.013  # Total points per interaction
BURN_RATE = 0.18

FUEL_SHARE_ACTIVE = 0.331
GAS_SHARE_ACTIVE = 0.113
GAS_SHARE_PASSIVE = 0.264
FUEL_SHARE_PASSIVE = 0.111

# Active → Passive transfer fee structure
FUEL_COST_SENDER = 0.004
GAS_GAIN_SENDER = 0.002
FUEL_GAIN_RECEIVER = 0.004
GAS_COST_RECEIVER = 0.002

# Burn rates
BURN_RATE_FUEL = 0.008
BURN_RATE_GAS = 0.005

TIER_MULTIPLIERS = {
    "Iron":      (1.0, 1.0, 1.0, 1.0, 1.0),
    "Bronze":    (1.3, 1.5, 1.5, 1.3, 2.5),
    "Silver":    (1.7, 2.0, 2.0, 1.7, 3.75),
    "Gold":      (2.5, 3.0, 3.0, 2.5, 5.1),
    "Platinum":  (3.1, 3.5, 3.5, 3.1, 7.3),
    "Emerald":   (3.9, 4.0, 4.0, 3.9, 10.3),
    "Diamond":   (4.5, 5.0, 5.0, 4.5, 14.3),
    "Saphir":    (5.2, 5.5, 5.5, 5.2, 19.3),
}

#class LivePerformance(db.Model):
#    __tablename__ = 'live_performances'
    
#    id = db.Column(db.Integer, primary_key=True)
#    title = db.Column(db.String(255), nullable=False)
#    performance_type = db.Column(db.String(50), nullable=False)  # 'audio' or 'video'
#    description = db.Column(db.Text, nullable=True)
#    audio_file_path = db.Column(db.String(255), nullable=True)  # Path to audio file
#    video_file_path = db.Column(db.String(255), nullable=True)  # Path to video file
#    live_stream_url = db.Column(db.String(255), nullable=True)  # If it's streamed from an external source
#    start_time = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
#    end_time = db.Column(db.DateTime, nullable=True)  # If it's a scheduled event
#    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    
#    user = db.relationship('User', back_populates='live_performances')
    
#    def __repr__(self):
#        return f'<LivePerformance {self.title} by {self.user.username}


datetime.now(timezone.utc)

# Flask configuration for Celery
app.config.update(
    CELERY_BROKER_URL='pyamqp://guest@localhost//',  # Celery broker URL
    CELERY_RESULT_BACKEND='rpc://',                  # Celery result backend
    CELERY_TIMEZONE='UTC',                           # Timezone for Celery tasks
)

def run_tasks():
    from tasks import generate_pia_interactions_task, generate_tia_interactions_task
    generate_pia_interactions_task()
    generate_tia_interactions_task()


# Flask-Login User loader
@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

# Custom 404
@app.errorhandler(404)
def not_found(error):
    return jsonify({"error": "Not found"}), 404

# 404 helper
def get_object_or_404(model, **kwargs):
    obj = model.query.filter_by(**kwargs).first()
    if obj is None:
        raise NotFound(f"{model.__name__} not found")
    return obj


# Error handling
@app.errorhandler(404)
def not_found(error):
    return jsonify({"error": "Not found"}), 404


class MusicChainLog(db.Model):
    __tablename__ = 'music_chain_log'  # <-- underscore version which has these columns

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey("user.id"), nullable=False)
    track_id = db.Column(db.BigInteger, db.ForeignKey("track.id"), nullable=False)
    fuel_delta = db.Column(db.Float, nullable=False)
    gas_delta = db.Column(db.Float, nullable=False)
    mccc_delta = db.Column(db.Float, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.now(timezone.utc))
    reason = db.Column(db.String(255), default="")
    data = db.Column(db.String(255), default="")

    user = db.relationship("User", backref="musicchain_logs")
    track = db.relationship("Track", backref="musicchain_logs")

import paypalrestsdk

paypalrestsdk.configure({
    "mode": "sandbox",  # switch to "live" for production
    "client_id": "AXg9A4YRsj7-XEBTIJnMNTn8g4UY7ANiEa_WLz-PO8MLaXDWwepjX3n7veg54FVXnRa7DQD3vlUjYJfC",
    "client_secret": "EMe_BLX-jIP5vfDqo5Z8STModw1uYwIdSyFNcwe2n3kF6Bb4rHzVrHFmuw3aG3WJGNSoXLALJVGpVj_x"
})

from datetime import datetime
import threading
import logging
from datetime import datetime, timedelta

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///MusicChainDatabase.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

def get_current_user_id():
    if current_user.is_authenticated:
        return current_user.id
    else:
    # Handle the case when the user is not logged in
    # For example, redirect the user to the login page
        return redirect(url_for('login'))

def is_anonymous():
    if current_user.is_authenticated:
        return False  # User is not anonymous
    else:
        return True  # User is anonymous
    
def enrich_track_data(tracks_data, followed_users):
    enriched_data = []

    for track in tracks_data:
        enriched_track = {}

        if isinstance(track, dict):
            original_waveform_url = track.get('waveform_image_filename')
            original_video_url = track.get('video_filename')
            genre = track.get('genre')

            # Process waveform image URL
            if original_waveform_url:
                decoded_waveform_filename = unquote(original_waveform_url)
                track['waveform_image_url'] = url_for('static', filename='uploads/' + decoded_waveform_filename)

            # Process video file URL
            if original_video_url:
                decoded_video_filename = unquote(original_video_url)
                track['video_url'] = url_for('static', filename='uploads/' + decoded_video_filename)

            # Retrieve comments
            track_comments = UserComments.query.filter_by(track_id=track.get('id')).all()
            comments = [{'user': comment.user.username, 'text': comment.text, 'timestamp': comment.timestamp} 
                        for comment in track_comments]

            enriched_track = {
                **track,
                'is_followed': track.get('user_id') in followed_users,
                'comments': comments,
                'genre': genre
            }

        elif hasattr(track, 'waveform_image_filename'):
            original_waveform_url = track.waveform_image_filename
            original_video_url = getattr(track, 'video_filename', None)
            genre = getattr(track, 'genre', None)

            # Process waveform image URL
            if original_waveform_url:
                decoded_waveform_filename = unquote(original_waveform_url)
                track.waveform_image_url = url_for('static', filename='uploads/' + decoded_waveform_filename)

            # Process video file URL
            if original_video_url:
                decoded_video_filename = unquote(original_video_url)
                track.video_url = url_for('static', filename='uploads/' + decoded_video_filename)

            # Retrieve comments
            track_comments = UserComments.query.filter_by(track_id=track.id).all()
            comments = [{'user': comment.user.username, 'text': comment.text, 'timestamp': comment.timestamp} 
                        for comment in track_comments]

            enriched_track = {
                **track.__dict__,
                'is_followed': track.user_id in followed_users,
                'comments': comments,
                'waveform_image_url': track.waveform_image_url if original_waveform_url else None,
                'video_url': track.video_url if original_video_url else None,
                'genre': genre
            }

        enriched_data.append(enriched_track)

    return enriched_data

from blueprint_files.charts_bp import charts_bp
from blueprint_files.search_bp import search_bp
from blueprint_files.wallet_bp import wallet_bp
from blueprint_files.notifications_bp import notifications_bp
from blueprint_files.more_bp import more_bp
from blueprint_files.aboutus_bp import aboutus_bp
from blueprint_files.blog_bp import blog_bp
from blueprint_files.copyright_bp import copyright_bp
from blueprint_files.creators_bp import creators_bp
from blueprint_files.dapp_bp import dapp_bp
from blueprint_files.development_bp import development_bp
from blueprint_files.membership_bp import membership_bp 
from blueprint_files.settings_bp import settings_bp
from blueprint_files.support_bp import support_bp
from blueprint_files.backpage_bp import backpage_bp
from blueprint_files.tac_bp import tac_bp
from blueprint_files.cookies_bp import cookies_bp
from blueprint_files.dataprivacy_bp import dataprivacy_bp
from blueprint_files.faqs_bp import faqs_bp
from blueprint_files.impressum_bp import impressum_bp
from blueprint_files.likes_bp import likes_bp
from blueprint_files.insights_bp import insights_bp
from blueprint_files.whotofollow_bp import whotofollow_bp
from blueprint_files.marketing_bp import marketing_bp
from blueprint_files.whotocollaborate_bp import whotocollaborate_bp
from blueprint_files.partnership_bp import partnership_bp
from blueprint_files.indepth_bp import indepth_bp
from blueprint_files.logout_bp import logout_bp
from blueprint_files.effectificienty_bp import effectificienty_bp
from blueprint_files.mccc_bp import mccc_bp
from blueprint_files.attention_bp import attention_bp
#from blueprint_files.live_performance_bp import live_performance_bp

app.register_blueprint(charts_bp)
app.register_blueprint(search_bp)
app.register_blueprint(wallet_bp)
app.register_blueprint(notifications_bp)
app.register_blueprint(more_bp)
app.register_blueprint(aboutus_bp)
app.register_blueprint(blog_bp)
app.register_blueprint(copyright_bp)
app.register_blueprint(creators_bp)
app.register_blueprint(dapp_bp)
app.register_blueprint(development_bp)
app.register_blueprint(membership_bp)
app.register_blueprint(settings_bp)
app.register_blueprint(support_bp)
app.register_blueprint(backpage_bp)
app.register_blueprint(tac_bp)
app.register_blueprint(cookies_bp)
app.register_blueprint(dataprivacy_bp)
app.register_blueprint(faqs_bp)
app.register_blueprint(impressum_bp)
app.register_blueprint(likes_bp)
app.register_blueprint(insights_bp)
app.register_blueprint(whotofollow_bp)
app.register_blueprint(marketing_bp)
app.register_blueprint(whotocollaborate_bp)
app.register_blueprint(partnership_bp)
app.register_blueprint(indepth_bp)
app.register_blueprint(logout_bp)
app.register_blueprint(effectificienty_bp)
app.register_blueprint(mccc_bp)
app.register_blueprint(attention_bp)
#app.register_blueprint(live_performance_bp)

# ------------------------------
# REWARD ENGINE
# ------------------------------

# ------------------------------
# BURNING UTILITY
# ------------------------------
@app.route("/burn/itc", methods=["POST"])
@login_required
def burn_itc():
    amount = int(request.form.get("amount", 0))
    if current_user.itc_coins >= amount:
        burn = int(amount * BURN_RATE)
        current_user.itc_coins -= amount
        burned = amount - burn  # 2% is burnt permanently
        db.session.commit()
        return jsonify({"burned": burn, "used": burned})
    return jsonify({"error": "Not enough ITC"}), 400

# ------------------------------
# ADMIN DASHBOARD ENDPOINT (Optional)
# ------------------------------
@app.route("/admin/tokenomics")
def get_tokenomics():
    total_users = User.query.count()
    total_itc = db.session.query(db.func.sum(User.itc_coins)).scalar() or 0
    total_mc = db.session.query(db.func.sum(User.mc_coins)).scalar() or 0
    return jsonify({
        "total_users": total_users,
        "total_itc_generated": total_itc,
        "total_mc_generated": total_mc,
        "max_itc_cap": iTHREE_COIN_CAP
    })

@app.route('/convert_mcc_to_itc', methods=['POST'])
@login_required
def convert_mc_to_itc():
    mc_to_convert = request.form.get('mc_amount', type=int)

    # Ensure the amount is a valid multiple of 103 (since 103 McCC = 1 ITC)
    if mc_to_convert % McCC_PER_ITC != 0:
        return jsonify({"error": "You can only convert in multiples of 103 McCC!"}), 400

    # Check if the user has enough McCC balance
    if current_user.mc_balance < mc_to_convert:
        return jsonify({"error": "Insufficient McCC balance!"}), 400

    # Burn 2% of the McCC during the conversion process
    burn_amount = mc_to_convert * BURN_RATE
    mc_after_burn = mc_to_convert - burn_amount

    # Convert McCC to ITC (round down to full ITC)
    itc_to_receive = mc_after_burn // McCC_PER_ITC

    # Ensure the user does not exceed the total ITC cap
    if current_user.itc_balance + itc_to_receive > iTHREE_COIN_CAP:
        itc_to_receive = iTHREE_COIN_CAP - current_user.itc_balance  # Limit to the max cap

    # Update the user's McCC and ITC balances
    current_user.mccc_balance -= mc_to_convert
    current_user.itc_balance += itc_to_receive

    # Commit the transaction
    db.session.commit()

    return jsonify({"success": f"Converted {mc_to_convert} McCC to {itc_to_receive} ITC!"})

@app.route('/purchase_premium_feature', methods=['POST'])
@login_required
def purchase_premium_feature():
    feature_price_mc = 500  # Example price in McCC

    if current_user.mc_balance < feature_price_mc:
        return jsonify({"error": "Insufficient McCC balance!"}), 400

    # Burn 2% of the McCC during purchase
    burn_amount = feature_price_mc * BURN_RATE
    mc_after_burn = feature_price_mc - burn_amount

    # Update user's balance after purchase and burn
    current_user.mccc_balance -= feature_price_mc
    current_user.premium_features += 1  # Add premium feature to user profile

    db.session.commit()

    return jsonify({"success": f"Purchased premium feature for {mc_after_burn} McCC!"})

def can_and_record_interaction(from_user, to_user_id, interaction_type):
    now = datetime.utcnow()
    one_week_ago = now - timedelta(weeks=1)

    # Check weekly cap for this specific interaction
    recent_same_type = UserInteraction.query.filter_by(
        from_user_id=from_user.id,
        to_user_id=to_user_id,
        interaction_type=interaction_type
    ).filter(UserInteraction.timestamp >= one_week_ago).count()

    if recent_same_type >= 3:
        return False, "Weekly limit reached for this interaction type."

    # Check total allowance based on user creation date
    days_since_signup = (now - from_user.created_at).days
    total_allowed = 103 + (days_since_signup // 3) * 3

    if from_user.interactions_used >= total_allowed:
        return False, f"You’ve used all {total_allowed} of your allowed interactions."

    # All good — record interaction count
    from_user.interactions_used += 1
    db.session.commit()

    return True, "Interaction allowed."

def interaction_limit_required(interaction_type):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            from_user = current_user  # or however you access the user
            to_user_id = kwargs.get("to_user_id")  # adjust based on your route
            
            allowed, msg = can_and_record_interaction(from_user, to_user_id, interaction_type)
            if not allowed:
                return jsonify({"error": msg}), 403
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def can_generate_ia(user):
    """Check if the user can generate IA interactions (3 days elapsed since last generation)."""
    now = datetime.now()
    if user.last_ia_generated is None or now - user.last_ia_generated >= timedelta(days=3):
        return True
    return False

@app.route("/interact/cuddle/<int:to_user_id>", methods=["POST"])
@interaction_limit_required("cuddle")
def send_hugg(to_user_id):
    # Proceed with creating the interaction
    interaction = UserInteraction(
        from_user_id=current_user.id,
        to_user_id=to_user_id,
        interaction_type="cuddle"
    )
    db.session.add(interaction)
    db.session.commit()
    return jsonify({"success": "Cuddle sent!"})

@app.route("/interact/boost/<int:to_user_id>", methods=["POST"])
@interaction_limit_required("boost")
def send_boost(to_user_id):
    # Proceed with creating the interaction
    interaction = UserInteraction(
        from_user_id=current_user.id,
        to_user_id=to_user_id,
        interaction_type="boost"
    )
    db.session.add(interaction)
    db.session.commit()
    return jsonify({"success": "Boost sent!"})

@app.route("/interact/peek/<int:to_user_id>", methods=["POST"])
@interaction_limit_required("peek")
def send_peek(to_user_id):
    # Proceed with creating the interaction
    interaction = UserInteraction(
        from_user_id=current_user.id,
        to_user_id=to_user_id,
        interaction_type="peek"
    )
    db.session.add(interaction)
    db.session.commit()
    return jsonify({"success": "Peek sent!"})

@app.route("/interact/mindblown/<int:to_user_id>", methods=["POST"])
@interaction_limit_required("mindblown")
def send_mindblown(to_user_id):
    # Proceed with creating the interaction
    interaction = UserInteraction(
        from_user_id=current_user.id,
        to_user_id=to_user_id,
        interaction_type="mindblown"
    )
    db.session.add(interaction)
    db.session.commit()
    return jsonify({"success": "Mindblown sent!"})

@app.route("/interact/collabwish/<int:to_user_id>", methods=["POST"])
@interaction_limit_required("collabwish")
def send_collabwish(to_user_id):
    # Proceed with creating the interaction
    interaction = UserInteraction(
        from_user_id=current_user.id,
        to_user_id=to_user_id,
        interaction_type="collabwish"
    )
    db.session.add(interaction)
    db.session.commit()
    return jsonify({"success": "Collab wish sent!"})

@app.route('/interact/<int:user_id>', methods=['POST'])
@login_required
def interact_with_user(user_id):
    # Get interaction type and validate it
    interaction_type = request.form.get('interaction_type')
    allowed_types = ['cuddle', 'boost', 'peek', 'mindblown', 'collabwish']

    if interaction_type not in allowed_types:
        flash('Invalid interaction type.', 'danger')
        return redirect(request.referrer)

    # Define the time frame: last 3 days
    three_days_ago = datetime.utcnow() - timedelta(days=3)

    # Count total interactions of all types within the last 3 days
    total_recent_count = UserInteraction.query.filter_by(
        from_user_id=current_user.id,
        to_user_id=user_id
    ).filter(UserInteraction.timestamp >= three_days_ago).count()

    if total_recent_count >= 3:
        flash('You’ve already sent 3 interactions to this artist in the last 3 days.', 'warning')
        return redirect(request.referrer)

    # Proceed with storing the interaction
    interaction = UserInteraction(
        from_user_id=current_user.id,
        to_user_id=user_id,
        interaction_type=interaction_type
    )
    db.session.add(interaction)
    db.session.commit()
    flash(f'{interaction_type.title()} sent to {User.query.get(user_id).username}!', 'success')

    # Apply coin rewards (base + multiplier)
    base_reward = 10
    multiplier = 1
    if current_user.membership_diamond:
        multiplier = 2
    elif current_user.membership_emerald:
        multiplier = 1.5

    current_user.mccc_balance += int(base_reward * multiplier)

    # Tier and Badge Progression Logic (Iron to Platinum + Emerald to Diamond)
    if current_user.total_sent_interactions >= 265600:
        current_user.badge = 'Diamond'
        current_user.membership_diamond = True
    elif current_user.total_sent_interactions >= 132800:
        current_user.badge = 'Emerald'
        current_user.membership_emerald = True
    elif current_user.total_sent_interactions >= 100000:
        current_user.badge = 'Platinum'
        current_user.membership_platinum = True
    elif current_user.total_sent_interactions >= 50000:
        current_user.badge = 'Gold'
        current_user.membership_gold = True
    elif current_user.total_sent_interactions >= 10000:
        current_user.badge = 'Silver'
        current_user.membership_silver = True
    elif current_user.total_sent_interactions >= 5000:
        current_user.badge = 'Bronze'
        current_user.membership_bronze = True
    else:
        current_user.badge = 'Iron'
        current_user.membership_iron = True

    db.session.commit()

    return redirect(request.referrer)

from paypalrestsdk import Payment

@app.route("/topup/paypal", methods=["POST"])
@login_required
def topup_paypal():
    amount = request.form.get("amount", "0")

    try:
        amount = str(round(decimal.Decimal(amount), 2))
    except:
        return "Invalid amount", 400

    if decimal.Decimal(amount) <= 0:
        return "Invalid amount", 400

    paypalrestsdk.configure({
        "mode": "sandbox",  # switch to "live" for production
        "client_id": "AXg9A4YRsj7-XEBTIJnMNTn8g4UY7ANiEa_WLz-PO8MLaXDWwepjX3n7veg54FVXnRa7DQD3vlUjYJfC",
        "client_secret": "EMe_BLX-jIP5vfDqo5Z8STModw1uYwIdSyFNcwe2n3kF6Bb4rHzVrHFmuw3aG3WJGNSoXLALJVGpVj_x"
    })

    payment = Payment({
        "intent": "sale",
        "payer": {"payment_method": "paypal"},
        "redirect_urls": {
            "return_url": url_for("paypal_execute", _external=True),
            "cancel_url": url_for("paypal_cancel", _external=True)
        },
        "transactions": [{
            "item_list": {
                "items": [{
                    "name": "MusicChain Balance Top-up",
                    "sku": "topup",
                    "price": amount,
                    "currency": "EUR",  # ✅ Changed to EUR
                    "quantity": 1
                }]
            },
            "amount": {"total": amount, "currency": "EUR"},  # ✅ Changed to EUR
            "description": f"Top-up for user {current_user.id}"
        }]
    })

    if payment.create():
        session["paypal_payment_id"] = payment.id

        # Save pending top-up
        topup = TopUp(user_id=current_user.id, amount=amount, status="pending")
        db.session.add(topup)

        db.session.commit()

        for link in payment.links:
            if link.rel == "approval_url":
                return redirect(link.href)
        return "No approval link found", 500
    else:
        return "Failed to create PayPal payment", 500


@app.route("/topup/confirm")
@login_required
def topup_confirm():
    token = request.args.get("token")

    # Verify PayPal transaction using the token
    verified, amount = verify_paypal_transaction(token)

    if not verified:
        return "Payment not verified", 400

    # Update balance
    current_user.money_balance += amount
    db.session.commit()

    return redirect(url_for("cash"))  # Or show success

@app.route('/paypal/execute')
@login_required
def paypal_execute():
    payment_id = request.args.get('paymentId')
    payer_id = request.args.get('PayerID')
    payment = paypalrestsdk.Payment.find(payment_id)

    if payment.execute({"payer_id": payer_id}):
        app.logger.info("Payment execute success")

        amount_paid = Decimal(payment.transactions[0].amount.total)  # Convert string to Decimal

        # Update user balance
        current_user.money_balance += amount_paid

        # Update TopUp status to "completed" if desired (optional)
        topup = TopUp.query.filter_by(user_id=current_user.id, amount=str(amount_paid), status="pending").order_by(TopUp.id.desc()).first()
        if topup:
            topup.status = "completed"

        # Create UserPurchase record now that payment is confirmed
        purchase = UserPurchase(
            user_id=current_user.id,
            amount=amount_paid,
            balance_type="Deposit"
        )
        db.session.add(purchase)
        db.session.commit()

        flash(f"Payment successful! Your balance has been updated by €{amount_paid}.", "success")
        return redirect(url_for('cash'))
    else:
        app.logger.error(payment.error)
        flash("Payment execution failed.", "error")
        return redirect(url_for('cash'))

@app.route("/paypal/cancel")
def paypal_cancel():
    return "Payment cancelled"

def convert_euro_to_r(euro_amount, conversion_rate):
    """
    Converts a given amount in euros to $R using the given conversion rate.
    Returns both values in a readable format.
    
    Args:
        euro_amount (float): Amount in euros (€)
        conversion_rate (float): Conversion rate from € to $R
    
    Returns:
        dict: {'euro': '€X.XX', 'r_balance': '$X.XXR'}
    """
    r_amount = euro_amount * conversion_rate
    return {
        'euro': f"€{euro_amount:.2f}",
        'usd_balance': f"${usd_amount:.2f}"
    }

@app.route("/shop/", methods=["GET"])
@login_required
def shop():
    title = "MusicChain - Shop"
    user = current_user
    user_status = session.get('user_status')

    bundles = [
        {'name': '3 x McCC', 'price': 11.93, 'mccc_balance': 3, 'tinteractions': 5, 'pinteractions': 4},
        {'name': '9 x FUEL', 'price': 11.93, 'fuel_balance': 9, 'tinteractions': 5, 'pinteractions': 4},
        {'name': '36 x GAS', 'price': 11.93, 'gas_balance': 36, 'tinteractions': 5, 'pinteractions': 4},

        {'name': '6 x McCC', 'price': 22.86, 'mccc_balance': 6, 'tinteractions': 10, 'pinteractions': 8},
        {'name': '18 x FUEL', 'price': 22.86, 'fuel_balance': 18, 'tinteractions': 10, 'pinteractions': 8},
        {'name': '72 x GAS', 'price': 22.86, 'gas_balance': 72, 'tinteractions': 10, 'pinteractions': 8},

        {'name': '9 x McCC', 'price': 33.79, 'mccc_balance': 9, 'tinteractions': 15, 'pinteractions': 12},
        {'name': '27 x FUEL', 'price': 33.79, 'fuel_balance': 27, 'tinteractions': 15, 'pinteractions': 12},
        {'name': '108 x GAS', 'price': 33.79, 'gas_balance': 108, 'tinteractions': 15, 'pinteractions': 12},

        {'name': '12 x McCC', 'price': 44.72, 'mccc_balance': 12, 'tinteractions': 20, 'pinteractions': 16},
        {'name': '36 x FUEL', 'price': 44.72, 'fuel_balance': 36, 'tinteractions': 20, 'pinteractions': 16},
        {'name': '144 x GAS', 'price': 44.72, 'gas_balance': 144, 'tinteractions': 20, 'pinteractions': 16},

        {'name': '15 x McCC', 'price': 55.65, 'mccc_balance': 15, 'tinteractions': 25, 'pinteractions': 20},
        {'name': '45 x FUEL', 'price': 55.65, 'fuel_balance': 45, 'tinteractions': 25, 'pinteractions': 20},
        {'name': '180 x GAS', 'price': 55.65, 'gas_balance': 180, 'tinteractions': 25, 'pinteractions': 20},

        {'name': '18 x McCC', 'price': 66.58, 'mccc_balance': 18, 'tinteractions': 30, 'pinteractions': 24},
        {'name': '54 x FUEL', 'price': 66.58, 'fuel_balance': 54, 'tinteractions': 30, 'pinteractions': 24},
        {'name': '216 x GAS', 'price': 66.58, 'gas_balance': 216, 'tinteractions': 30, 'pinteractions': 24},

        {'name': '21 x McCC', 'price': 77.51, 'mccc_balance': 21, 'tinteractions': 35, 'pinteractions': 28},
        {'name': '63 x FUEL', 'price': 77.51, 'fuel_balance': 63, 'tinteractions': 35, 'pinteractions': 28},
        {'name': '252 x GAS', 'price': 77.51, 'gas_balance': 252, 'tinteractions': 35, 'pinteractions': 28},

        {'name': '24 x McCC', 'price': 88.44, 'mccc_balance': 24, 'tinteractions': 40, 'pinteractions': 32},
        {'name': '72 x FUEL', 'price': 88.44, 'fuel_balance': 72, 'tinteractions': 40, 'pinteractions': 32},
        {'name': '288 x GAS', 'price': 88.44, 'gas_balance': 288, 'tinteractions': 40, 'pinteractions': 32},

        {'name': '27 x McCC', 'price': 99.37, 'mccc_balance': 27, 'tinteractions': 45, 'pinteractions': 36},
        {'name': '81 x FUEL', 'price': 99.37, 'fuel_balance': 81, 'tinteractions': 45, 'pinteractions': 36},
        {'name': '324 x GAS', 'price': 99.37, 'gas_balance': 324, 'tinteractions': 45, 'pinteractions': 36},

        {'name': '30 x McCC', 'price': 110.30, 'mccc_balance': 30, 'tinteractions': 50, 'pinteractions': 40},
        {'name': '90 x FUEL', 'price': 110.30, 'fuel_balance': 90, 'tinteractions': 50, 'pinteractions': 40},
        {'name': '360 x GAS', 'price': 110.30, 'gas_balance': 360, 'tinteractions': 50, 'pinteractions': 40},

        {'name': '33 x McCC', 'price': 121.23, 'mccc_balance': 33, 'tinteractions': 55, 'pinteractions': 44},
        {'name': '99 x FUEL', 'price': 121.23, 'fuel_balance': 99, 'tinteractions': 55, 'pinteractions': 44},
        {'name': '396 x GAS', 'price': 121.23, 'gas_balance': 396, 'tinteractions': 55, 'pinteractions': 44},

        {'name': '36 x McCC', 'price': 132.16, 'mccc_balance': 36, 'tinteractions': 60, 'pinteractions': 48},
        {'name': '108 x FUEL', 'price': 132.16, 'fuel_balance': 108, 'tinteractions': 60, 'pinteractions': 48},
        {'name': '432 x GAS', 'price': 132.16, 'gas_balance': 432, 'tinteractions': 60, 'pinteractions': 48},
    ]

    user_data = {
        'balance': user.money_balance,
    }

    return render_template('shop.html', title=title, user=user, user_status=user_status,
                           bundles=bundles, decimal=decimal, user_data=user_data)

@app.route("/shop/buy", methods=["POST"])
@login_required
def buy_bundle():
    from decimal import Decimal
    from datetime import datetime

    user = current_user
    user_id = user.id
    bundle_name = request.form.get('bundle_name')
    
    if not bundle_name:
        return jsonify(error="No bundle specified."), 400

    bundles = [
        {'name': '3 x McCC', 'price': 10.93, 'mccc_balance': 3, 'tinteractions': 5, 'pinteractions': 4},
        {'name': '9 x FUEL', 'price': 10.93, 'fuel_balance': 9, 'tinteractions': 5, 'pinteractions': 4},
        {'name': '36 x GAS', 'price': 10.93, 'gas_balance': 36, 'tinteractions': 5, 'pinteractions': 4},
        {'name': '6 x McCC', 'price': 21.86, 'mccc_balance': 6, 'tinteractions': 10, 'pinteractions': 8},
        {'name': '18 x FUEL', 'price': 21.86, 'fuel_balance': 18, 'tinteractions': 10, 'pinteractions': 8},
        {'name': '72 x GAS', 'price': 21.86, 'gas_balance': 72, 'tinteractions': 10, 'pinteractions': 8},
        {'name': '9 x McCC', 'price': 32.79, 'mccc_balance': 9, 'tinteractions': 15, 'pinteractions': 12},
        {'name': '27 x FUEL', 'price': 32.79, 'fuel_balance': 27, 'tinteractions': 15, 'pinteractions': 12},
        {'name': '108 x GAS', 'price': 32.79, 'gas_balance': 108, 'tinteractions': 15, 'pinteractions': 12},
        {'name': '12 x McCC', 'price': 43.72, 'mccc_balance': 12, 'tinteractions': 20, 'pinteractions': 16},
        {'name': '36 x FUEL', 'price': 43.72, 'fuel_balance': 36, 'tinteractions': 20, 'pinteractions': 16},
        {'name': '144 x GAS', 'price': 43.72, 'gas_balance': 144, 'tinteractions': 20, 'pinteractions': 16},
        {'name': '15 x McCC', 'price': 54.65, 'mccc_balance': 15, 'tinteractions': 25, 'pinteractions': 20},
        {'name': '45 x FUEL', 'price': 54.65, 'fuel_balance': 45, 'tinteractions': 25, 'pinteractions': 20},
        {'name': '180 x GAS', 'price': 54.65, 'gas_balance': 180, 'tinteractions': 25, 'pinteractions': 20},
        {'name': '18 x McCC', 'price': 65.58, 'mccc_balance': 18, 'tinteractions': 30, 'pinteractions': 24},
        {'name': '54 x FUEL', 'price': 65.58, 'fuel_balance': 54, 'tinteractions': 30, 'pinteractions': 24},
        {'name': '216 x GAS', 'price': 65.58, 'gas_balance': 216, 'tinteractions': 30, 'pinteractions': 24},
        {'name': '21 x McCC', 'price': 76.51, 'mccc_balance': 21, 'tinteractions': 35, 'pinteractions': 28},
        {'name': '63 x FUEL', 'price': 76.51, 'fuel_balance': 63, 'tinteractions': 35, 'pinteractions': 28},
        {'name': '252 x GAS', 'price': 76.51, 'gas_balance': 252, 'tinteractions': 35, 'pinteractions': 28},
        {'name': '24 x McCC', 'price': 87.44, 'mccc_balance': 24, 'tinteractions': 40, 'pinteractions': 32},
        {'name': '72 x FUEL', 'price': 87.44, 'fuel_balance': 72, 'tinteractions': 40, 'pinteractions': 32},
        {'name': '288 x GAS', 'price': 87.44, 'gas_balance': 288, 'tinteractions': 40, 'pinteractions': 32},
        {'name': '27 x McCC', 'price': 98.37, 'mccc_balance': 27, 'tinteractions': 45, 'pinteractions': 36},
        {'name': '81 x FUEL', 'price': 98.37, 'fuel_balance': 81, 'tinteractions': 45, 'pinteractions': 36},
        {'name': '324 x GAS', 'price': 98.37, 'gas_balance': 324, 'tinteractions': 45, 'pinteractions': 36},
        {'name': '30 x McCC', 'price': 109.30, 'mccc_balance': 30, 'tinteractions': 50, 'pinteractions': 40},
        {'name': '90 x FUEL', 'price': 109.30, 'fuel_balance': 90, 'tinteractions': 50, 'pinteractions': 40},
        {'name': '360 x GAS', 'price': 109.30, 'gas_balance': 360, 'tinteractions': 50, 'pinteractions': 40},
        {'name': '33 x McCC', 'price': 120.23, 'mccc_balance': 33, 'tinteractions': 55, 'pinteractions': 44},
        {'name': '99 x FUEL', 'price': 120.23, 'fuel_balance': 99, 'tinteractions': 55, 'pinteractions': 44},
        {'name': '396 x GAS', 'price': 120.23, 'gas_balance': 396, 'tinteractions': 55, 'pinteractions': 44},
        {'name': '36 x McCC', 'price': 132.16, 'mccc_balance': 36, 'tinteractions': 60, 'pinteractions': 48},
        {'name': '108 x FUEL', 'price': 132.16, 'fuel_balance': 108, 'tinteractions': 60, 'pinteractions': 48},
        {'name': '432 x GAS', 'price': 132.16, 'gas_balance': 432, 'tinteractions': 60, 'pinteractions': 48},
    ]

    bundle = next((b for b in bundles if b['name'] == bundle_name), None)
    if not bundle:
        return jsonify(error="Bundle not found."), 404

    # Check balance
    if user.money_balance < bundle['price']:
        flash("⚠️ Not enough Money on your Balance to buy this Bundle!", "warning")
        return jsonify(error="Insufficient balance."), 403

    # Apply effects
    user.money_balance -= Decimal(str(bundle['price']))
    user.mccc_balance += bundle.get('mccc_balance', 0)
    user.fuel_balance += bundle.get('fuel_balance', 0)
    user.gas_balance += bundle.get('gas_balance', 0)
    user.tinteraction_balance += bundle['tinteractions']
    user.pinteraction_balance += bundle['pinteractions']

    # Log standard purchase
    purchase = UserPurchase(
        user_id=user_id,
        bundle_name=bundle_name,
        amount=bundle['price'],
        balance_type="Purchase"
    )
    db.session.add(purchase)

    try:
        # Step 1: Create transaction in memory (don't add to DB yet!)
        tx = TransactionModel(
            from_user="0",
            to_user=user.id,
            track_id=None,
            amount=float(bundle['price']),
            tx_type='shop',
            user_id=user.id,
            data=json.dumps({
                'FUEL': bundle.get('fuel_balance', 0),
                'GAS': bundle.get('gas_balance', 0),
                'McCC': bundle.get('mccc_balance', 0),
                'TIA': bundle['tinteractions'],
                'PIA': bundle['pinteractions'],
                'emoji': '🛒',
            }),
            timestamp=datetime.utcnow()
        )

        # Step 2: Ensure pentapool exists and add transaction
        if not hasattr(blockchain, "pentapool") or not isinstance(blockchain.pentapool, dict):
            blockchain.pentapool = {
                "listenings": [],
                "interactions": [],
                "generations": [],
                "trades": [],
                "shop": []
            }

        blockchain.pentapool['shop'].append(tx)

        # Step 3: Create block from transaction
        last_block = blockchain.get_last_block()
        new_block = BlockchainBlock(
            index=last_block.index + 1,
            timestamp=datetime.utcnow(),
            transactions=[tx.to_dict()],
            previous_hash=BlockchainBlock.compute_hash(last_block),
            proof=blockchain.proof_of_work(last_block.proof),
            block_type="shop",
            creator_id=current_user.id
        )
        new_block.hash = BlockchainBlock.compute_hash(new_block)
        blockchain.add_block(new_block)

        # Step 4: Save new block to DB
        latest_block = db.session.query(BlockModel).order_by(BlockModel.index.desc()).first()
        new_index = latest_block.index + 1 if latest_block else 1

        block_model = BlockModel(
            index=new_index,
            timestamp=new_block.timestamp,
            previous_hash=new_block.previous_hash,
            proof=new_block.proof,
            block_type=new_block.block_type,
            creator_id=new_block.creator_id,
            hash=new_block.hash,
            data=json.dumps(new_block.to_dict())
        )
        db.session.add(block_model)
        db.session.commit()  # ⛳ Commit block so it gets ID

        # Step 5: Link transaction to block and add to DB
        tx.block_id = block_model.id
        db.session.add(tx)

        # Optional: Trigger auto-mining
        if hasattr(current_app.blockchain, 'try_auto_mine'):
            current_app.blockchain.try_auto_mine()

        db.session.commit()  # ✅ Final commit

        flash(f"Shop bundle '{bundle_name}' purchased successfully!", "success")

        try:
            # Compute total resources for pseudo Pentablock
            total_mccc = bundle.get('mccc_balance', 0)
            total_fuel = bundle.get('fuel_balance', 0)
            total_gas = bundle.get('gas_balance', 0)
            total_pia = bundle.get('pinteractions', 0)
            total_tia = bundle.get('tinteractions', 0)

            if total_mccc > 0 or total_fuel > 0 or total_gas > 0:
                pentablock_id = str(uuid4())  # Shared if grouping into same batch
                subblock_id = str(uuid4())    # Unique for this subblock

                # Save directly to DB
                # block_model should already exist in DB
                i3_subblock = I3SubBlock(
                    pentablock_id=block_model.id,  # integer FK
                    mc_used=total_mccc,
                    fuel_used=total_fuel,
                    gas_used=total_gas,
                    meta={
                        "user_id": user.id,
                        "bundle_name": bundle_name,
                        "timestamp": datetime.utcnow().isoformat(),
                        "PIA": total_pia,
                        "TIA": total_tia,
                        "source": "shop",
                        "linked_block_id": block_model.id,  # optional, you can keep for reference
                    }
                )

                db.session.add(i3_subblock)
                db.session.commit()

                # Send into pipeline
                process_mined_pentablock(pentablock_id)

                app.logger.info(
                    f"✅ Shop purchase subblock saved: "
                    f"SubBlockID={subblock_id}, PentablockID={pentablock_id}, "
                    f"McCC={total_mccc}, FUEL={total_fuel}, GAS={total_gas}"
                )

        except Exception as e:
            app.logger.exception(f"Failed to feed shop/buy rewards into i3 pipeline: {e}")

    except Exception as e:
        db.session.rollback()
        print("❌ ERROR DURING SHOP TX:", str(e))
        import traceback; traceback.print_exc()
        flash("An error occurred during the shop purchase.", "danger")

    flash(f"You successfully bought the {bundle_name} bundle!", "success")
    return jsonify(message=f"You successfully bought the {bundle_name} bundle!")

@app.route("/purchases")
@login_required
def purchases():
    title = "MusicChain - Purchase-History"
    purchases = UserPurchase.query.filter_by(user_id=current_user.id).order_by(UserPurchase.created_at.desc()).all()
    return render_template("purchases.html", purchases=purchases, title=title)


@app.route('/claim_reward', methods=['GET', 'POST'])
def claim_reward():
    user_id = request.json.get('user_id')
    track_id = request.json.get('track_id', None)
    type = request.json.get('type')
    amount = request.json.get('amount')

    if not user_id or not type or not amount:
        return jsonify({'message': 'Missing parameters'}), 400

    # Create the claim entry
    claim = ClaimHistory(user_id=user_id, track_id=track_id, type=type, amount=amount)
    db.session.add(claim)
    db.session.commit()

    return jsonify({'message': 'Reward claimed successfully', 'claim': claim.id}), 201

@app.route('/convert_to_itc', methods=['POST'])
def convert_to_itc():
    user_id = request.json.get('user_id')
    mccc_spent = request.json.get('mccc_spent')
    itc_earned = request.json.get('itc_earned')

    if not user_id or not mccc_spent or not itc_earned:
        return jsonify({'message': 'Missing parameters'}), 400

    # Create the ITC conversion entry
    conversion = ITCConversion(user_id=user_id, mccc_spent=mccc_spent, itc_earned=itc_earned)
    db.session.add(conversion)
    db.session.commit()

    return jsonify({'message': 'Conversion successful', 'conversion': conversion.id}), 201


@app.route('/notifications/unread_count')
@login_required
def unread_notif_count():
    count = Notification.query.filter_by(user_id=current_user.id, is_read=False).count()
    return jsonify({'count': count})

@app.route('/notifications')
@login_required
def notifications():
    title = "MusicChain - Notifications"

    # Mark all unread notifications as read for the current user
    unread_notifications = Notification.query.filter_by(user_id=current_user.id, is_read=False).all()
    for notif in unread_notifications:
        notif.is_read = True
    db.session.commit()

    # Now fetch all notifications (including those just marked as read)
    user_notifications = Notification.query.filter_by(user_id=current_user.id).order_by(Notification.timestamp.desc()).all()

    return render_template('notifications.html', notifications=user_notifications, title=title)

@app.context_processor
def inject_notification_status():
    if current_user.is_authenticated:
        has_unread_notifications = Notification.query.filter_by(
            user_id=current_user.id,
            is_read=False
        ).first() is not None
    else:
        has_unread_notifications = False
    return dict(has_unread_notifications=has_unread_notifications)

@app.context_processor
def inject_notification_status():
    if current_user.is_authenticated:
        unread = Notification.query.filter_by(
            user_id=current_user.id,
            is_read=False
        ).count()
        app.logger.debug(f"User {current_user.id} has {unread} unread notifications")
        has_unread_notifications = unread > 0
    else:
        has_unread_notifications = False
    return dict(has_unread_notifications=has_unread_notifications)

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    title = "MusicChain - SignUp"
    user = current_user if current_user.is_authenticated else None
    user_status = session.get('user_status')

    # Redirect if user is already authenticated
    if user:
        return redirect(url_for('index', title=title, user=user))

    if request.method == 'GET':
        return render_template('signup.html', title=title, user=user, user_status=user_status)

    if request.method == 'POST':
        # Ensure request is JSON
        if not request.is_json:
            return jsonify({"message": "Invalid content type, expected application/json."}), 400

        data = request.get_json()
        username = data.get('username')
        email = data.get('email')
        password = data.get('password')

        # Basic validation
        if not username or not email or not password:
            return jsonify({"message": "All fields are required."}), 400

        # Email uniqueness check
        if User.query.filter_by(email=email).first():
            return jsonify({"message": "Email already exists. Please choose a different email."}), 400

        # Username uniqueness check
        if User.query.filter_by(username=username).first():
            return jsonify({"message": "Username already exists. Please choose a different username."}), 400

        # Create user
        password_hash = bcrypt.generate_password_hash(password).decode('utf-8')
        new_user = User(
            username=username,
            email=email,
            password_hash=password_hash,
            profile_picture_path=None,
        )

        # Add to DB
        db.session.add(new_user)

        try:
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            logger.error(f"Error during signup: {e}")
            return jsonify({"message": "An error occurred while signing up. Please try again."}), 500

        return jsonify({"message": "Signup successful."}), 201

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))  # Ensure user is fetched correctly

# ---- Login Route ----
@app.route('/login', methods=['GET', 'POST'])
def login():
    title = "MusicChain - Login"
    error = None
    user_status = session.get('user_status')
    user = current_user if current_user.is_authenticated else None

    if request.method == 'POST':
        data = request.get_json()
        if not data:
            return jsonify({"message": "Invalid request format"}), 400
        
        email = data.get('email')
        password = data.get('password')

        if not email or not password:
            return jsonify({"message": "Email and password are required"}), 400

        user = User.query.filter_by(email=email).first()

        if not user or not bcrypt.check_password_hash(user.password_hash, password):
            return jsonify({"message": "Invalid email or password"}), 401

        # ✅ Login the user
        login_user(user, remember=True)
        session['user_id'] = user.id

        # ✅ Passive generation and daily claims
        msg_parts = ["Login successful."]

        db.session.commit()

        return jsonify({
            "message": " ".join(msg_parts),
        }), 200

    # GET request = render login page
    return render_template('login.html', title=title, error=error, user=user, user_status=user_status)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have successfully logged out.', 'success')
    return redirect(url_for('backpage.backpage'))  # Should work if the blueprint & route match


def get_track(track_id):
    # Fetch the track using SQLAlchemy
    track = db.session.get(Track, track_id)
    return track

def get_current_track_id():
    # Fetch current track ID from the session
    return session.get('current_track_id')

with app.app_context():
    def upload_tracks():
# Example implementation: retrieve track data from a database
# You'll need to replace this with your actual implementation
        tracks_data = {}  # Dictionary to store uploaded tracks data

        # Assume you have a Track model with attributes 'id', 'artist', 'title', 'user_id', etc.
        # You need to query the database to get the tracks uploaded by users
        tracks = Track.query.all()
        for track in tracks:
            print(track.id, track.title, track.audio_filename, track.waveform_image_filename)

        # Populate tracks_data dictionary with user tracks
        for track in tracks:
            user_id = track.user_id
            if user_id not in tracks_data:
                tracks_data[user_id] = []
            # Append track data to the list of tracks for the user
            tracks_data[user_id].append({
                'id': track.id,
                'artist': track.artistname,
                'trackname': track.trackname,
                'title': track.title,
                'genre': track.genre,
                'listenings': track.listenings,
                'playtime': track.playtime,
                'comments': track.comments,
                'description': track.description,
                'downloads_count': track.downloads_count,
                'track_image_filename': track.track_image_filename,
                'waveform_image_filename': track.waveform_image_filename,
                'like_count': track.like_count,
                'repost_count': track.repost_count, 
                'track_followers_count': track.track_followers_count,
                'listened_by': track.listened_by
            })

        return tracks_data

@app.route('/display_upload_tracks')
@login_required
def display_upload_tracks():
    # Filter upload_tracks based on the user ID
    current_user_id = current_user.id
    user_tracks = [track for track in upload_tracks if track.get('user') == current_user_id]
    return f"User's tracks: {user_tracks}"

# Function to retrieve the currently logged-in user (replace with your authentication logic)
def get_current_user():
    return current_user

## Define function to fetch uploaded tracks data
def get_upload_tracks():
    # Assuming this function returns user's uploaded tracks
    # You need to implement this function
    tracks_data = ...  # Implement logic to fetch tracks data
    if tracks_data is None:
        return {}  # Return an empty dictionary if tracks data is None
    else:
        return tracks_data

from urllib.parse import quote, unquote

original_string = "I3lackout"
encoded_string = quote(original_string)
decoded_string = unquote(encoded_string)

from urllib.parse import quote

@app.template_filter('urlencode')
def urlencode_filter(value):
    if isinstance(value, str):
        return quote_plus(value)
    return quote_plus(str(value))  # Convert to string if it's not already

from flask import jsonify

def get_current_user():
    # Example function to retrieve the logged-in user
    # You should implement your actual user retrieval logic
    # For example, if using Flask-Login:
    from flask_login import current_user
    return current_user  # Ensure current_user is the logged-in user

@app.route('/track/<int:track_id>/listen', methods=['POST'])
def listen_to_track(track_id):
    current_user = get_current_user()  # Implement this function to get the current user
    playtime = request.json.get('playtime')

    if not playtime or not isinstance(playtime, int):
        return jsonify(success=False, message="Invalid playtime"), 400

    # Create a new UserListening entry
    new_listening = UserListening(user_id=current_user.id, track_id=track_id, playtime=playtime)
    
    # Add to the session and commit
    db.session.add(new_listening)
    
    # Increment the given listenings count
    current_user.user_total_given_listenings += 1
    db.session.commit()

    # Access the updated value directly from current_user (no need to re-query the database)
    updated_listenings = current_user.user_total_given_listenings
    
    # Debugging print statement
    print(f'Total listenings given by user {current_user.id}: {updated_listenings}')
    
    # Return the updated value of user_total_given_listenings
    return jsonify(success=True, message="Listening recorded", given_listenings=updated_listenings)

PINTERACTION_REWARDS = {
    'stalk': {
        'mccc': 1,
        'fuel': 0,
        'gas': 0
    },
    'hugg': {
        'mccc': 0,
        'fuel': 2,
        'gas': 1
    },
    'promote': {
        'mccc': 3,
        'fuel': 1,
        'gas': 0
    },
    'collab_request': {
        'mccc': 0,
        'fuel': 0,
        'gas': 5
    },
    'inspire': {
        'mccc': 1,
        'fuel': 0,
        'gas': 3
    },
    'propose_trade': {
        'mccc': 2,
        'fuel': 2,
        'gas': 2
    },
    'favourite': {
        'mccc': 1,
        'fuel': 1,
        'gas': 0
    },
    'mentor': {
        'mccc': 4,
        'fuel': 0,
        'gas': 1
    },
    'send_gift': {
        'mccc': 0,
        'fuel': 3,
        'gas': 2
    },
    'remix_request': {
        'mccc': 2,
        'fuel': 1,
        'gas': 1
    },
    'mindblown': {
        'mccc': 1,
        'fuel': 1,
        'gas': 3
    },
    'peek': {
        'mccc': 0,
        'fuel': 0,
        'gas': 1
    },
}

@app.route('/user/<username>', methods=['GET', 'POST'])
@login_required
def user(username):
    decoded_username = unquote(username)
    user = User.query.filter_by(username=decoded_username).first_or_404()

    pinteraction_types = [
        'stalk', 'hugg', 'promote', 'collab_request', 'inspire',
        'propose_trade', 'favourite', 'mentor', 'send_gift', 'remix_request', 'mindblown', 'peek'
    ]

    liked_track_ids = {
        tid for (tid,) in db.session.query(UserLike.track_id)
        .filter_by(user_id=current_user.id).all()
    }

    reposted_track_ids = {
        tid for (tid,) in db.session.query(UserRepost.track_id)
        .filter_by(user_id=current_user.id).all()
    }

    followed_track_ids = {
        tid for (tid,) in db.session.query(TrackFollower.track_id)
        .filter_by(follower_id=current_user.id).all()
    }

    downloaded_track_ids = {
        tid for (tid,) in db.session.query(Downloadings.track_id)
        .filter_by(user_id=current_user.id).all()
    }

    commented_track_ids = {
        tid for (tid,) in db.session.query(Commentings.track_id)
        .filter_by(user_id=current_user.id).all()
    }

    favourited_track_ids = {
        tid for (tid,) in db.session.query(UserFavourite.track_id)
        .filter_by(user_id=user.id).all()
    }

    pinteraction_count = {}
    for interaction_type in pinteraction_types:
        count = db.session.query(PInteraction).filter_by(
            target_user_id=user.id,
            interaction_type=interaction_type
        ).count()
        pinteraction_count[interaction_type] = count

    tracks_by_genre = request.args.get('genre', '')
    decoded_genre = unquote(tracks_by_genre).replace('+', ' ') if tracks_by_genre else ''
    base_genre = decoded_genre.split()[0] if decoded_genre else ''

    tracks = Track.query.filter(
        or_(
            Track.genre.ilike(f'%{base_genre}%'),
        )
    ).all()

    all_user_tracks = (
        Track.query
        .filter_by(user_id=user.id)
        .order_by(Track.timestamp.desc())  # or .timestamp.desc() if that's your field name
        .all()
    )

    actions = []
    action_sets = {
        'liked': liked_track_ids,
        'reposted': reposted_track_ids,
        'followed': followed_track_ids,
        'downloaded': downloaded_track_ids,
        'commented': commented_track_ids,
        'favourited': favourited_track_ids,
    }
    tracks_data = []

    for track in all_user_tracks:
        track.actions = []
        if track.id in liked_track_ids:
            track.actions.append('liked')
        if track.id in reposted_track_ids:
            track.actions.append('reposted')
        if track.id in followed_track_ids:
            track.actions.append('followed')
        if track.id in downloaded_track_ids:
            track.actions.append('downloaded')
        if track.id in commented_track_ids:
            track.actions.append('commented')
        if track.id in favourited_track_ids:  # <- Add this line
            track.actions.append('favourited')


    user_data = {
        'mccc_balance': user.mccc_balance,
        'itc_balance': user.itc_balance,
        'balance': user.money_balance,
        'pinteraction_balance': user.pinteraction_balance,
        'tinteraction_balance': user.tinteraction_balance,
        'fuel_balance': user.fuel_balance,
        'gas_balance': user.gas_balance,
        'actions': actions,
    }

    track = tracks[0] if tracks else None
    default_background_image = 'default_background_image.png'
    total_received_playtime = db.session.query(func.sum(Track.playtime)).filter_by(user_id=user.id).scalar() or 0

    # Constants for MCCC calculations
    MCCC_PER_SEC_LISTENER = 0.0000003521316
    MCCC_PER_SEC_CREATOR = 0.00000000361
    MCCC_PER_SEC_CHAIN = 0.00000000301

    total_mccc = 0  # or None, or a calculated fallback

    playtime = track.playtime or 0
    track_metrics = []

    for track in all_user_tracks:
        playtime = track.playtime or 0

        listener_mccc = round(playtime * MCCC_PER_SEC_LISTENER, 10)
        creator_mccc = round(playtime * MCCC_PER_SEC_CREATOR, 10)
        chain_mccc = round(playtime * MCCC_PER_SEC_CHAIN, 10)
        likes_mccc = (track.like_count or 0) * 0.00039
        boosts_mccc = (track.repost_count or 0) * 0.00039
        followers_mccc = (track.track_followers_count or 0) * 0.02477
        downloads_mccc = (track.downloads_count or 0) * 0.33277
        comments_mccc = (track.comment_count or 0) * 0.00039

        total_mccc = round(
            listener_mccc + creator_mccc + chain_mccc +
            likes_mccc + boosts_mccc +
            followers_mccc + downloads_mccc + comments_mccc, 10
        ) or 0

        track_metrics.append({
            'track': track,
            'listener_mccc': listener_mccc,
            'creator_mccc': creator_mccc,
            'chain_mccc': chain_mccc,
            'likes_mccc': likes_mccc,
            'boosts_mccc': boosts_mccc,
            'followers_mccc': followers_mccc,
            'downloads_mccc': downloads_mccc,
            'comments_mccc': comments_mccc,
            'total_mccc': total_mccc,
            'is_favourited': track.id in favourited_track_ids,
        })
    total_received_listenings = 0
    commenting_tracks = []

    for track_item in all_user_tracks:
        total_received_listenings += track_item.total_received_listenings
        comments = UserComments.query.filter_by(track_id=track_item.id).all()
        commenting_tracks.extend(comments)

    listenings_given_by_user = (
        db.session.query(UserListening)
        .join(Track, UserListening.track_id == Track.id)
        .filter(UserListening.user_id == current_user.id)
        .filter(Track.user_id != current_user.id)
        .all()
    )

    user_total_given_listenings = sum(ul.listenings for ul in listenings_given_by_user)
    current_user.user_total_given_listenings = user_total_given_listenings
    db.session.commit()

    track_count = len(all_user_tracks)
    like_count = UserLike.query.filter_by(user_id=user.id).count()
    likening_count = (
        db.session.query(UserLike)
        .join(Track, UserLike.track_id == Track.id)
        .filter(Track.user_id == user.id)
        .count()
    )
    repost_count = UserRepost.query.filter_by(user_id=user.id).count()
    repostening_count = (
        db.session.query(UserRepost)
        .join(Track, UserRepost.track_id == Track.id)
        .filter(Track.user_id == user.id)
        .count()
    )
    track_follow_count = TrackFollower.query.filter_by(follower_id=user.id).count()
    track_following_count = (
        db.session.query(TrackFollower)
        .join(Track, TrackFollower.track_id == Track.id)
        .filter(Track.user_id == user.id)
        .count()
    )
    download_count = Downloadings.query.filter_by(user_id=user.id).count()
    downloading_count = (
        db.session.query(Downloadings)
        .join(Track, Downloadings.track_id == Track.id)
        .filter(Track.user_id == user.id)
        .count()
    )
    commenting_count = (
        db.session.query(UserComments)
        .join(Track, UserComments.track_id == Track.id)
        .filter(Track.user_id == user.id)
        .filter(UserComments.user_id != user.id)
        .count()
    )
    comment_count = (
        db.session.query(UserComments)
        .filter_by(user_id=user.id)
        .count()
    )

    received_pinteractions = db.session.query(PInteraction).filter_by(
        target_user_id=user.id
    )   .order_by(desc(PInteraction.timestamp)).limit(31).all()

    track_metrics_dict = {metric['track'].id: metric for metric in track_metrics}

    title = f"{user.username}"

    return render_template(
        'user.html',
        total_mccc=total_mccc,
        profile_user=user,
        TIER_ICONS=TIER_ICONS,
        title=title,
        user=user,
        track=track,
        tracks_by_genre=tracks_by_genre,
        tracks_data=all_user_tracks,
        track_count=track_count,
        like_count=like_count,
        likening_count=likening_count,
        repost_count=repost_count,
        repostening_count=repostening_count,
        track_follow_count=track_follow_count,
        track_following_count=track_following_count,
        user_total_given_listenings=user_total_given_listenings,
        total_received_listenings=total_received_listenings,
        download_count=download_count,
        downloading_count=downloading_count,
        comment_count=comment_count,
        commenting_count=commenting_count,
        track_metrics=track_metrics,
        default_background_image=default_background_image,
        total_received_playtime=total_received_playtime,
        received_pinteractions=received_pinteractions,
        pinteraction_types=pinteraction_types,
        pinteraction_count=pinteraction_count,
        user_data=user_data,
        actions=actions,  # Pass to template
        track_metrics_dict=track_metrics_dict
    )

from sqlalchemy import func

def get_user_data(user_id):
    """Fetch user data dynamically based on user_id."""
    user_data = (
        db.session.query(
            User.username,
            User.user_total_given_listenings,
            User.user_total_given_playtime
        )
        .filter(User.id == user_id)
        .first()
    )
    return user_data

@app.route('/api/update_user_listenings', methods=['POST'])
@login_required
def update_user_listenings():
    data = request.get_json()

    # Validate input data
    user_id = data.get('user_id')
    track_id = data.get('track_id')
    playtime = data.get('playtime')  # Time in seconds
    listenings = data.get('listenings', 1)  # Default to 1 if missing

    # Check if required data exists
    if not user_id or not track_id or playtime is None:
        return jsonify({'status': 'failed', 'message': 'Missing required fields'}), 400

    # Ensure playtime is a valid number
    try:
        playtime = float(playtime)
    except ValueError:
        return jsonify({'status': 'failed', 'message': 'Invalid playtime'}), 400

    # Fetch user and track
    user = User.query.get(user_id)
    track = Track.query.get(track_id)

    # Check if user and track are found
    if not user:
        return jsonify({'status': 'failed', 'message': 'User not found'}), 404
    if not track:
        return jsonify({'status': 'failed', 'message': 'Track not found'}), 404

    try:
        # Update user statistics
        user.user_total_given_listenings += listenings
        user.user_total_given_playtime += playtime

        # Optionally update track statistics
        track.total_given_listenings += listenings
        track.total_given_playtime += playtime

        # Update or insert user listening record
        user_listening = UserListening.query.filter_by(user_id=user_id, track_id=track_id).first()
        if user_listening:
            user_listening.user_total_given_listenings_l += listenings
            user_listening.user_total_given_playtime_l += playtime
        else:
            user_listening = UserListening(
                user_id=user_id,
                track_id=track_id,
                user_total_given_listenings_l=listenings,
                user_total_given_playtime_l=playtime
            )
            db.session.add(user_listening)

        # Commit changes
        db.session.commit()
        return jsonify({'status': 'success'}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'status': 'failed', 'message': f'Error updating database: {str(e)}'}), 500

@app.route('/user/<username>/listenings', methods=['GET'])
@login_required
def user_listenings(username):
    title = f"📼 Tracks Listenings To By Others From {username} 📼"
    
    user = User.query.filter_by(username=username).first_or_404()

    # Fetch all tracks belonging to the profile owner
    tracks = db.session.query(Track).filter(Track.user_id == user.id).all()
    track_ids = [track.id for track in tracks]

    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')

    # Retrieve the selected track
    track_id = request.args.get('track_id', type=int)
    track = Track.query.get_or_404(track_id) if track_id else None

    # Base query
    query = db.session.query(Track, User).join(User, Track.user_id == User.id)

    if search_query:
        try:
            if filter_by == 'username':
                query = query.filter(User.username.ilike(f"%{search_query}%"))
            elif filter_by == 'genre':
                query = query.filter(Track.genre.ilike(f"%{search_query}%"))
            elif filter_by == 'trackname':
                query = query.filter(Track.trackname.ilike(f"%{search_query}%"))
            elif filter_by == 'user_id' and search_query.isdigit():
                query = query.filter(Track.user_id == int(search_query))
        except ValueError as e:
            app.logger.error(f"Filtering error: {e}")

    if not track_ids:
        return render_template('listenings.html', title=title, listenings_tracks=[])

    # Query listenings data
    listenings_data = (
        db.session.query(
            UserListening.user_id,
            User.username.label('listener_username'),
            Track.id.label('track_id'),
            Track.title.label('track_title'),
            Track.genre.label('track_genre'),
            Track.artistname.label('artistname'),
            Track.listenings.label('track_total_listenings'),
            Track.playtime.label('track_total_playtime'),
            Track.current_playtime.label('track_current_playtime'),
            UserListening.listenings.label('user_total_given_listenings'),
            UserListening.playtime.label('user_total_given_playtime'),
        )
        .join(Track, Track.id == UserListening.track_id)
        .join(User, User.id == UserListening.user_id)
        .filter(UserListening.track_id.in_(track_ids))
        .filter(UserListening.user_id != user.id)
        .group_by(
            UserListening.user_id,
            User.username,
            Track.id,
            Track.title,
            Track.genre,
            Track.artistname,
            Track.listenings,
            Track.playtime,
            Track.current_playtime,
            UserListening.listenings,
            UserListening.playtime,
        )
        .all()
    )

    # Real per-second reward rates
    mccc_per_sec_listener = 0.0000003521316
    mccc_per_sec_creator = 0.00000000361
    mccc_per_sec_chain = 0.00000000301

    fuel_per_sec_listener = -0.0000007
    fuel_per_sec_creator = 0.0000000045313
    fuel_per_sec_chain = 0.0000000274

    gas_per_sec_listener = 0.0000003
    gas_per_sec_creator = -0.0000000131
    gas_per_sec_chain = 0.0000000381

    formatted_listenings_tracks = []

    for row in listenings_data:
        playtime = row.user_total_given_playtime

        # Simulate rewards
        rewards = {
            'listener': {
                'mccc': round(playtime * mccc_per_sec_listener, 10),
                'gas': round(playtime * gas_per_sec_listener, 10),
                'fuel': round(playtime * fuel_per_sec_listener, 10)
            },
            'creator': {
                'mccc': round(playtime * mccc_per_sec_creator, 10),
                'gas': round(playtime * gas_per_sec_creator, 10),
                'fuel': round(playtime * fuel_per_sec_creator, 10)
            },
            'musicchain': {
                'mccc': round(playtime * mccc_per_sec_chain, 10),
                'gas': round(playtime * gas_per_sec_chain, 10),
                'fuel': round(playtime * fuel_per_sec_chain, 10)
            }
        }

        formatted_listenings_tracks.append({
            'listener_username': row.listener_username,
            'track_id': row.track_id,
            'track_title': row.track_title,
            'artistname': row.artistname,
            'track_total_listenings': row.track_total_listenings,
            'track_total_playtime': row.track_total_playtime,
            'track_current_playtime': row.track_current_playtime,
            'user_total_given_listenings': row.user_total_given_listenings,
            'user_total_given_playtime': row.user_total_given_playtime,
            'track_playtime': row.track_total_playtime,
            'genre': row.track_genre,
            'rewards': rewards,
        })

    return render_template('listenings.html', title=title, listenings_tracks=formatted_listenings_tracks, search_query=search_query, track=track, track_id=track_id)

@app.route('/user/<username>/listeneds', methods=['GET'])
@login_required
def user_listeneds(username):
    title = f"📼 Tracks Listened To By {username} 📼"
    user = User.query.filter_by(username=username).first_or_404()

    # Get all unique track IDs the user has listened to
    track_ids = (
        db.session.query(UserListening.track_id)
        .filter(UserListening.user_id == user.id)
        .distinct()
        .all()
    )
    track_ids = [t[0] for t in track_ids]

    # Handle search
    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')
    track_id = request.args.get('track_id', type=int)
    track = Track.query.get_or_404(track_id) if track_id else None

    # If no listened tracks found, render empty
    if not track_ids:
        return render_template('listeneds.html', title=title, listened_tracks=[])

    # Base query for listened tracks with metadata and aggregation
    listeneds_data = (
        db.session.query(
            UserListening.user_id,
            User.username.label('listener_username'),
            Track.id.label('track_id'),
            Track.title.label('track_title'),
            Track.genre.label('track_genre'),
            Track.artistname.label('artistname'),
            Track.listenings.label('track_total_listenings'),
            Track.playtime.label('track_total_playtime'),
            Track.current_playtime.label('track_current_playtime'),
            func.sum(UserListening.listenings).label('user_total_given_listenings'),
            func.sum(UserListening.playtime).label('user_total_given_playtime'),
        )
        .join(Track, Track.id == UserListening.track_id)
        .join(User, User.id == UserListening.user_id)
        .filter(UserListening.track_id.in_(track_ids))
        .filter(UserListening.user_id == user.id)
        .group_by(
            UserListening.user_id,
            User.username,
            Track.id,
            Track.title,
            Track.genre,
            Track.artistname,
            Track.listenings,
            Track.playtime,
            Track.current_playtime,
        )
    )

    # Apply search filters if present
    if search_query:
        try:
            if filter_by == 'username':
                listeneds_data = listeneds_data.filter(User.username.ilike(f"%{search_query}%"))
            elif filter_by == 'genre':
                listeneds_data = listeneds_data.filter(Track.genre.ilike(f"%{search_query}%"))
            elif filter_by == 'trackname':
                listeneds_data = listeneds_data.filter(Track.title.ilike(f"%{search_query}%"))
            elif filter_by == 'user_id' and search_query.isdigit():
                listeneds_data = listeneds_data.filter(Track.user_id == int(search_query))
        except ValueError as e:
            app.logger.error(f"Filtering error: {e}")

    results = listeneds_data.all()

    if not results:
        return render_template(
            'listeneds.html',
            title=title,
            listened_tracks=[],
            search_query=search_query,
            track=track,
            track_id=track_id
        )

    # Reward constants
    mccc_per_sec_listener = 0.0000003521316
    mccc_per_sec_creator = 0.00000000361
    mccc_per_sec_chain = 0.00000000301

    fuel_per_sec_listener = -0.0000007
    fuel_per_sec_creator = 0.0000000045313
    fuel_per_sec_chain = 0.0000000274

    gas_per_sec_listener = 0.0000003
    gas_per_sec_creator = -0.0000000131
    gas_per_sec_chain = 0.0000000381

    formatted_listened_tracks = []

    for row in results:
        playtime = row.user_total_given_playtime

        rewards = {
            'listener': {
                'mccc': round(playtime * mccc_per_sec_listener, 10),
                'gas': round(playtime * gas_per_sec_listener, 10),
                'fuel': round(playtime * fuel_per_sec_listener, 10)
            },
            'creator': {
                'mccc': round(playtime * mccc_per_sec_creator, 10),
                'gas': round(playtime * gas_per_sec_creator, 10),
                'fuel': round(playtime * fuel_per_sec_creator, 10)
            },
            'musicchain': {
                'mccc': round(playtime * mccc_per_sec_chain, 10),
                'gas': round(playtime * gas_per_sec_chain, 10),
                'fuel': round(playtime * fuel_per_sec_chain, 10)
            }
        }

        formatted_listened_tracks.append({
            'listener_username': row.listener_username,
            'track_id': row.track_id,
            'track_title': row.track_title,
            'artistname': row.artistname,
            'track_total_listenings': row.track_total_listenings,
            'track_total_playtime': row.track_total_playtime,
            'track_current_playtime': row.track_current_playtime,
            'user_total_given_listenings': row.user_total_given_listenings,
            'user_total_given_playtime': playtime,
            'track_playtime': row.track_total_playtime,
            'genre': row.track_genre,
            'rewards': rewards,
        })

    return render_template(
        'listeneds.html',
        title=title,
        listened_tracks=formatted_listened_tracks,
        search_query=search_query,
        track=track,
        track_id=track_id
    )

@app.route('/user/<username>/user_track_listenings/<int:track_id>', methods=['GET'])
@login_required
def user_track_listenings(username, track_id):
    title = f"📼 Listenings For {username}'s Track {track_id} By Others 📼"

    user = User.query.filter_by(username=username).first_or_404()
    track = Track.query.filter_by(id=track_id, user_id=user.id).first_or_404()

    # Reward rates per second
    mccc_per_sec_listener = 0.0000003521316
    mccc_per_sec_creator = 0.00000000361
    mccc_per_sec_chain = 0.00000000301

    fuel_per_sec_listener = -0.0000007
    fuel_per_sec_creator = 0.0000000045313
    fuel_per_sec_chain = 0.0000000274

    gas_per_sec_listener = 0.0000003
    gas_per_sec_creator = -0.0000000131
    gas_per_sec_chain = 0.0000000381

    # Fetch listenings for this track by other users (not the creator)
    listenings_data = (
        db.session.query(
            UserListening.user_id,
            User.username.label('listener_username'),
            Track.id.label('track_id'),
            Track.title.label('track_title'),
            Track.genre.label('track_genre'),
            Track.artistname.label('artistname'),
            Track.listenings.label('track_total_listenings'),
            Track.playtime.label('track_total_playtime'),
            Track.current_playtime.label('track_current_playtime'),
            UserListening.listenings.label('user_total_given_listenings'),
            UserListening.playtime.label('user_total_given_playtime'),
            UserListening.listened_at.label('listened_at'),
        )
        .join(Track, Track.id == UserListening.track_id)
        .join(User, User.id == UserListening.user_id)
        .filter(UserListening.track_id == track_id)
        .filter(UserListening.user_id != user.id)
        .order_by(UserListening.listened_at.desc())
        .all()
    )

    if not listenings_data:
        return render_template('user_track_listenings.html', title=title, listenings_tracks=[])

    formatted_listenings_tracks = []

    for data in listenings_data:
        # Individual playtime
        playtime = data.user_total_given_playtime or 0

        # Individual rewards
        rewards = {
            'listener': {
                'mccc': round(playtime * mccc_per_sec_listener, 10),
                'fuel': round(playtime * fuel_per_sec_listener, 10),
                'gas': round(playtime * gas_per_sec_listener, 10),
            },
            'creator': {
                'mccc': round(playtime * mccc_per_sec_creator, 10),
                'fuel': round(playtime * fuel_per_sec_creator, 10),
                'gas': round(playtime * gas_per_sec_creator, 10),
            },
            'musicchain': {
                'mccc': round(playtime * mccc_per_sec_chain, 10),
                'fuel': round(playtime * fuel_per_sec_chain, 10),
                'gas': round(playtime * gas_per_sec_chain, 10),
            }
        }

        formatted_listenings_tracks.append({
            'listener_username': data.listener_username,
            'track_id': data.track_id,
            'track_title': data.track_title,
            'track_genre': data.track_genre,
            'artistname': data.artistname,
            'listened_at': data.listened_at,
            'track_total_listenings': data.track_total_listenings,
            'track_total_playtime': data.track_total_playtime,
            'track_current_playtime': data.track_current_playtime,
            'user_total_given_listenings': data.user_total_given_listenings,
            'user_total_given_playtime': playtime,
            'user_fuel_balance': rewards['listener']['fuel'],
            'user_gas_balance': rewards['listener']['gas'],
            'user_mccc_balance': rewards['listener']['mccc'],
            'artist_fuel_balance': rewards['creator']['fuel'],
            'artist_gas_balance': rewards['creator']['gas'],
            'artist_mccc_balance': rewards['creator']['mccc'],
            'musicchain_fuel_balance': rewards['musicchain']['fuel'],
            'musicchain_gas_balance': rewards['musicchain']['gas'],
            'musicchain_mccc_balance': rewards['musicchain']['mccc'],
        })

    return render_template(
        'user_track_listenings.html',
        title=title,
        track=track,
        listenings_tracks=formatted_listenings_tracks,
        rewards=rewards
    )

@app.route('/user/<username>/track/user_track_followings/<int:track_id>', methods=['GET'])
@login_required
def user_track_followings(username, track_id):
    title = f"📼 Followings For {username}'s Track {track_id} By Others 📼"

    user = User.query.filter_by(username=username).first_or_404()
    track = Track.query.filter_by(id=track_id, user_id=user.id).first_or_404()

    # Reward rates per second
    mccc_per_tia_listener = -0.02777
    mccc_per_tia_creator = 0.02516
    mccc_per_tia_chain = 0.0076

    fuel_per_tia_listener = -0.0083
    fuel_per_tia_creator = 0.0028
    fuel_per_tia_chain = 0.00125

    gas_per_tia_listener = 0.0028
    gas_per_tia_creator = -0.0066
    gas_per_tia_chain = 0.00125

    # Fetch all followings data for the given track
    followings_data = (
        db.session.query(
            User.username.label('follower_username'),
            TrackFollower.timestamp.label('follow_time'),
            Track.id.label('track_id'),
            Track.trackname.label('track_title'),
            Track.genre.label('track_genre'),
            Track.artistname.label('artistname')
        )
        .join(TrackFollower, TrackFollower.follower_id == User.id)
        .join(Track, Track.id == TrackFollower.track_id)
        .filter(TrackFollower.track_id == track_id)
        .order_by(TrackFollower.timestamp.desc())
        .all()
    )

    # Calculate follow count for this track (same logic as in trackfollowings)
    follow_count = len(followings_data)  # Count the number of followings

    # Individual rewards
    rewards = {
        'listener': {
            'mccc': round(follow_count * mccc_per_tia_listener, 10),
            'fuel': round(follow_count * fuel_per_tia_listener, 10),
            'gas': round(follow_count * gas_per_tia_listener, 10),
        },
        'creator': {
            'mccc': round(follow_count * mccc_per_tia_creator, 10),
            'fuel': round(follow_count * fuel_per_tia_creator, 10),
            'gas': round(follow_count * gas_per_tia_creator, 10),
        },
        'musicchain': {
            'mccc': round(follow_count * mccc_per_tia_chain, 10),
            'fuel': round(follow_count * fuel_per_tia_chain, 10),
            'gas': round(follow_count * gas_per_tia_chain, 10),
        }
    }

    # Format followings data with follow count
    formatted_followings = [
        {
            'follower_username': following.follower_username,
            'track_id': following.track_id,
            'track_title': following.track_title,
            'track_genre': following.track_genre,
            'artistname': following.artistname,
            'track_genre': following.track_genre,
            'follow_time': following.follow_time.strftime('%Y-%m-%d %H:%M:%S') if following.follow_time else 'N/A',
            'follow_count': follow_count,  # Add follow_count to each following object
            'user_fuel_balance': rewards['listener']['fuel'],
            'user_gas_balance': rewards['listener']['gas'],
            'user_mccc_balance': rewards['listener']['mccc'],
            'artist_fuel_balance': rewards['creator']['fuel'],
            'artist_gas_balance': rewards['creator']['gas'],
            'artist_mccc_balance': rewards['creator']['mccc'],
            'musicchain_fuel_balance': rewards['musicchain']['fuel'],
            'musicchain_gas_balance': rewards['musicchain']['gas'],
            'musicchain_mccc_balance': rewards['musicchain']['mccc'],
        }
        for following in followings_data
    ]

    # Render the template with formatted followings and follow count
    return render_template(
        'user_track_followings.html',
        title=title,
        track=track,
        followings=formatted_followings,
        follow_count=follow_count,
        rewards=rewards
    )

@app.route('/user/<username>/track/user_track_likenings/<int:track_id>', methods=['GET'])
@login_required
def user_track_likenings(username, track_id):
    title = f"📼 Likenings For {username}'s Track {track_id} By Others 📼"

    user = User.query.filter_by(username=username).first_or_404()
    track = Track.query.filter_by(id=track_id, user_id=user.id).first_or_404()

    # Reward rates per second
    mccc_per_tia_listener = 0.00023
    mccc_per_tia_creator = 0.00016
    mccc_per_tia_chain = 0.000076

    fuel_per_tia_listener = -0.00850
    fuel_per_tia_creator = 0.00620
    fuel_per_tia_chain = 0.00125

    gas_per_tia_listener = 0.00120
    gas_per_tia_creator = -0.00280
    gas_per_tia_chain = 0.00125

    # Fetch likenings from UserLike
    likenings_data = (
        db.session.query(
            User.username.label('liker_username'),
            Track.id.label('track_id'),
            Track.title.label('track_title'),
            Track.artistname.label('artistname'),
            Track.like_count.label('track_total_likes'),
            UserLike.timestamp.label('like_time'),
            Track.genre.label('track_genre')
        )
        .join(UserLike, Track.id == UserLike.track_id)
        .join(User, User.id == UserLike.user_id)
        .filter(UserLike.track_id == track_id)
        .filter(UserLike.user_id != user.id)
        .order_by(UserLike.timestamp.desc())
        .all()
    )

    like_count = len(likenings_data)

    rewards = {
        'listener': {
            'mccc': round(like_count * mccc_per_tia_listener, 10),
            'fuel': round(like_count * fuel_per_tia_listener, 10),
            'gas': round(like_count * gas_per_tia_listener, 10),
        },
        'creator': {
            'mccc': round(like_count * mccc_per_tia_creator, 10),
            'fuel': round(like_count * fuel_per_tia_creator, 10),
            'gas': round(like_count * gas_per_tia_creator, 10),
        },
        'musicchain': {
            'mccc': round(like_count * mccc_per_tia_chain, 10),
            'fuel': round(like_count * fuel_per_tia_chain, 10),
            'gas': round(like_count * gas_per_tia_chain, 10),
        }
    }

    if not likenings_data:
        return render_template('user_track_likenings.html', title=title, track=track, likenings_tracks=[])

    formatted_likenings_tracks = [
        {
            'liker_username': data.liker_username,
            'track_id': data.track_id,
            'track_title': data.track_title,
            'artistname': data.artistname,
            'track_total_likes': data.track_total_likes,
            'like_time': data.like_time.strftime('%Y-%m-%d %H:%M:%S') if data.like_time else 'N/A',
            'track_genre': data.track_genre,
            'user_fuel_balance': rewards['listener']['fuel'],
            'user_gas_balance': rewards['listener']['gas'],
            'user_mccc_balance': rewards['listener']['mccc'],
            'artist_fuel_balance': rewards['creator']['fuel'],
            'artist_gas_balance': rewards['creator']['gas'],
            'artist_mccc_balance': rewards['creator']['mccc'],
            'musicchain_fuel_balance': rewards['musicchain']['fuel'],
            'musicchain_gas_balance': rewards['musicchain']['gas'],
            'musicchain_mccc_balance': rewards['musicchain']['mccc'],
        }
        for data in likenings_data
    ]

    return render_template('user_track_likenings.html', title=title, track=track, likenings_tracks=formatted_likenings_tracks, rewards=rewards)

@app.route('/user/<username>/track/user_track_repostings/<int:track_id>', methods=['GET'])
@login_required
def user_track_repostings(username, track_id):
    title = f"📼 Boostings For {username}'s Track {track_id} By Others 📼"

    # Get the user and track
    user = User.query.filter_by(username=username).first_or_404()
    track = Track.query.filter_by(id=track_id, user_id=user.id).first_or_404()

    # Reward rates per second
    mccc_per_tia_listener = 0.00023
    mccc_per_tia_creator = 0.00016
    mccc_per_tia_chain = 0.000076

    fuel_per_tia_listener = -0.00350
    fuel_per_tia_creator = 0.00120
    fuel_per_tia_chain = 0.00125

    gas_per_tia_listener = -0.00380
    gas_per_tia_creator = 0.00220
    gas_per_tia_chain = 0.00125

    repostings_data = (
        db.session.query(
            User.username.label('reposter_username'),
            Track.id.label('track_id'),
            Track.title.label('track_title'),
            Track.artistname.label('artistname'),
            Track.genre.label('track_genre'),
            UserRepost.timestamp.label('timestamp'),
            Track.repost_count.label('repost_count')  # Get repost count from Track
        )
        .join(UserRepost, Track.id == UserRepost.track_id)
        .join(User, User.id == UserRepost.user_id)
        .filter(UserRepost.track_id == track_id)
        .all()
    )

    repost_count = len(repostings_data)

    rewards = {
        'listener': {
            'mccc': round(repost_count * mccc_per_tia_listener, 10),
            'fuel': round(repost_count * fuel_per_tia_listener, 10),
            'gas': round(repost_count * gas_per_tia_listener, 10),
        },
        'creator': {
            'mccc': round(repost_count * mccc_per_tia_creator, 10),
            'fuel': round(repost_count * fuel_per_tia_creator, 10),
            'gas': round(repost_count * gas_per_tia_creator, 10),
        },
        'musicchain': {
            'mccc': round(repost_count * mccc_per_tia_chain, 10),
            'fuel': round(repost_count * fuel_per_tia_chain, 10),
            'gas': round(repost_count * gas_per_tia_chain, 10),
        }
    }

    # Format the data for rendering
    formatted_repostings_tracks = [
        {
            'reposter_username': data.reposter_username,
            'track_id': data.track_id,
            'track_title': data.track_title,
            'artistname': data.artistname,
            'track_genre': data.track_genre,
            'repost_count': data.repost_count,  # Total reposts for the track
            'repost_time': data.timestamp.strftime('%Y-%m-%d %H:%M:%S') if data.timestamp else 'N/A',
            'user_fuel_balance': rewards['listener']['fuel'],
            'user_gas_balance': rewards['listener']['gas'],
            'user_mccc_balance': rewards['listener']['mccc'],
            'artist_fuel_balance': rewards['creator']['fuel'],
            'artist_gas_balance': rewards['creator']['gas'],
            'artist_mccc_balance': rewards['creator']['mccc'],
            'musicchain_fuel_balance': rewards['musicchain']['fuel'],
            'musicchain_gas_balance': rewards['musicchain']['gas'],
            'musicchain_mccc_balance': rewards['musicchain']['mccc'],
        }
        for data in repostings_data
    ]

    return render_template(
        'user_track_repostings.html',
        title=title,
        track=track,
        repostings_tracks=formatted_repostings_tracks,
        rewards=rewards
    )

@app.route('/user/<username>/track/user_track_downloadings/<int:track_id>', methods=['GET'])
@login_required
def user_track_downloadings(username, track_id):
    title = f"📼 Downloadings For {username}'s Track {track_id} By Others 📼"

    # Fetch user and track
    user = User.query.filter_by(username=username).first_or_404()
    track = Track.query.filter_by(id=track_id, user_id=user.id).first_or_404()

    # Reward rates per second
    mccc_per_tia_listener = -0.33277
    mccc_per_tia_creator = +0.33316
    mccc_per_tia_chain = 0.076

    fuel_per_tia_listener = -0.00350
    fuel_per_tia_creator = 0.00120
    fuel_per_tia_chain = 0.00125

    gas_per_tia_listener = 0.00120
    gas_per_tia_creator = -0.00280
    gas_per_tia_chain = 0.00125

    # Query for download data
    downloadings_data = (
        db.session.query(
            User.username.label('downloader_username'),
            Track.id.label('track_id'),
            Track.title.label('track_title'),
            Track.genre.label('track_genre'),
            Track.artistname.label('artistname'),
            Track.downloads_count.label('track_total_downloads'),
            Downloadings.timestamp.label('download_time'),
        )
        .join(Downloadings, Track.id == Downloadings.track_id)
        .join(User, User.id == Downloadings.user_id)
        .filter(Downloadings.track_id == track_id)
        .filter(Downloadings.user_id != user.id)  # Exclude the track owner
        .all()
    )

    download_count = len(downloadings_data)

    rewards = {
        'listener': {
            'mccc': round(download_count * mccc_per_tia_listener, 10),
            'fuel': round(download_count * fuel_per_tia_listener, 10),
            'gas': round(download_count * gas_per_tia_listener, 10),
        },
        'creator': {
            'mccc': round(download_count * mccc_per_tia_creator, 10),
            'fuel': round(download_count * fuel_per_tia_creator, 10),
            'gas': round(download_count * gas_per_tia_creator, 10),
        },
        'musicchain': {
            'mccc': round(download_count * mccc_per_tia_chain, 10),
            'fuel': round(download_count * fuel_per_tia_chain, 10),
            'gas': round(download_count * gas_per_tia_chain, 10),
        }
    }

    # Format the downloadings data
    formatted_downloadings_tracks = [
        {
            'downloader_username': data.downloader_username,
            'track_id': data.track_id,
            'track_title': data.track_title,
            'track_genre': data.track_genre,
            'artistname': data.artistname,
            'track_total_downloads': data.track_total_downloads,
            'download_time': data.download_time.strftime('%Y-%m-%d %H:%M:%S') if data.download_time else 'N/A',
            'user_fuel_balance': rewards['listener']['fuel'],
            'user_gas_balance': rewards['listener']['gas'],
            'user_mccc_balance': rewards['listener']['mccc'],
            'artist_fuel_balance': rewards['creator']['fuel'],
            'artist_gas_balance': rewards['creator']['gas'],
            'artist_mccc_balance': rewards['creator']['mccc'],
            'musicchain_fuel_balance': rewards['musicchain']['fuel'],
            'musicchain_gas_balance': rewards['musicchain']['gas'],
            'musicchain_mccc_balance': rewards['musicchain']['mccc'],
        }
        for data in downloadings_data
    ]

    # Return the template with the data
    return render_template('user_track_downloadings.html', title=title, track=track, downloadings_tracks=formatted_downloadings_tracks, rewards=rewards)

@app.route('/user/<username>/track/user_track_commentings/<int:track_id>', methods=['GET'])
@login_required
def user_track_commentings(username, track_id):
    title = f"📼 Commentings For {username}'s Track {track_id} By Others 📼"

    # Retrieve user and track
    user = User.query.filter_by(username=username).first_or_404()
    track = Track.query.filter_by(id=track_id, user_id=user.id).first_or_404()

    # Reward rates per second
    mccc_per_tia_listener = 0.00023
    mccc_per_tia_creator = 0.00016
    mccc_per_tia_chain = 0.000076

    fuel_per_tia_listener = -0.00100
    fuel_per_tia_creator = 0.00370
    fuel_per_tia_chain = 0.00125

    gas_per_tia_listener = -0.00130 
    gas_per_tia_creator = -0.00280
    gas_per_tia_chain = 0.00125

    # Fetch commentings data
    commentings_data = (
        db.session.query(
            User.username.label('commenter_username'),
            Track.id.label('track_id'),
            Track.trackname.label('track_title'),
            Track.genre.label('track_genre'),
            Track.artistname.label('artistname'),
            Track.comment_count.label('comment_count'),
            UserComments.text.label('comment'),  # Corrected: Use text instead of comment
            UserComments.timestamp.label('comment_time'),
        )
        .join(UserComments, Track.id == UserComments.track_id)
        .join(User, User.id == UserComments.user_id)
        .filter(UserComments.track_id == track_id)
        .filter(UserComments.user_id != user.id)
        .all()
    )

    comment_count = len(commentings_data)

    rewards = {
        'listener': {
            'mccc': round(comment_count * mccc_per_tia_listener, 10),
            'fuel': round(comment_count * fuel_per_tia_listener, 10),
            'gas': round(comment_count * gas_per_tia_listener, 10),
        },
        'creator': {
            'mccc': round(comment_count * mccc_per_tia_creator, 10),
            'fuel': round(comment_count * fuel_per_tia_creator, 10),
            'gas': round(comment_count * gas_per_tia_creator, 10),
        },
        'musicchain': {
            'mccc': round(comment_count * mccc_per_tia_chain, 10),
            'fuel': round(comment_count * fuel_per_tia_chain, 10),
            'gas': round(comment_count * gas_per_tia_chain, 10),
        }
    }

    # Format the commentings data for display
    formatted_commentings_tracks = [
        {
            'commenter_username': data.commenter_username,
            'track_id': data.track_id,
            'track_title': data.track_title,
            'track_genre': data.track_genre,
            'artistname': data.artistname,
            'comments_count': data.comment_count,
            'comment': data.comment,
            'comment_time': data.comment_time.strftime('%Y-%m-%d %H:%M:%S') if data.comment_time else 'N/A',
            'user_fuel_balance': rewards['listener']['fuel'],
            'user_gas_balance': rewards['listener']['gas'],
            'user_mccc_balance': rewards['listener']['mccc'],
            'artist_fuel_balance': rewards['creator']['fuel'],
            'artist_gas_balance': rewards['creator']['gas'],
            'artist_mccc_balance': rewards['creator']['mccc'],
            'musicchain_fuel_balance': rewards['musicchain']['fuel'],
            'musicchain_gas_balance': rewards['musicchain']['gas'],
            'musicchain_mccc_balance': rewards['musicchain']['mccc'],
        }
        for data in commentings_data
    ]

    # Return the rendered template with the data
    return render_template('user_track_commentings.html', title=title, track=track, commentings_tracks=formatted_commentings_tracks, rewards=rewards)

@app.route('/track/<int:track_id>/<track_title>')
@login_required
def track(track_id, track_title):
    from sqlalchemy import func

    user = current_user
    user_status = session.get('user_status', 'guest')

    MCCC_PER_SEC_LISTENER = 0.0000003521316
    MCCC_PER_SEC_CREATOR = 0.00000000361
    MCCC_PER_SEC_CHAIN = 0.00000000301


    # Retrieve the track by ID
    track = Track.query.get_or_404(track_id)
    # Initial query with full User object
    query = db.session.query(Track, User).join(User, Track.user_id == User.id)

    # Decode and verify the track title
    decoded_title = unquote_plus(track_title)
    if track.title != decoded_title:
        correct_title = quote_plus(track.title)
        return redirect(url_for('track', track_id=track.id, track_title=correct_title))

    # Encode title for URL
    track.encoded_title = quote_plus(track.title)

    # Get all track data
    all_tracks_data = get_all_tracks_data()

    # Query and process the specific track
    track_list = Track.query.filter_by(id=track.id).all()

    liked_track_ids = {
        tid for (tid,) in db.session.query(UserLike.track_id)
        .filter_by(user_id=user.id).all()
    }

    reposted_track_ids = {
        tid for (tid,) in db.session.query(UserRepost.track_id)
        .filter_by(user_id=user.id).all()
    }

    followed_track_ids = {
        tid for (tid,) in db.session.query(TrackFollower.track_id)
        .filter_by(follower_id=user.id).all()
    }

    downloaded_track_ids = {
        tid for (tid,) in db.session.query(Downloadings.track_id)
        .filter_by(user_id=user.id).all()
    }

    commented_track_ids = {
        tid for (tid,) in db.session.query(Commentings.track_id)
        .filter_by(user_id=user.id).all()
    }

    favourited_track_ids = {
        tid for (tid,) in db.session.query(UserFavourite.track_id)
        .filter_by(user_id=user.id).all()
    }

    processed_tracks_data = []

    for t in track_list:
        playtime = t.playtime or 0

        # Calculate McCC for listener, creator, and chain
        playtime = track.playtime or 0

        listener_mccc = round(playtime * MCCC_PER_SEC_LISTENER, 10)
        creator_mccc = round(playtime * MCCC_PER_SEC_CREATOR, 10)
        chain_mccc = round(playtime * MCCC_PER_SEC_CHAIN, 10)
        likes_mccc = (track.like_count or 0) * 0.000466
        boosts_mccc = (track.repost_count or 0) * 0.000466
        followers_mccc = (track.track_followers_count or 0) * 0.02477
        downloads_mccc = (track.downloads_count or 0) * 0.33277
        comments_mccc = (track.comment_count or 0) * 0.000466
        total_mccc = round(listener_mccc + creator_mccc + chain_mccc + likes_mccc + boosts_mccc + followers_mccc + downloads_mccc + comments_mccc, 10)

        # Determine user actions for this track
        actions = []
        action_sets = {
            'liked': liked_track_ids,
            'reposted': reposted_track_ids,
            'followed': followed_track_ids,
            'downloaded': downloaded_track_ids,
            'commented': commented_track_ids,
            'is_favourited': favourited_track_ids,
        }

        actions = [action for action, id_set in action_sets.items() if track.id in id_set]

        processed_tracks_data.append({
            'id': t.id,
            'title': t.title,
            'artistname': t.artistname,
            'username': t.user.username,
            'encoded_title': quote_plus(t.title),
            'genre': t.genre,
            'uploaded_at': t.uploaded_at,
            'audio_filename': t.audio_filename,
            'track_image_filename': t.track_image_filename,
            'background_image_filename': t.background_image_filename,
            'video_filename': t.video_filename,
            'listenings': t.listenings,
            'playtime': playtime,
            'like_count': t.like_count,
            'repost_count': t.repost_count,
            'track_followers_count': t.track_followers_count,
            'downloads_count': t.downloads_count,
            'description': t.description,
            'type': t.type,
            'listener_mccc': listener_mccc,
            'creator_mccc': creator_mccc,
            'chain_mccc': chain_mccc,
            'followers_mccc': followers_mccc,
            'downloads_mccc': downloads_mccc,
            'total_mccc': total_mccc,
            'available_owner_gas': getattr(t.user, 'gas_balance', 0) or 0,
            'actions': actions,
            'is_favourited': track.id in favourited_track_ids,
        })

    # Get comment counts
    try:
        comment_counts = dict(
            db.session.query(UserComments.track_id, func.count()).group_by(UserComments.track_id).all()
        )
    except Exception as e:
        logger.error(f"Error retrieving comment counts: {e}")
        comment_counts = {}

    # Get followed users
    try:
        followed_users = {
            follow.followed_id for follow in TrackFollower.query.filter_by(follower_id=current_user.id).all()
        }
    except Exception as e:
        logger.error(f"Error retrieving followed users: {e}")
        followed_users = set()

    # Enrich track data
    enriched_tracks_data = enrich_track_data(processed_tracks_data, followed_users)

    # Add comment count
    for t in enriched_tracks_data:
        t['comment_count'] = comment_counts.get(t['id'], 0)

    # Single track enriched
    enriched_track = enriched_tracks_data[0] if enriched_tracks_data else None

    return render_template(
        'track.html',
        track=enriched_track,
        title=track.title,
        user=current_user,
        user_status=session.get('user_status'),
        tracks_data=enriched_tracks_data,
    )

@app.route('/tracks/<track_genre>/<int:track_id>')
@login_required
def tracks_by_genre(track_genre, track_id):
    from sqlalchemy import func

    user = current_user
    user_status = session.get('user_status', 'guest')

    MCCC_PER_SEC_LISTENER = 0.0000003521316
    MCCC_PER_SEC_CREATOR = 0.00000000361
    MCCC_PER_SEC_CHAIN = 0.00000000301

    track = Track.query.get_or_404(track_id)
    # Initial query with full User object
    query = db.session.query(Track, User).join(User, Track.user_id == User.id)

    # Decode genre from URL and normalize it
    decoded_genre = unquote(track_genre).replace('+', ' ')
    base_genre = decoded_genre.split()[0]

    # Get query parameters
    sort_order = request.args.get('sort_order', 'newest')
    track_type = request.args.get('track_type')
    has_video = request.args.get('has_video')
    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')

    # Build base query
    query = Track.query.filter(Track.genre.ilike(f"%{base_genre}%"))

    # Filtering by type
    if track_type == 'song':
        query = query.filter(Track.type == 'song')
    elif track_type == 'mix':
        query = query.filter(Track.type == 'mix')

    # Filtering by video presence
    if has_video == 'video':
        query = query.filter(Track.video_filename.isnot(None))
    elif has_video == 'novideo':
        query = query.filter(Track.video_filename.is_(None))

    # Search filters
    if search_query:
        try:
            if filter_by == 'username':
                query = query.join(User).filter(User.username.ilike(f"%{search_query}%"))
            elif filter_by == 'genre':
                query = query.filter(Track.genre.ilike(f"%{search_query}%"))
            elif filter_by == 'trackname':
                query = query.filter(Track.trackname.ilike(f"%{search_query}%"))
            elif filter_by == 'created_at':
                search_date = datetime.strptime(search_query, '%Y-%m-%d')
                query = query.filter(Track.uploaded_at >= search_date)
            elif filter_by == 'user_id' and search_query.isdigit():
                query = query.filter(Track.user_id == int(search_query))
        except ValueError as e:
            logger.error(f"Search filter error: {e}")

    # Sorting
    if sort_order == 'oldest':
        query = query.order_by(Track.uploaded_at.asc())
    else:
        query = query.order_by(Track.uploaded_at.desc())

    # Pagination
    page = request.args.get('page', 1, type=int)
    per_page = 13
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    tracks = pagination.items
    total_pages = pagination.pages

    # Get comment counts
    try:
        comment_counts = dict(
            db.session.query(UserComments.track_id, func.count())
            .group_by(UserComments.track_id)
            .all()
        )
    except Exception as e:
        logger.error(f"Comment count retrieval error: {e}")
        comment_counts = {}

    # Get followed users
    try:
        followed_users = {
            follow.followed_id for follow in TrackFollower.query.filter_by(follower_id=current_user.id).all()
        }
    except Exception as e:
        logger.error(f"Followed users retrieval error: {e}")
        followed_users = set()

    # Fetch user actions for comparison later
    liked_track_ids = {
        tid for (tid,) in db.session.query(UserLike.track_id)
        .filter_by(user_id=user.id).all()
    }

    reposted_track_ids = {
        tid for (tid,) in db.session.query(UserRepost.track_id)
        .filter_by(user_id=user.id).all()
    }

    followed_track_ids = {
        tid for (tid,) in db.session.query(TrackFollower.track_id)
        .filter_by(follower_id=user.id).all()
    }

    downloaded_track_ids = {
        tid for (tid,) in db.session.query(Downloadings.track_id)
        .filter_by(user_id=user.id).all()
    }

    commented_track_ids = {
        tid for (tid,) in db.session.query(Commentings.track_id)
        .filter_by(user_id=user.id).all()
    }

    favourited_track_ids = {
        tid for (tid,) in db.session.query(UserFavourite.track_id)
        .filter_by(user_id=user.id).all()
    }

    # Process and enrich paginated tracks
    processed_tracks_data = []
    for t in tracks:
        playtime = t.playtime or 0

        listener_mccc = round(playtime * MCCC_PER_SEC_LISTENER, 10)
        creator_mccc = round(playtime * MCCC_PER_SEC_CREATOR, 10)
        chain_mccc = round(playtime * MCCC_PER_SEC_CHAIN, 10)
        likes_mccc = (t.like_count or 0) * 0.000466
        boosts_mccc = (t.repost_count or 0) * 0.000466
        followers_mccc = (t.track_followers_count or 0) * 0.02477
        downloads_mccc = (t.downloads_count or 0) * 0.33277
        comments_mccc = (comment_counts.get(t.id, 0)) * 0.000466
        total_mccc = round(listener_mccc + creator_mccc + chain_mccc + likes_mccc + boosts_mccc + followers_mccc + downloads_mccc + comments_mccc, 10)
        
        # Determine user actions for this track
        actions = []
        action_sets = {
            'liked': liked_track_ids,
            'reposted': reposted_track_ids,
            'followed': followed_track_ids,
            'downloaded': downloaded_track_ids,
            'commented': commented_track_ids,
            'is_favourited': favourited_track_ids,
        }

        actions = [action for action, id_set in action_sets.items() if t.id in id_set]

        processed_tracks_data.append({
            'id': t.id,
            'title': t.title,
            'artistname': t.artistname,
            'username': t.user.username,
            'encoded_title': quote_plus(t.title),
            'genre': t.genre,
            'uploaded_at': t.uploaded_at,
            'audio_filename': t.audio_filename,
            'track_image_filename': t.track_image_filename,
            'background_image_filename': t.background_image_filename,
            'video_filename': t.video_filename,
            'listenings': t.listenings,
            'playtime': playtime,
            'like_count': t.like_count,
            'repost_count': t.repost_count,
            'track_followers_count': t.track_followers_count,
            'downloads_count': t.downloads_count,
            'description': t.description,
            'type': t.type,
            'listener_mccc': listener_mccc,
            'creator_mccc': creator_mccc,
            'chain_mccc': chain_mccc,
            'followers_mccc': followers_mccc,
            'downloads_mccc': downloads_mccc,
            'total_mccc': total_mccc,
            'available_owner_gas': getattr(t.user, 'gas_balance', 0) or 0,
            'actions': actions,
            'is_favourited': track.id in favourited_track_ids,
        })

    enriched_tracks_data = enrich_track_data(processed_tracks_data, followed_users)

    # Add comment count and defaults
    for t in enriched_tracks_data:
        tid = t['id']
        t['comment_count'] = comment_counts.get(tid, 0)
        t['waveform_image_filename'] = t.get('waveform_image_filename', 'default_waveform.png')
        t['video_url'] = t.get('video_url')
        t['encoded_title'] = quote_plus(t['title'])

    return render_template(
        'tracks.html',
        tracks=tracks,
        track=track,
        track_id=track_id,
        tracks_data=enriched_tracks_data,
        title=decoded_genre,
        user=current_user,
        user_status=session.get('user_status'),
        page=page,
        pagination=pagination,
        total_pages=total_pages,
        search_query=search_query,
        filter_by=filter_by,
        track_type=track_type,
        has_video=has_video,
    )

ALLOWED_TRACK_EXTENSIONS = {'mp3', 'wav'}

from flask_wtf import FlaskForm
from wtforms import FileField, SubmitField
from wtforms.validators import DataRequired

class ProfilePictureForm(FlaskForm):
    profile_picture = FileField('Profile Picture', validators=[DataRequired()])
    submit = SubmitField('Upload')

import time


from flask_login import current_user

@app.route("/upload_profile_picture", methods=['POST'])
@login_required
def upload_profile_picture():
    if 'profile_picture' not in request.files:
        return jsonify({'success': False, 'message': 'No file part'}), 400  # Bad request

    file = request.files['profile_picture']
    if file.filename == '':
        return jsonify({'success': False, 'message': 'No selected file'}), 400  # Bad request

    if file:
        filename = secure_filename(file.filename)
        unique_filename = f"{current_user.username}_{int(time.time())}_{filename}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)

        try:
            # Save the file to the designated upload folder
            file.save(filepath)
            app.logger.info(f"File saved to: {filepath}")

            # Reload current_user from the database to ensure it's attached to the session
            user = User.query.get(current_user.id)  # Load the user instance from the database

            # Update the user's profile picture path
            user.profile_picture_path = unique_filename
            app.logger.info(f"Current user: {user.username}, Profile picture path before commit: {user.profile_picture_path}")

            # Commit changes to the database
            db.session.commit()  # Commit changes

            # Optionally, reload the user to make sure the latest data is reflected
            db.session.refresh(user)
            app.logger.info(f"Profile picture path after commit: {user.profile_picture_path}")
            return jsonify({'success': True, 'message': 'Profile picture uploaded successfully!', 'profile_picture_path': user.profile_picture_path}), 200

        except Exception as e:
            # Rollback the session on error
            db.session.rollback()
            app.logger.error(f"Error during file upload or database commit: {str(e)}")  # Log the specific error
            return jsonify({'success': False, 'message': f'An error occurred while uploading the profile picture: {str(e)}'}), 500  # Internal Server Error

    return jsonify({'success': False, 'message': 'Unknown error occurred.'}), 500  # Fallback response

@app.route("/upload_background_picture", methods=['POST'])
@login_required
def upload_background_picture():
    if 'background_picture' not in request.files:
        return jsonify({'success': False, 'message': 'No file part'}), 400  # Bad request

    file = request.files['background_picture']
    if file.filename == '':
        return jsonify({'success': False, 'message': 'No selected file'}), 400  # Bad request

    if file:
        # Secure the filename and create a unique filename
        filename = secure_filename(file.filename)
        unique_filename = f"{current_user.username}_{int(time.time())}_{filename}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)

        try:
            # Save the file to the designated upload folder
            file.save(filepath)
            app.logger.info(f"File saved to: {filepath}")

            # Reload current_user from the database to ensure it's attached to the session
            user = User.query.get(current_user.id)  # Load the user instance from the database

            # Update the user's background picture path
            user.background_picture_path = unique_filename
            app.logger.info(f"Current user: {user.username}, Background picture path before commit: {user.background_picture_path}")

            # Commit changes to the database
            db.session.commit()  # Commit changes

            # Optionally, reload the user to make sure the latest data is reflected
            db.session.refresh(user)
            app.logger.info(f"Background picture path after commit: {user.background_picture_path}")

            return jsonify({'success': True, 'message': 'Background picture uploaded successfully!', 'background_picture_path': user.background_picture_path}), 200

        except Exception as e:
            # Rollback the session on error
            db.session.rollback()
            app.logger.error(f"Error during file upload or database commit: {str(e)}")  # Log the specific error
            return jsonify({'success': False, 'message': f'An error occurred while uploading the background picture: {str(e)}'}), 500  # Internal Server Error

    return jsonify({'success': False, 'message': 'Unknown error occurred.'}), 500  # Fallback response

@app.route("/biography", methods=['GET', 'POST'])
@login_required
def biography():
    title = "MusicChain - Biography"
    success_message = "Biography and external links updated successfully!"  # Default success message
    error_message = None  # Initialize error_message variable

    if request.method == 'POST':
        try:
            # Get form data
            biography = request.form.get('biography')
            website = request.form.get('website')
            soundcloud = request.form.get('soundcloud')
            youtube = request.form.get('youtube')
            spotify = request.form.get('spotify')
            apple_music = request.form.get('apple_music')
            bandcamp = request.form.get('bandcamp')
            vimeo = request.form.get('vimeo')
            instagram = request.form.get('instagram')
            twitter = request.form.get('twitter')
            facebook = request.form.get('facebook')
            mixcloud = request.form.get('mixcloud')
            tiktok = request.form.get('tiktok')
            other_link = request.form.get('other_link')

            # Log form data for debugging
            app.logger.info(f"Form data received: {request.form}")

            # Reload current_user from the database to ensure it's attached to the session
            user = User.query.get(current_user.id)  # Load the user instance from the database

            # Update the user's data
            user.biography = biography
            user.website = website
            user.soundcloud = soundcloud
            user.youtube = youtube
            user.spotify = spotify
            user.apple_music = apple_music
            user.bandcamp = bandcamp
            user.vimeo = vimeo
            user.instagram = instagram
            user.twitter = twitter
            user.facebook = facebook
            user.mixcloud = mixcloud
            user.tiktok = tiktok
            user.other_link = other_link

            # Commit changes to the database
            db.session.commit()

            # Check if the request is JSON (e.g., from AJAX) and return appropriate response
            if request.is_json:
                return jsonify({'success': True, 'message': success_message}), 200

        except Exception as e:
            # Rollback in case of error
            db.session.rollback()
            app.logger.error(f"Error updating biography and links: {e}")
            error_message = 'An error occurred while updating the biography and links.'

    # Render the form on GET request, passing the success or error message
    return render_template('biography.html', title=title, user=current_user, success_message=success_message, error_message=error_message)

@app.route("/profile_information", methods=['GET', 'POST'])
@login_required
def profile_information():
    title = "MusicChain - Profile-Information"
    if request.method == 'POST':
        try:
            # Log entire form data
            app.logger.info(f"Full form data received: {request.form}")  

            # Retrieve form values
            country = request.form.get('country')
            town = request.form.get('town')
            name = request.form.get('name')
            label = request.form.get('label')
            role_in_music_industry = request.form.getlist('role_in_music_industry')

            # Debugging: Log the received name
            app.logger.info(f"Extracted name from form: {name}")

            user = User.query.get(current_user.id)

            # Assign values
            user.country = country
            user.town = town
            user.name = name  
            user.label = label
            user.role_in_music_industry = role_in_music_industry

            # Debugging: Log before commit
            app.logger.info(f"Before commit - Name: {user.name}, Label: {user.label}")

            db.session.add(user)  # Ensure it's added to session
            db.session.commit()

            flash("Profile updated successfully!", "success")
            return redirect(url_for('profile_information'))  

        except Exception as e:
            db.session.rollback()
            app.logger.error(f"Error updating profile: {e}", exc_info=True)
            flash("Error updating profile", "danger")
            return redirect(url_for('profile_information'))

    return render_template('profile_information.html', user=current_user, title=title)

@app.context_processor
def inject_user():
    return dict(user=current_user)

def get_all_tracks_data():
    tracks = Track.query.all()  # Fetch all tracks from the database
    
    tracks_data = []  # Initialize a list to hold track data
    
    for track in tracks:
        # Print the waveform image filename for debugging
        print(track.waveform_image_filename)
        
        # Build the file path dynamically
        file_path = f"static/tracks_data/{track.audio_filename}"
        video_path = f"static/tracks_data/{track.video_filename}" if track.video_filename else None

        # Construct a dictionary for each track's data
        track_data = {
            'id': track.id,
            'title': track.title,
            'artistname': track.artistname,
            'trackname': track.trackname,
            'file_path': file_path,
            'audio_filename': track.audio_filename,
            'video_path': video_path,
            'video_filename': track.video_filename,
            'waveform_image_filename': track.waveform_image_filename,
            'genre': track.genre,
            'listenings': track.listenings,
            'comments': track.comments,
            'playtime': track.playtime,
            'description': track.description,
            'downloads_count': track.downloads_count,
            'track_image_filename': track.track_image_filename,
            'like_count': track.like_count,
            'repost_count': track.repost_count, 
            'track_followers_count': track.track_followers_count,
            'listened_by': track.listened_by,
            'uploaded_at': track.uploaded_at,
        }
        
        # Append the track data to the list
        tracks_data.append(track_data)

    # Return the list of all track data
    return tracks_data

def calculate_downloads_for_track(track_id):
    return Download.query.filter_by(track_id=track_id).count()

def get_downloads_for_track(track_id):
    return Download.query.with_entities(Download.username, Download.count).filter_by(track_id=track_id).all()

@app.route('/user/<username>/specifictracks', methods=['GET'])
@login_required
def specifictracks(username):
    user = User.query.filter_by(username=username).first_or_404()
    tracks_data = Track.query.filter_by(user_id=user.id).all()
    title = f"{user.username}'s Specific Tracks"
    return render_template('specifictracks.html', title=title, tracks_data=tracks_data, user=user)

def calculate_downloads_for_track(track_id):
    return Download.query.filter_by(track_id=track_id).count()

def get_downloads_for_track(track_id):
    return Download.query.with_entities(Download.username, Download.count).filter_by(track_id=track_id).all()

logger = logging.getLogger(__name__)

from datetime import datetime

@app.route('/library', methods=['GET', 'POST'])
@login_required
def library():
    title = "MusicChain - Library"
    user = current_user
    user_status = session.get('user_status', 'guest')

    # Filters from query parameters
    track_type = request.args.get('track_type')
    has_video = request.args.get('has_video')
    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')

    # Pagination
    page = request.args.get('page', 1, type=int)
    per_page = 13

    # Initial query with full User object
    query = db.session.query(Track, User).join(User, Track.user_id == User.id)

    # Track type filter
    if track_type == 'song':
        query = query.filter(Track.type == 'song')
    elif track_type == 'mix':
        query = query.filter(Track.type == 'mix')

    # Video filter
    if has_video == 'video':
        query = query.filter(Track.video_filename.isnot(None))
    elif has_video == 'novideo':
        query = query.filter(Track.video_filename.is_(None))

    # Search filter
    if search_query:
        try:
            if filter_by == 'username':
                query = query.filter(User.username.ilike(f"%{search_query}%"))
            elif filter_by == 'genre':
                query = query.filter(Track.genre.ilike(f"%{search_query}%"))
            elif filter_by == 'trackname':
                query = query.filter(Track.trackname.ilike(f"%{search_query}%"))
            elif filter_by == 'created_at':
                search_date = datetime.strptime(search_query, '%Y-%m-%d')
                query = query.filter(Track.uploaded_at >= search_date)
            elif filter_by == 'user_id' and search_query.isdigit():
                query = query.filter(Track.user_id == int(search_query))
        except ValueError as e:
            logger.error(f"Filtering error: {e}")

    # Pagination and sorting
    total_tracks = query.count()
    total_pages = ceil(total_tracks / per_page)
    tracks_data = query.order_by(Track.uploaded_at.desc())\
        .offset((page - 1) * per_page).limit(per_page).all()

    liked_track_ids = {
        tid for (tid,) in db.session.query(UserLike.track_id)
        .filter_by(user_id=user.id).all()
    }

    reposted_track_ids = {
        tid for (tid,) in db.session.query(UserRepost.track_id)
        .filter_by(user_id=user.id).all()
    }

    followed_track_ids = {
        tid for (tid,) in db.session.query(TrackFollower.track_id)
        .filter_by(follower_id=user.id).all()
    }

    downloaded_track_ids = {
        tid for (tid,) in db.session.query(Downloadings.track_id)
        .filter_by(user_id=user.id).all()
    }

    commented_track_ids = {
        tid for (tid,) in db.session.query(Commentings.track_id)
        .filter_by(user_id=user.id).all()
    }

    favourited_track_ids = {
        tid for (tid,) in db.session.query(UserFavourite.track_id)
        .filter_by(user_id=user.id).all()
    }

    # Constants for MCCC calculations
    MCCC_PER_SEC_LISTENER = 0.0000003521316
    MCCC_PER_SEC_CREATOR = 0.00000000361
    MCCC_PER_SEC_CHAIN = 0.00000000301

    processed_tracks_data = []
    total_mccc_listener = total_mccc_creator = total_mccc_chain = total_mccc_combined = 0.0

    for track, owner in tracks_data:
        playtime = track.playtime or 0

        listener_mccc = round(playtime * MCCC_PER_SEC_LISTENER, 10)
        creator_mccc = round(playtime * MCCC_PER_SEC_CREATOR, 10)
        chain_mccc = round(playtime * MCCC_PER_SEC_CHAIN, 10)
        likes_mccc = (track.like_count or 0) * 0.00023
        boosts_mccc = (track.repost_count or 0) * 0.00023
        followers_mccc = (track.track_followers_count or 0) * 0.02477
        downloads_mccc = (track.downloads_count or 0) * 0.33277
        comments_mccc = (track.comment_count or 0) * 0.00023
        total_mccc = round(listener_mccc + creator_mccc + chain_mccc + likes_mccc + boosts_mccc + followers_mccc + downloads_mccc + comments_mccc, 10)


        # Determine user actions for this track
        actions = []
        action_sets = {
            'liked': liked_track_ids,
            'reposted': reposted_track_ids,
            'followed': followed_track_ids,
            'downloaded': downloaded_track_ids,
            'commented': commented_track_ids,
            'is_favourited': favourited_track_ids,
        }

        actions = [action for action, id_set in action_sets.items() if track.id in id_set]

        processed_tracks_data.append({
            'id': track.id,
            'title': track.title,
            'trackname': track.trackname,
            'artistname': track.artistname,
            'username': owner.username,
            'encoded_title': quote_plus(track.title),
            'genre': track.genre,
            'uploaded_at': track.uploaded_at,
            'audio_filename': track.audio_filename,
            'track_image_filename': track.track_image_filename,
            'background_image_filename': track.background_image_filename,
            'video_filename': track.video_filename,
            'listenings': track.listenings,
            'playtime': playtime,
            'like_count': track.like_count,
            'repost_count': track.repost_count,
            'track_followers_count': track.track_followers_count,
            'downloads_count': track.downloads_count,
            'description': track.description,
            'type': track.type,
            'listener_mccc': listener_mccc,
            'creator_mccc': creator_mccc,
            'chain_mccc': chain_mccc,
            'total_mccc': total_mccc,
            'available_owner_gas': owner.gas_balance or 0,
            'actions': actions,
            'is_favourited': track.id in favourited_track_ids,
        })

        total_mccc_listener += listener_mccc
        total_mccc_creator += creator_mccc
        total_mccc_chain += chain_mccc
        total_mccc_combined += total_mccc

    library_tracks = [track for track, _ in tracks_data]

    # Comment counts
    try:
        comment_counts = dict(
            db.session.query(UserComments.track_id, func.count()).group_by(UserComments.track_id).all()
        )
    except Exception as e:
        logger.error(f"Error retrieving comment counts: {e}")
        comment_counts = {}

    # Followed track IDs
    try:
        followed_users = {
            follow.followed_id for follow in TrackFollower.query.filter_by(follower_id=user.id).all()
        }
    except Exception as e:
        logger.error(f"Error retrieving followed users: {e}")
        followed_users = set()

    enriched_tracks_data = enrich_track_data(processed_tracks_data, followed_users)

    for track in enriched_tracks_data:
        track['comment_count'] = comment_counts.get(track['id'], 0)

    # Fallback first track
    track = enriched_tracks_data[0] if enriched_tracks_data else None
    focus_track = request.args.get('focus_track')
    # Get top tracks by total_mccc
    top_tracks = sorted(enriched_tracks_data, key=lambda x: x['total_mccc'], reverse=True)[:10]

    return render_template(
        'library.html',
        title=title,
        user=user,
        user_status=user_status,
        track=track,
        tracks_data=enriched_tracks_data,
        search_query=search_query,
        filter_by=filter_by,
        track_type=track_type,
        has_video=has_video,
        page=page,
        total_pages=total_pages,
        library_tracks=library_tracks,
        total_mccc_listener=round(total_mccc_listener, 10),
        total_mccc_creator=round(total_mccc_creator, 10),
        total_mccc_chain=round(total_mccc_chain, 10),
        total_mccc_combined=round(total_mccc_combined, 10),
        focus_track=focus_track,
        top_tracks=top_tracks,
    )


@app.route('/dashboard')
def dashboard():
    title = "MusicChain - Dashboard"

    # ---- Gather Stats ----
    total_users = User.query.count()
    iron_users = User.query.filter_by(badge='Iron').count()
    bronze_users = User.query.filter_by(badge='Bronze').count()
    silver_users = User.query.filter_by(badge='Silver').count()
    gold_users = User.query.filter_by(badge='Gold').count()
    platinum_users = User.query.filter_by(badge='Platinum').count()
    emerald_users = User.query.filter_by(badge='Emerald').count()
    diamond_users = User.query.filter_by(badge='Diamond').count()
    saphir_users = User.query.filter_by(badge='Saphir').count()

    threshold = datetime.utcnow() - timedelta(minutes=5)  # active within last 5 minutes
    currently_logged_in_users = User.query.filter(User.last_seen >= threshold).count()

    # Total balances
    total_mccc_balance = db.session.query(db.func.sum(User.mccc_balance)).scalar() or 0
    total_claimed_free_mccc = total_users * 1.03

    activated_mccc_sum = db.session.query(db.func.sum(User.activated_mccc)).scalar() or 0.0
    total_mccc_done = total_mccc_balance + activated_mccc_sum

    total_itc_balance = db.session.query(db.func.sum(User.itc_balance)).scalar() or 0

    total_pinteraction_balance = db.session.query(db.func.sum(User.pinteraction_balance)).scalar() or 0
    total_tinteraction_balance = db.session.query(db.func.sum(User.tinteraction_balance)).scalar() or 0
    total_available_interaction_balance = total_pinteraction_balance + total_tinteraction_balance

    # Total interactions done
    total_pinteractions_done = PInteraction.query.count()
    total_tinteractions_done = TInteraction.query.count()
    total_interactions_done = total_pinteractions_done + total_tinteractions_done

    # Combined interaction sums
    total_pias = total_pinteraction_balance + total_pinteractions_done
    total_tias = total_tinteraction_balance + total_tinteractions_done
    total_interactions_sum = total_pias + total_tias

    # Fuel and Gas
    total_fuel_balance = db.session.query(db.func.sum(
        User.fuel_balance + User.free_fuel + User.generated_fuel + User.aactions_fuel
    )).scalar() or 0
    total_gas_balance = db.session.query(db.func.sum(
        User.gas_balance + User.free_gas + User.generated_gas + User.pactions_gas
    )).scalar() or 0

    # Activated fuel/gas from actions
    given_playtime = (
        db.session.query(db.func.sum(UserListening.playtime))
        .join(Track)
        .scalar() or 0  # Ensure fallback to 0 if None
    )

    listened_fuel = 0
    listened_fuel = round(given_playtime * -0.0000007, 10)

    received_playtime = (
        db.session.query(db.func.sum(UserListening.playtime))
        .join(Track)
        .scalar() or 0
    )

    listening_gas = 0
    listening_gas = round(received_playtime * -0.0000000131, 10)

    # Total listening playtime across all users
    total_listening_playtime = (
        db.session.query(db.func.sum(UserListening.playtime)).scalar() or 0
    )

    total_listening_gas = round(total_listening_playtime * -0.0000000131, 10)

    total_activated_fuels = db.session.query(db.func.sum(
        Track.like_count * 0.00850 + Track.repost_count * 0.00350 + Track.track_followers_count * 0.00350 +
        Track.downloads_count * 0.00350 + Track.comment_count * 0.00600 +
        PInteraction.pinteraction_count * 0.00350 + Track.playtime * 0.0000007 + listened_fuel
    )).scalar() or 0
    total_activated_gass = db.session.query(db.func.sum(
        Track.like_count * 0.00400 + Track.repost_count * 0.00160 + Track.track_followers_count * 0.00160 +
        Track.downloads_count * 0.00160 + Track.comment_count * 0.00160 +
        PInteraction.pinteraction_count * 0.00160 + Track.playtime * 0.0000000131 + listening_gas
    )).scalar() or 0

    # Track stats
    total_tracks = db.session.query(db.func.count(Track.id)).scalar() or 0
    total_tracks_playtime = db.session.query(db.func.sum(Track.playtime)).scalar() or 0
    total_tracks_listenings = db.session.query(db.func.sum(Track.listenings)).scalar() or 0
    total_tracks_likes = db.session.query(db.func.sum(Track.like_count)).scalar() or 0
    total_tracks_reposts = db.session.query(db.func.sum(Track.repost_count)).scalar() or 0
    total_tracks_track_follows = db.session.query(db.func.sum(Track.track_followers_count)).scalar() or 0
    total_tracks_downloads = db.session.query(db.func.sum(Track.downloads_count)).scalar() or 0
    total_tracks_comments = db.session.query(db.func.sum(Track.comment_count)).scalar() or 0

    # McCC generation
    MCCC_PER_SEC_LISTENER = 0.0000003521316
    MCCC_PER_SEC_CREATOR = 0.00000000361
    MCCC_PER_SEC_CHAIN = 0.00000000301

    tracks = Track.query.all()

    listener_mccc_total = 0
    creator_mccc_total = 0
    chain_mccc_total = 0
    followers_mccc_total = 0
    downloads_mccc_total = 0
    total_mccc_generated = 0

    for t in tracks:
        playtime = t.playtime or 0
        track_followers = t.track_followers_count or 0
        track_downloads = t.downloads_count or 0

        listener_mccc = round(playtime * MCCC_PER_SEC_LISTENER, 10)
        creator_mccc = round(playtime * MCCC_PER_SEC_CREATOR, 10)
        chain_mccc = round(playtime * MCCC_PER_SEC_CHAIN, 10)
        followers_mccc = round(track_followers * 0.025, 10)
        downloads_mccc = round(track_downloads * 0.333, 10)

        total_playtime_mccc = round(listener_mccc + creator_mccc + chain_mccc, 10)
        total_mccc = round(listener_mccc + creator_mccc + chain_mccc + followers_mccc + downloads_mccc, 10)

        # Accumulate totals
        listener_mccc_total += listener_mccc
        creator_mccc_total += creator_mccc
        chain_mccc_total += chain_mccc
        total_mccc_generated += total_mccc
    
    total_tracks_follow_mccc = db.session.query(db.func.sum(Track.track_followers_count) * 0.025 ).scalar() or 0
    total_tracks_download_mccc = db.session.query(db.func.sum(Track.downloads_count) * 0.333 ).scalar() or 0
    total_tracks_mccc = round(listener_mccc + creator_mccc + chain_mccc + total_tracks_follow_mccc + total_tracks_download_mccc, 10)

    return render_template(
        'dashboard.html',
        title=title,
        iron_users=iron_users,
        bronze_users=bronze_users,
        silver_users=silver_users,
        gold_users=gold_users,
        platinum_users=platinum_users,
        emerald_users=emerald_users,
        diamond_users=diamond_users,
        saphir_users=saphir_users,
        total_users=total_users,
        logged_in_users=currently_logged_in_users,
        total_mccc_balance=total_mccc_balance,
        total_mccc_done=total_mccc_done,
        total_claimed_free_mccc=total_claimed_free_mccc,
        activated_mccc_sum=activated_mccc_sum,
        total_itc_balance=total_itc_balance,
        total_pinteraction_balance=total_pinteraction_balance,
        total_tinteraction_balance=total_tinteraction_balance,
        total_pias=total_pias,
        total_tias=total_tias,
        total_pinteractions_done=total_pinteractions_done,
        total_tinteractions_done=total_tinteractions_done,
        total_interactions_done=total_interactions_done,
        total_interactions_sum=total_interactions_sum,
        total_available_interaction_balance=total_available_interaction_balance,
        total_fuel_balance=total_fuel_balance,
        total_gas_balance=total_gas_balance,
        total_activated_fuels=total_activated_fuels,
        total_activated_gass=total_activated_gass,
        total_tracks=total_tracks,
        total_tracks_playtime=total_tracks_playtime,
        total_tracks_listenings=total_tracks_listenings,
        total_tracks_likes=total_tracks_likes,
        total_tracks_reposts=total_tracks_reposts,
        total_tracks_track_follows=total_tracks_track_follows,
        total_tracks_downloads=total_tracks_downloads,
        total_tracks_comments=total_tracks_comments,
        listener_mccc_total=listener_mccc_total,
        creator_mccc_total=creator_mccc_total,
        chain_mccc_total=chain_mccc_total,
        followers_mccc=followers_mccc,
        downloads_mccc=downloads_mccc,
        total_mccc_generated=total_mccc_generated,
        total_playtime_mccc=total_playtime_mccc,
        total_mccc=total_mccc,
        total_tracks_follow_mccc=total_tracks_follow_mccc,
        total_tracks_download_mccc=total_tracks_download_mccc,
        total_tracks_mccc=total_tracks_mccc,
    )


@app.route("/dashboard/earnings")
@login_required
def dashboard_earnings():
    mccc_balance = current_user.mccc_balance
    itc = current_user.itc_balance
    listenings = current_user.total_listenings
    return render_template("dashboard/earnings.html", mccc_balance=mccc_balance, itc=itc, listenings=listenings)

def enrich_track_data(tracks_data, followed_users):
    enriched_data = []

    for track in tracks_data:
        # Initialize a dictionary to hold enriched track data
        enriched_track = {}

        if isinstance(track, dict):
            # If track is a dictionary
            original_url = track.get('waveform_image_filename')  # Safely access the key
            genre = track.get('genre')  # Safely access the genre

            if original_url:
                # Decode %20 to space
                decoded_waveform_filename = unquote(original_url)
                track['waveform_image_url'] = url_for('static', filename='uploads/' + decoded_waveform_filename)
            
            # Retrieve comments for this track
            track_comments = UserComments.query.filter_by(track_id=track.get('id')).all()
            comments = [{'user': comment.user.username, 'text': comment.text, 'timestamp': comment.timestamp} 
                        for comment in track_comments]

            # Enrich track data with additional information
            enriched_track = {
                **track,
                'is_followed': track.get('user_id') in followed_users,  # Check if the track's user is followed
                'comments': comments,  # Add the retrieved comments
                'genre': genre  # Include the genre
            }

        elif hasattr(track, 'waveform_image_filename'):
            # If track is an object with waveform_image_filename attribute
            original_url = track.waveform_image_filename
            genre = track.genre if hasattr(track, 'genre') else None  # Safely access the genre attribute

            if original_url:
                # Decode %20 to space
                decoded_waveform_filename = unquote(original_url)
                track.waveform_image_url = url_for('static', filename='uploads/' + decoded_waveform_filename)
            
            # Retrieve comments for this track
            track_comments = UserComments.query.filter_by(track_id=track.id).all()
            comments = [{'user': comment.user.username, 'text': comment.text, 'timestamp': comment.timestamp} 
                        for comment in track_comments]

            # Enrich track data with additional information
            enriched_track = {
                **track.__dict__,  # Convert object to dict
                'is_followed': track.user_id in followed_users,  # Check if the track's user is followed
                'comments': comments,  # Add the retrieved comments
                'waveform_image_url': track.waveform_image_url if original_url else None,  # Add waveform image URL if present
                'genre': genre  # Include the genre
            }

        # Append the enriched track data to the list
        enriched_data.append(enriched_track)

    return enriched_data

@app.route('/check_audio_files')
def check_audio_files():
    files = os.listdir(app.config['UPLOAD_FOLDER'])
    return jsonify(files=files)


@app.route('/tracks/<trackname>/audio')
@app.route('/tracks/<trackname>/video')
def serve_audio_by_name(trackname):
    track = Track.query.filter_by(trackname=trackname).first_or_404()
    audio_filename = track.audio_filename
    video_filename = track.video_filename

    # Ensure the audio file exists before trying to serve it
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], audio_filename, video_filename)
    if not os.path.isfile(file_path):
        abort(404)  # Return a 404 error if the file doesn't exist

    return send_from_directory(app.config['UPLOAD_FOLDER'], audio_filename, video_filename)

def get_total_likes_for_track(track_id):
    # Logic to calculate the total likes for a track
    return UserLike.query.filter_by(track_id=track_id).count()

def count_reposts_for_track(track_id):
    # Logic to count the number of reposts for a track
    return UserRepost.query.filter_by(track_id=track_id).count()

def calculate_downloads_for_track(track_id):
    # Logic to calculate downloads for a track
    return Download.query.filter_by(track_id=track_id).count()


@app.route('/start_follow_user', methods=['POST'])
@login_required
def start_follow_user():
    data = request.get_json()
    user_id = data.get('user_id')
    if not user_id:
        return jsonify({"message": "User ID is required"}), 400
    
    # Prevent users from following themselves
    if user_id == current_user.id:
        return jsonify({"message": "You cannot follow yourself"}), 400
    
    followed_user = User.query.get(user_id)
    if not followed_user:
        return jsonify({"message": "User not found"}), 404
    
    if TrackFollower.query.filter_by(follower_id=current_user.id, followed_id=user_id).first():
        return jsonify({"message": "Already following"}), 400
    
    new_follow = TrackFollower(follower_id=current_user.id, followed_id=user_id)
    db.session.add(new_follow)
    db.session.commit()
    
    return jsonify({"message": "Followed successfully", "new_action": "Unfollow"}), 200

@app.route('/unfollow_user', methods=['POST'])
@login_required
def unfollow_user():
    data = request.get_json()
    user_id = data.get('user_id')
    if not user_id:
        return jsonify({"message": "User ID is required"}), 400
    
    follow = TrackFollower.query.filter_by(follower_id=current_user.id, followed_id=user_id).first()
    if not follow:
        return jsonify({"message": "Not following"}), 400
    
    db.session.delete(follow)
    db.session.commit()
    
    return jsonify({"message": "Unfollowed successfully", "new_action": "Follow"}), 200


def get_user_followers(user_id):
    return (
        db.session.query(User)
        .join(TrackFollower, User.id == TrackFollower.follower_id)
        .filter(TrackFollower.user_id == user_id)
        .all()
    )

def get_user_following(user_id):
    return (
        db.session.query(User)
        .join(TrackFollower, User.id == TrackFollower.user_id)
        .filter(TrackFollower.follower_id == user_id)
        .all()
    )

def get_artist_followed_tracks(artist_user_id):
    return (
        db.session.query(Track)
        .join(TrackFollower, Track.id == TrackFollower.track_id)
        .filter(Track.user_id == artist_user_id)
        .all()
    )

@app.route('/user/<username>/trackfollowings')
@login_required
def trackfollowings(username):
    # Fetch the user by username
    user = User.query.filter_by(username=username).first_or_404()

    # Initial query with full User object
    query = db.session.query(Track, User).join(User, Track.user_id == User.id)

    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')

    # Retrieve the selected track
    track_id = request.args.get('track_id', type=int)
    track = Track.query.get_or_404(track_id) if track_id else None

    # Base query
    query = db.session.query(Track, User).join(User, Track.user_id == User.id)

    if search_query:
        try:
            if filter_by == 'username':
                query = query.filter(User.username.ilike(f"%{search_query}%"))
            elif filter_by == 'genre':
                query = query.filter(Track.genre.ilike(f"%{search_query}%"))
            elif filter_by == 'trackname':
                query = query.filter(Track.trackname.ilike(f"%{search_query}%"))
            elif filter_by == 'user_id' and search_query.isdigit():
                query = query.filter(Track.user_id == int(search_query))
        except ValueError as e:
            app.logger.error(f"Filtering error: {e}")

    # Fetch tracks posted by the user and users who follow these tracks
    followers_query = (
        db.session.query(Track, User)
        .join(TrackFollower, Track.id == TrackFollower.track_id)
        .join(User, TrackFollower.follower_id == User.id)  # User who is following the track
        .filter(Track.user_id == user.id)  # Tracks posted by the current user
        .all()
    )

    # Organize the data for the template
    follower_tracks = []
    track_seen = set()

    for track, follower in followers_query:
        track_id = track.id

        if track_id not in track_seen:
            track_seen.add(track_id)
            follower_tracks.append({
                'id': track.id,
                'track': track,  # Track information
                'original_poster': user,  # The user who posted the track
                'followed_by': [],  # List to store usernames of followers
                'follow_count': 0  # Placeholder for follow count
            })

    # Extract track IDs for follow count query
    track_ids = [track['track'].id for track in follower_tracks]

    # Fetch follow counts for each track
    follow_counts = (
        db.session.query(TrackFollower.track_id, func.count(TrackFollower.follower_id).label('follow_count'))
        .filter(TrackFollower.track_id.in_(track_ids))
        .group_by(TrackFollower.track_id)
        .all()
    )

    # Create a dictionary of track IDs to follow counts
    follow_count_dict = {track_id: count for track_id, count in follow_counts}

    # Fetch follower usernames for each track
    follower_usernames_query = (
        db.session.query(TrackFollower.track_id, User.username)
        .join(User, TrackFollower.follower_id == User.id)
        .filter(TrackFollower.track_id.in_(track_ids))
        .all()
    )

    # Create a dictionary to map track IDs to lists of follower usernames
    follower_usernames_dict = {}
    for track_id, username in follower_usernames_query:
        follower_usernames_dict.setdefault(track_id, []).append(username)

    # Update track information with follow count and follower usernames
    for track_info in follower_tracks:
        track_id = track_info['track'].id
        track_info['follow_count'] = follow_count_dict.get(track_id, 0)
        track_info['followed_by'] = follower_usernames_dict.get(track_id, [])

    title = f"Track Followings For {user.username}"
    
    return render_template(
        'trackfollowings.html',
        user=user,
        title=title,
        follower_tracks=follower_tracks
    )



from flask import render_template
from flask_login import login_required
from sqlalchemy import func

@app.route('/user/<username>/trackfollowed')
@login_required
def trackfollowed(username):
    # Fetch the user by username
    user = User.query.filter_by(username=username).first_or_404()
    print(f"[DEBUG] User: {user.username} (ID: {user.id})")

    # Fetch tracks that the current user is following and the original posters of these tracks
    followings_query = (
        db.session.query(TrackFollower, Track, User)
        .join(Track, TrackFollower.track_id == Track.id)
        .join(User, Track.user_id == User.id)  # Original poster of the track
        .filter(TrackFollower.follower_id == user.id)  # Tracks followed by the current user
        .all()
    )
    print(f"[DEBUG] followings_query results count: {len(followings_query)}")

    if not followings_query:
        print("[DEBUG] No tracks found followed by user.")
        return render_template(
            'track_followed.html',
            user=user,
            followings_tracks=[],
            title=f"Tracks Followed by {user.username}"
        )

    followings_tracks = []
    track_seen = set()

    for track_follower, track, original_poster in followings_query:
        track_id = track.id

        if track_id not in track_seen:
            track_seen.add(track_id)
            followings_tracks.append({
                'id': track.id,
                'track': track,
                'original_poster': original_poster,
                'followed_by': [],  # To be populated later
                'follow_count': 0   # To be updated
            })

    # Extract track IDs from the followings_tracks list
    track_ids = [track_info['track'].id for track_info in followings_tracks]
    print(f"[DEBUG] Unique followed track IDs: {track_ids}")

    # Fetch follow counts per track
    follow_counts = (
        db.session.query(
            TrackFollower.track_id,
            func.count(TrackFollower.follower_id).label('follow_count')
        )
        .filter(TrackFollower.track_id.in_(track_ids))
        .group_by(TrackFollower.track_id)
        .all()
    )
    follow_count_dict = {track_id: count for track_id, count in follow_counts}
    print(f"[DEBUG] Follow counts: {follow_count_dict}")

    # Fetch follower usernames per track
    follower_usernames_query = (
        db.session.query(TrackFollower.track_id, User.username)
        .join(User, TrackFollower.follower_id == User.id)
        .filter(TrackFollower.track_id.in_(track_ids))
        .all()
    )
    follower_usernames_dict = {}
    for track_id, username in follower_usernames_query:
        follower_usernames_dict.setdefault(track_id, []).append(username)
    print(f"[DEBUG] Follower usernames per track: {follower_usernames_dict}")

    # Update each track info dict
    for track_info in followings_tracks:
        tid = track_info['track'].id
        track_info['follow_count'] = follow_count_dict.get(tid, 0)
        track_info['followed_by'] = follower_usernames_dict.get(tid, [])

    title = f"Tracks Followed By {user.username}"

    return render_template(
        'track_followed.html',
        user=user,
        title=title,
        followings_tracks=followings_tracks
    )


from flask import render_template
from flask_login import login_required
from sqlalchemy.sql import func

@app.route('/user/<username>/following_tracks/<int:track_id>')
@login_required
def following_tracks(username, track_id):
    # Fetch the user by username
    user = User.query.filter_by(username=username).first_or_404()

    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')

    # Retrieve the selected track
    track_id = request.args.get('track_id', type=int)
    track = Track.query.get_or_404(track_id) if track_id else None

    # Base query
    query = db.session.query(Track, User).join(User, Track.user_id == User.id)

    if search_query:
        try:
            if filter_by == 'username':
                query = query.filter(User.username.ilike(f"%{search_query}%"))
            elif filter_by == 'genre':
                query = query.filter(Track.genre.ilike(f"%{search_query}%"))
            elif filter_by == 'trackname':
                query = query.filter(Track.trackname.ilike(f"%{search_query}%"))
            elif filter_by == 'user_id' and search_query.isdigit():
                query = query.filter(Track.user_id == int(search_query))
        except ValueError as e:
            app.logger.error(f"Filtering error: {e}")

    # Fetch followed tracks & their original uploader
    following_tracks_query = (
        db.session.query(TrackFollowing, Track, User)
        .join(Track, TrackFollowing.track_id == Track.id)
        .join(User, Track.user_id == User.id)  # Track's original uploader
        .filter(TrackFollowing.follower_id == user.id)
        .all()
    )

    following_tracks = []

    # Ensure track_info is assigned before passing it to the template
    track_info = None  # Default assignment (or fetch the actual track info if needed)
    if track_id:
        track_info = Track.query.filter_by(id=track_id).first()  # Example query for specific track

    track_seen = set()

    for track_following, track, original_poster in following_tracks_query:
        track_id = track.id

        if track_id not in track_seen:
            track_seen.add(track_id)
            following_tracks.append({
                'track': track,
                'original_poster': original_poster,
                'track_image_filename': track.track_image_filename,
                'follow_count': 0,  # Will be updated later
                'artistname': track.artistname,
                'genre': track.genre,
                'listenings': track.listenings,
                'playtime': track.playtime,
                'description': track.description,
                'downloads_count': track.downloads_count,
                'like_count': track.like_count,
                'repost_count': track.repost_count,
                'track_followers_count': track.track_followers_count,  # Ensure this exists
                'comment_count': track.comment_count,
            })

    # Extract track IDs for counting
    track_ids = [track_info['track'].id for track_info in following_tracks]

    if track_ids:
        # Fetch follow counts for each track
        follow_counts = dict(
            db.session.query(
                TrackFollowing.track_id,
                func.count(TrackFollowing.follower_id).label('follow_count')
            )
            .filter(TrackFollowing.track_id.in_(track_ids))
            .group_by(TrackFollowing.track_id)
            .all()
        )

        # Update follow counts in the dictionary
        for track_info in following_tracks:
            track_id = track_info['track'].id
            track_info['follow_count'] = follow_counts.get(track_id, 0)

    title = f"Track Followings For {user.username}"

    return render_template(
        'following_tracks.html',
        user=user,
        following_tracks=following_tracks,
        title=title,
        track_info=track_info,
        track_id=track_id
        )

@app.route('/user/<username>/profile_follows/<int:track_id>')
@login_required
def profile_follows(username, track_id):
    # Fetch the user by username
    user = User.query.filter_by(username=username).first_or_404()

    track = None
    if track_id:
        track = Track.query.filter_by(id=track_id).first()    

    # Fetch users that the given user follows
    profile_follows_query = (
        db.session.query(UserFollower, User)
        .join(User, UserFollower.profile_followed_id == User.id)  # The user being followed
        .filter(UserFollower.profile_follower_id == user.id)
        .all()
    )

    profile_follows = []
    user_seen = set()

    for user_follower, followed_user in profile_follows_query:
        followed_user_id = followed_user.id

        if followed_user_id not in user_seen:
            user_seen.add(followed_user_id)
            profile_follows.append({
                'followed_user': followed_user,
                'username': followed_user.username,
                'profile_image': followed_user.profile_picture_path,
                'biography': getattr(followed_user, 'biography', ''),  # Use 'biography' instead of 'bio'
                'followers_count': 0  # Will be updated later
            })

    # Extract user IDs for counting
    followed_user_ids = [follow_info['followed_user'].id for follow_info in profile_follows]

    if followed_user_ids:
        # Fetch follower counts for each followed user
        follower_counts = dict(
            db.session.query(
                UserFollower.profile_followed_id,
                func.count(UserFollower.profile_follower_id).label('followers_count')
            )
            .filter(UserFollower.profile_followed_id.in_(followed_user_ids))
            .group_by(UserFollower.profile_followed_id)
            .all()
        )

        # Update followers count in the dictionary
        for follow_info in profile_follows:
            followed_user_id = follow_info['followed_user'].id
            follow_info['followers_count'] = follower_counts.get(followed_user_id, 0)

    title = f"Profiles Follows @ {user.username}"

    return render_template(
        'profile_follows.html',
        user=user,
        profile_follows=profile_follows,
        title=title,
        track_id=track_id,
        track=track,
    )

@app.route('/user/<username>/followed_tracks/<int:track_id>')
@login_required
def followed_tracks(username, track_id):
    # Fetch the user by username
    user = User.query.filter_by(username=username).first_or_404()

    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')

    # Retrieve the selected track
    track_id = request.args.get('track_id', type=int)
    track = Track.query.get_or_404(track_id) if track_id else None

    # Base query
    query = db.session.query(Track, User).join(User, Track.user_id == User.id)

    if search_query:
        try:
            if filter_by == 'username':
                query = query.filter(User.username.ilike(f"%{search_query}%"))
            elif filter_by == 'genre':
                query = query.filter(Track.genre.ilike(f"%{search_query}%"))
            elif filter_by == 'trackname':
                query = query.filter(Track.trackname.ilike(f"%{search_query}%"))
            elif filter_by == 'user_id' and search_query.isdigit():
                query = query.filter(Track.user_id == int(search_query))
        except ValueError as e:
            app.logger.error(f"Filtering error: {e}")  

    # Fetch tracks that the user follows along with the original posters
    followings_query = (
        db.session.query(TrackFollowing, Track, User)
        .join(Track, TrackFollowing.track_id == Track.id)
        .join(User, Track.user_id == User.id)  # Track's uploader
        .filter(TrackFollowing.follower_id == user.id)
        .all()
    )

    followed_tracks = []
    track_seen = set()

    for track_following, track, original_poster in followings_query:
        track_id = track.id

        if track_id not in track_seen:
            track_seen.add(track_id)
            followed_tracks.append({
                'track': track,
                'original_poster': original_poster, 
                'track_image_filename': track.track_image_filename,  # Ensuring image is included
                'follow_count': 0   # Will be updated later
            })

    # Extract track IDs
    track_ids = [track_info['track'].id for track_info in followed_tracks]

    if track_ids:
        # Fetch follow counts for each track
        follow_counts = dict(
            db.session.query(
                TrackFollowing.track_id,
                func.count(TrackFollowing.follower_id).label('follow_count')
            )
            .filter(TrackFollowing.track_id.in_(track_ids))
            .group_by(TrackFollowing.track_id)
            .all()
        )

        # Update follow counts
        for track_info in followed_tracks:
            track_id = track_info['track'].id
            track_info['follow_count'] = follow_counts.get(track_id, 0)

    title = f"Tracks Followed By {user.username}"

    return render_template(
        'followed_tracks.html',
        user=user,
        title=title,
        followed_tracks=followed_tracks,
        track_id=track_id,
        track=track
    )

def get_followed_tracks(user_id):
    """Retrieve tracks followed by the given user."""
    followed_tracks = (
        db.session.query(Track)
        .join(TrackFollower, TrackFollower.track_id == Track.id)
        .filter(TrackFollower.user_id == user_id)
        .all()
    )
    return followed_tracks  # Returns a list of Track objects

@app.route('/user/<username>/boostings')
@login_required
def boostings(username):
    user = User.query.filter_by(username=username).first_or_404()
    # Define aliases for User
    repost_user_alias = aliased(User)  # Alias for the user who reposted
    original_poster_alias = aliased(User)  # Alias for the user who originally posted

    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')

    # Retrieve the selected track
    track_id = request.args.get('track_id', type=int)
    track = Track.query.get_or_404(track_id) if track_id else None

    # Base query
    query = db.session.query(Track, User).join(User, Track.user_id == User.id)

    if search_query:
        try:
            if filter_by == 'username':
                query = query.filter(User.username.ilike(f"%{search_query}%"))
            elif filter_by == 'genre':
                query = query.filter(Track.genre.ilike(f"%{search_query}%"))
            elif filter_by == 'trackname':
                query = query.filter(Track.trackname.ilike(f"%{search_query}%"))
            elif filter_by == 'user_id' and search_query.isdigit():
                query = query.filter(Track.user_id == int(search_query))
        except ValueError as e:
            app.logger.error(f"Filtering error: {e}")

    # Find tracks reposted by other users and also the original poster
    reposts = (
        db.session.query(UserRepost, Track, repost_user_alias, original_poster_alias)
        .join(Track, UserRepost.track_id == Track.id)
        .join(repost_user_alias, UserRepost.user_id == repost_user_alias.id)  # User who reposted
        .join(original_poster_alias, Track.user_id == original_poster_alias.id)  # User who originally posted
        .filter(Track.user_id == user.id)
        .all()
    )
    
    # Extract reposted track details along with the user who reposted and the original poster
    reposted_tracks = [
        {
            "track": repost.Track,
            "reposter": repost[2],  # Access the repost_user_alias from the result
            'repost_count': repost.Track.repost_count if repost.Track else 0,
            'repost_timestamp': repost.UserRepost.timestamp, 
            "original_poster": repost[3]  # Access the original_poster_alias from the result
        }
        for repost in reposts
    ]
    
    # Initialize followed_users set (for potential enrichment)
    followed_users = {follow.follower_id for follow in TrackFollower.query.filter_by(followed_id=current_user.id).all()}
    
    all_tracks_data = [repost["track"] for repost in reposted_tracks]
    enriched_tracks_data = enrich_track_data(all_tracks_data, followed_users)

    for track in enriched_tracks_data:
        track['encoded_title'] = quote_plus(track['title'])
        
    # Pass the enriched track data and reposted tracks to the template
    return render_template(
        'boostings.html',
        user=user,
        tracks_data=enriched_tracks_data,
        reposted_tracks=reposted_tracks,
        search_query=search_query,
        track=track,
        track_id=track_id
    )

@app.route('/user/<username>/boosted')
@login_required
def boosted(username):
    user = User.query.filter_by(username=username).first_or_404()

    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')

    # Retrieve the selected track
    track_id = request.args.get('track_id', type=int)
    track = Track.query.get_or_404(track_id) if track_id else None

    # Base query
    query = db.session.query(Track, User).join(User, Track.user_id == User.id)

    if search_query:
        try:
            if filter_by == 'username':
                query = query.filter(User.username.ilike(f"%{search_query}%"))
            elif filter_by == 'genre':
                query = query.filter(Track.genre.ilike(f"%{search_query}%"))
            elif filter_by == 'trackname':
                query = query.filter(Track.trackname.ilike(f"%{search_query}%"))
            elif filter_by == 'user_id' and search_query.isdigit():
                query = query.filter(Track.user_id == int(search_query))
        except ValueError as e:
            app.logger.error(f"Filtering error: {e}")

    try:
        # Query to get all tracks reposted by this user, including the original poster of each track
        reposts = (
            db.session.query(UserRepost, Track, User)
            .join(Track, UserRepost.track_id == Track.id)
            .join(User, Track.user_id == User.id)  # User who originally posted the track
            .filter(UserRepost.user_id == user.id)  # Use `user` for clarity
            .all()
        )

        # Organize data for the template
        reposted_tracks = [
            {
                'track': repost.Track,
                'original_poster': repost.User,  # Original poster of the track
                'repost_count': repost.Track.repost_count if repost.Track else 0,
                'repost_timestamp': repost.UserRepost.timestamp,  
                'reposted_by': user  # User who reposted
            }
            for repost in reposts
        ]

        followed_users = {follow.follower_id for follow in TrackFollower.query.filter_by(followed_id=current_user.id).all()}
    
        all_tracks_data = [repost["track"] for repost in reposted_tracks]
        enriched_tracks_data = enrich_track_data(all_tracks_data, followed_users)

        title = f"Tracks reposted by {username}"

        for track in enriched_tracks_data:
            track['encoded_title'] = quote_plus(track['title'])

        return render_template(
            'boosted.html',
            user=user,
            title=title,
            tracks_data=enriched_tracks_data,
            reposted_tracks=reposted_tracks,
            search_query=search_query,
            track=track,
            track_id=track_id
        )
    
    except Exception as e:
        # Log the error and display an error message in the template
        logger.error(f'Error retrieving reposted tracks: {str(e)}')
        return render_template('boosted.html', user=user, title=title, tracks_data=enriched_tracks_data, reposted_tracks=reposted_tracks, error=str(e)), 500

@app.route('/user/<username>/downloadings')
@login_required
def downloadings(username):
    user = User.query.filter_by(username=username).first_or_404()

    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')
    track_id = request.args.get('track_id', type=int)
    track = Track.query.get_or_404(track_id) if track_id else None

    try:
        query = (
            db.session.query(Downloadings, Track, User)
            .join(Track, Downloadings.track_id == Track.id)
            .join(User, Downloadings.user_id == User.id)
            .order_by(Downloadings.timestamp.desc())
            .filter(Track.user_id == user.id)  # The user's own tracks
        )

        if search_query:
            if filter_by == 'username':
                query = query.filter(User.username.ilike(f"%{search_query}%"))
            elif filter_by == 'genre':
                query = query.filter(Track.genre.ilike(f"%{search_query}%"))
            elif filter_by == 'trackname':
                query = query.filter(Track.trackname.ilike(f"%{search_query}%"))
            elif filter_by == 'user_id' and search_query.isdigit():
                query = query.filter(Track.user_id == int(search_query))

        results = query.all()

        downloadings_tracks = [
            {
                'track': track,
                'downloaded_by': downloading_user.username,
                'count': downloading.count,
                'timestamp': downloading.timestamp.strftime('%Y-%m-%d %H:%M:%S') if downloading.timestamp else None,
            }
            for downloading, track, downloading_user in results
        ]

        title = f"Tracks Downloaded By Other Users Of {username}"

        followed_users = {f.follower_id for f in TrackFollower.query.filter_by(followed_id=current_user.id).all()}
        enriched_tracks_data = enrich_track_data([d['track'] for d in downloadings_tracks], followed_users)

        for i, enriched in enumerate(enriched_tracks_data):
            enriched['encoded_title'] = quote_plus(enriched['title'])
            downloadings_tracks[i]['track'] = enriched

        return render_template(
            'downloadings.html',
            user=user,
            title=title,
            downloadings_tracks=downloadings_tracks,
            tracks_data=enriched_tracks_data,
            search_query=search_query,
            track=track,
            track_id=track_id
        )

    except Exception as e:
        logger.error(f'Error retrieving downloadings: {str(e)}')
        return render_template(
            'downloadings.html',
            user=user,
            title="Error",
            downloadings_tracks=[],
            error=str(e)
        ), 500

@app.route('/user/<username>/downloaded')
@login_required
def downloaded(username):
    user = User.query.filter_by(username=username).first_or_404()

    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')
    track_id = request.args.get('track_id', type=int)
    track = Track.query.get_or_404(track_id) if track_id else None

    try:
        # Join Downloadings, Track, and User (track owner)
        query = (
            db.session.query(Downloadings, Track, User)
            .join(Track, Downloadings.track_id == Track.id)
            .join(User, Track.user_id == User.id)
            .order_by(Downloadings.timestamp.desc())
            .filter(Downloadings.user_id == user.id)
        )

        # Search filter
        if search_query:
            if filter_by == 'username':
                query = query.filter(User.username.ilike(f"%{search_query}%"))
            elif filter_by == 'genre':
                query = query.filter(Track.genre.ilike(f"%{search_query}%"))
            elif filter_by == 'trackname':
                query = query.filter(Track.trackname.ilike(f"%{search_query}%"))
            elif filter_by == 'user_id' and search_query.isdigit():
                query = query.filter(Track.user_id == int(search_query))

        results = query.all()

        downloaded_tracks = [
            {
                'track': track,
                'downloaded_by': user.username,
                'count': downloading.count,
                'timestamp': downloading.timestamp.strftime('%Y-%m-%d %H:%M:%S') if downloading.timestamp else 'N/A',
                'artist': track.artistname
            }
            for downloading, track, track_owner in results
        ]

        followed_users = {f.follower_id for f in TrackFollower.query.filter_by(followed_id=current_user.id).all()}
        enriched_tracks_data = enrich_track_data([d["track"] for d in downloaded_tracks], followed_users)

        for i, enriched in enumerate(enriched_tracks_data):
            enriched['encoded_title'] = quote_plus(enriched['title'])
            downloaded_tracks[i]['track'] = enriched

        return render_template(
            'downloaded.html',
            user=user,
            title=f"Tracks Downloaded By {username}",
            tracks_data=enriched_tracks_data,
            downloaded_tracks=downloaded_tracks,
            search_query=search_query,
            track=track,
            track_id=track_id
        )

    except Exception as e:
        logger.error(f'Error retrieving downloaded tracks: {str(e)}')
        return render_template(
            'downloaded.html',
            user=user,
            title="Error",
            tracks_data=[],
            downloaded_tracks=[],
            error=str(e)
        ), 500

@app.route('/user/<username>/commentings')
@login_required
def commentings(username):
    user = User.query.filter_by(username=username).first_or_404()
    title = f"Incoming Comments To {username}"
    tracks_data = []
    commenting_tracks = []

    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')

    # Retrieve the selected track
    track_id = request.args.get('track_id', type=int)
    track = Track.query.get_or_404(track_id) if track_id else None

    # Base query
    query = db.session.query(Track, User).join(User, Track.user_id == User.id)

    if search_query:
        try:
            if filter_by == 'username':
                query = query.filter(User.username.ilike(f"%{search_query}%"))
            elif filter_by == 'genre':
                query = query.filter(Track.genre.ilike(f"%{search_query}%"))
            elif filter_by == 'trackname':
                query = query.filter(Track.trackname.ilike(f"%{search_query}%"))
            elif filter_by == 'user_id' and search_query.isdigit():
                query = query.filter(Track.user_id == int(search_query))
        except ValueError as e:
            app.logger.error(f"Filtering error: {e}")

    try:
        # Query to get comments on the user's tracks, excluding their own comments
        commentings = (
            db.session.query(Track, User, UserComments)
            .join(UserComments, Track.id == UserComments.track_id)
            .join(User, UserComments.user_id == User.id)
            .filter(Track.user_id == user.id)  # The user owns the track
            .filter(UserComments.user_id != user.id)  # Exclude user's own comments
            .all()
        )
        
        # Iterate over the commentings results and structure the data
        commenting_tracks = [
            {
                'track': comment[0],  # Track object
                'commenting_by': comment[1].username,  # Commenter's username (User object)
                'comment': comment[2].text,  # Comment text (UserComments object)
                'comment_date': comment[2].timestamp,  # Comment date (UserComments object)
                'artistname': comment[0].artistname,  # Track artist's name (Track object)
                'track_title': comment[0].title,  # Track title (Track object)
                'track_genre': comment[0].genre,  # Track genre (Track object)
                'comment_count': len(comment[0].comments)  # Count of comments on the track
            }
            for comment in commentings
        ]
        
        # Debugging print statements for confirmation
        for comment_track in commenting_tracks:
            print(f"Comment by: {comment_track['commenting_by']}, Track Title: {comment_track['track_title']}")

        # Enrich track data if needed (assuming enrich_track_data function works with tracks)
        followed_users = {follow.follower_id for follow in TrackFollower.query.filter_by(followed_id=current_user.id).all()}
        all_tracks_data = [commenting_track["track"] for commenting_track in commenting_tracks]
        enriched_tracks_data = enrich_track_data(all_tracks_data, followed_users)

        return render_template(
            'commentings.html',
            user=user,
            title=title,
            tracks_data=enriched_tracks_data,
            commenting_tracks=commenting_tracks,
            search_query=search_query,
            track=track,
            track_id=track_id
        )
    
    except Exception as e:
        logger.error(f'Error retrieving comments made to {username}: {str(e)}')
        return render_template(
            'commentings.html', 
            user=user, 
            title=title,
            tracks_data=[], 
            commenting_tracks=[],
            error=str(e)
        ), 500
    
@app.route('/user/<username>/commented')
@login_required
def commented(username):
    user = User.query.filter_by(username=username).first_or_404()
    title = f"Tracks Commented From {username}"
    tracks_data = []
    commented_tracks = []

    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')

    # Retrieve the selected track
    track_id = request.args.get('track_id', type=int)
    track = Track.query.get_or_404(track_id) if track_id else None

    # Base query
    query = db.session.query(Track, User).join(User, Track.user_id == User.id)

    if search_query:
        try:
            if filter_by == 'username':
                query = query.filter(User.username.ilike(f"%{search_query}%"))
            elif filter_by == 'genre':
                query = query.filter(Track.genre.ilike(f"%{search_query}%"))
            elif filter_by == 'trackname':
                query = query.filter(Track.trackname.ilike(f"%{search_query}%"))
            elif filter_by == 'user_id' and search_query.isdigit():
                query = query.filter(Track.user_id == int(search_query))
        except ValueError as e:
            app.logger.error(f"Filtering error: {e}")

    try:
        commented = (
            db.session.query(UserComments, Track, User)
            .join(Track, UserComments.track_id == Track.id)
            .join(User, UserComments.user_id == User.id)  # Join User to get the commenter details
            .filter(UserComments.user_id == user.id)
            .all()
        )

        commented_tracks = [
    {
        'track': comment[1],  # Track object
        'comment_by': comment[2].username,  # Username of the user who made the comment
        'comment': comment[0].text,  # Comment text
        'comment_date': comment[0].timestamp,  # Comment date
        'artist': comment[1].artistname,  # Track artist
        'track_title': comment[1].title,  # Track title
        'track_genre': comment[1].genre,  # Track genre
        'comment_count': db.session.query(UserComments).filter_by(track_id=comment[1].id).count()  # Total comments on this track
    }
    for comment in commented
]

        # Enrich track data if needed
        followed_users = {follow.follower_id for follow in TrackFollower.query.filter_by(followed_id=current_user.id).all()}
        all_tracks_data = [commented_track["track"] for commented_track in commented_tracks]
        enriched_tracks_data = enrich_track_data(all_tracks_data, followed_users)

        for track in enriched_tracks_data:
            track['encoded_title'] = quote_plus(track['title'])

        return render_template(
            'commented.html',
            user=user,
            title=title,
            tracks_data=enriched_tracks_data,
            commented_tracks=commented_tracks,
            search_query=search_query,
            track=track,
            track_id=track_id
        )
    
    except Exception as e:
        logger.error(f'Error retrieving commented tracks: {str(e)}')
        return render_template(
            'commented.html', 
            user=user, 
            title=title, 
            tracks_data=tracks_data, 
            commented_tracks=commented_tracks, 
            error=str(e)
        ), 500

@app.route('/user/<username>/tracklikenings')
@login_required
def tracklikenings(username):
    user = User.query.filter_by(username=username).first_or_404()
    title = f"Incoming Likenings To {username}"
    likenings_tracks = []
    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')

    # Retrieve the selected track
    track_id = request.args.get('track_id', type=int)
    track = Track.query.get_or_404(track_id) if track_id else None

    # Base query
    query = db.session.query(Track, User).join(User, Track.user_id == User.id)

    if search_query:
        try:
            if filter_by == 'username':
                query = query.filter(User.username.ilike(f"%{search_query}%"))
            elif filter_by == 'genre':
                query = query.filter(Track.genre.ilike(f"%{search_query}%"))
            elif filter_by == 'trackname':
                query = query.filter(Track.trackname.ilike(f"%{search_query}%"))
            elif filter_by == 'user_id' and search_query.isdigit():
                query = query.filter(Track.user_id == int(search_query))
        except ValueError as e:
            app.logger.error(f"Filtering error: {e}")

    try:
        # Query to get all likenings
        likenings = (
            db.session.query(UserLike, Track, User)
            .join(Track, UserLike.track_id == Track.id)  # Join Track to UserLike based on track_id
            .join(User, Track.user_id == User.id)        # Join User to Track based on user_id (artist)
            .filter(User.username == username)           # Filter tracks by artist's username
            .all()
        )

        # Constructing the likenings_tracks list
        likenings_tracks = [
            {
                'track': like[0].track,
                'track_title': like[1].title,  # Track title
                'artist': like[1].artistname,      # Track artist
                'track_genre': like[1].genre,  # Track genre
                'like_count': len([l for l in likenings if l[1] == like[1]]),  # Count of likes for this track
                'like_timestamp': like[0].timestamp.strftime('%Y-%m-%d %H:%M:%S') if like[0].timestamp else None,
                'likening_by': like[0].user.username  # User who liked the track
            }
            for like in likenings
        ]

        return render_template(
            'tracklikenings.html',
            user=user,
            title=title,
            likenings_tracks=likenings_tracks,
            search_query=search_query,
            track=track,
            track_id=track_id
        )
    
    except Exception as e:
        logger.error(f'Error retrieving track likenings for {username}: {str(e)}')
        return render_template(
            'tracklikenings.html', 
            user=user, 
            title=title,
            track=track, 
            likenings_tracks=[], 
            error=str(e)
        ), 500
    
@app.route('/user/<username>/likedtracks')
@login_required
def likedtracks(username):
    user = User.query.filter_by(username=username).first_or_404()
    title = f"Tracks Liked By {username}"
    liked_tracks = []

    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')

    # Retrieve the selected track
    track_id = request.args.get('track_id', type=int)
    track = Track.query.get_or_404(track_id) if track_id else None

    # Base query
    query = db.session.query(Track, User).join(User, Track.user_id == User.id)

    if search_query:
        try:
            if filter_by == 'username':
                query = query.filter(User.username.ilike(f"%{search_query}%"))
            elif filter_by == 'genre':
                query = query.filter(Track.genre.ilike(f"%{search_query}%"))
            elif filter_by == 'trackname':
                query = query.filter(Track.trackname.ilike(f"%{search_query}%"))
            elif filter_by == 'user_id' and search_query.isdigit():
                query = query.filter(Track.user_id == int(search_query))
        except ValueError as e:
            app.logger.error(f"Filtering error: {e}")

    try:
        # Query to get all tracks liked by this user
        likeds = (
            db.session.query(UserLike, Track)
            .join(Track, UserLike.track_id == Track.id)
            .filter(UserLike.user_id == user.id)
            .all()
        )

        # Constructing the liked_tracks list
        liked_tracks = [
            {
                'track': like[0].track,
                'track_title': like[1].title,  # Track title
                'artist': like[1].artistname,      # Track artist
                'track_genre': like[1].genre,  # Track genre
                'like_count': len([l for l in likeds if l[1] == like[1]]),  # Count of likes for this track
                'like_timestamp': like[0].timestamp.strftime('%Y-%m-%d %H:%M:%S') if like[0].timestamp else None,
                'liked_by': user.username  # The user who liked the track (current user)
            }
            for like in likeds
        ]

        return render_template(
            'likedtracks.html',
            user=user,
            track=track,
            title=title,
            liked_tracks=liked_tracks,
            search_query=search_query,
            track_id=track_id
        )
    
    except Exception as e:
        logger.error(f'Error retrieving liked tracks for {username}: {str(e)}')
        return render_template(
            'likedtracks.html', 
            user=user, 
            title=title, 
            liked_tracks=[], 
            error=str(e)
        ), 500

# Initialize logger
logger = logging.getLogger(__name__)

@app.route('/')
def index():
    title = "MusicChain - Index"
    user = current_user if current_user.is_authenticated else None
    user_status = session.get('user_status', 'guest')

    # Get search query
    search_query = request.args.get('search_query', '').strip()

    # Base query joining Track and User
    query = db.session.query(Track, User.username).join(User, Track.user_id == User.id)
    filter_by = request.args.get('filter_by', 'created_at')
    # Apply search on both artist and username
        # Apply filtering
    # Base query joining Track and User
    query = db.session.query(Track, User.username).join(User, Track.user_id == User.id)

    # Filter by selected option (username, artistname, genre, etc.)
    filter_by = request.args.get('filter_by', 'created_at')
    try:
        if filter_by == 'username':
            query = query.filter(User.username.ilike(f"%{search_query}%"))
        elif filter_by == 'artistname':
            query = query.filter(Track.artistname.ilike(f"%{search_query}%"))
        elif filter_by == 'genre':
            query = query.filter(Track.genre.ilike(f"%{search_query}%"))
        elif filter_by == 'created_at':
            search_date = datetime.strptime(search_query, '%Y-%m-%d')
            query = query.filter(Track.uploaded_at >= search_date)
        elif filter_by == 'user_id' and search_query.isdigit():
            query = query.filter(Track.user_id == int(search_query))
        elif filter_by == 'both':
            query = query.filter(or_(
                User.username.ilike(f"%{search_query}%"),
                Track.artistname.ilike(f"%{search_query}%"),
                Track.genre.ilike(f"%{search_query}%"),
                Track.title.ilike(f"%{search_query}%")
            ))
    except ValueError as e:
        app.logger.error(f"Filtering error: {e}")

    # Fetch track data
    try:
        tracks_data = query.options(joinedload(Track.user)).all()
    except Exception as e:
        app.logger.error(f"Error retrieving track data: {e}")
        tracks_data = []


    if not tracks_data:
        app.logger.warning("No tracks found.")

    # Process track data
    processed_tracks_data = [
        {
            'id': track.id,
            'title': track.title,
            'artistname': track.artistname,
            'username': username,
            'encoded_title': quote_plus(track.title),
            'genre': track.genre,
            'uploaded_at': track.uploaded_at,
            'audio_filename': track.audio_filename,
            'track_image_filename': track.track_image_filename,
            'listenings': track.listenings,
            'like_count': track.like_count,
            'repost_count': track.repost_count,
            'track_followers_count': track.track_followers_count,
            'downloads_count': track.downloads_count,
            'description': track.description,
        }
        for track, username in tracks_data
    ]

    # Retrieve comment counts
    try:
        comment_counts = dict(
            db.session.query(UserComments.track_id, func.count())
            .group_by(UserComments.track_id)
            .all()
        )
    except Exception as e:
        app.logger.error(f"Error retrieving comment counts: {e}")
        comment_counts = {}

    # Retrieve followed users
    try:
        followed_users = {
            follow.follower_id
            for follow in TrackFollower.query.filter_by(followed_id=user.id).all()
        } if user else set()
    except Exception as e:
        app.logger.error(f"Error retrieving followed users: {e}")
        followed_users = set()

    # Enrich track data
    enriched_tracks_data = enrich_track_data(processed_tracks_data, followed_users)

    # Add comment counts to each track
    for track in enriched_tracks_data:
        track['comment_count'] = comment_counts.get(track['id'], 0)

    # First track (optional use in template)
    track = enriched_tracks_data[0] if enriched_tracks_data else None

    # Debug logs
    app.logger.debug(f"Total tracks processed: {len(processed_tracks_data)}")
    app.logger.debug(f"Enriched tracks count: {len(enriched_tracks_data)}")
    app.logger.debug(f"First track (if any): {track}")

    if current_user.is_authenticated:
        has_unread_notifications = Notification.query.filter_by(
            user_id=current_user.id,
            is_read=False
        ).first() is not None
    else:
        has_unread_notifications = False

    return render_template(
        'index.html',
        title=title,
        tracks_data=enriched_tracks_data,
        user=user,
        user_status=user_status,
        track=track,
        search_query=search_query,
        filter_by="both",
        has_unread_notifications=has_unread_notifications
    )

@app.route("/frontpage/", endpoint='frontpage') 
def frontpage():
    title = "MusicChain - Frontpage"
    user = current_user if current_user.is_authenticated else None
    return render_template('frontpage.html', title=title, user=user)

@app.route("/musicchainfuel/", endpoint='musicchainfuel') 
def musicchainfuel():
    title = "MusicChain - FUEL"
    user = current_user if current_user.is_authenticated else None
    return render_template('musicchainfuel.html', title=title, user=user)

@app.route("/musicchaingas/", endpoint='musicchaingas') 
def musicchaingas():
    title = "MusicChain - GAS"
    user = current_user if current_user.is_authenticated else None
    return render_template('musicchaingas.html', title=title, user=user)

def get_user_data(user_id):
    user = User.query.get(user_id)  # Fetch the user by ID
    if user:
        # Return a dictionary with user data and associated tracks
        return {
            'user_id': user.id,
            'tracks': [track.to_dict() for track in user.tracks]  # Assuming 'tracks' is a relationship and 'to_dict' method exists
        }
    return None

def tracks_data_for_user(user):
    if user is None:
        return []
    if not user.tracks:  # or user.track if that's correct for you
        return []
    return [(track, user) for track in user.tracks]

def all_tracks_data():
    """
    Query all tracks along with their owners (users).
    Returns a list of tuples: (Track, User)
    """
    results = (
        db.session.query(Track, User)
        .join(User, Track.user_id == User.id)
        .all()
    )
    return results

def compute_received_tokens(track):
    safe_playtime = max(track.playtime or 0, 0)

    playtime_mccc = round(safe_playtime * 0.00000000361, 10)
    playtime_fuel = round(safe_playtime * 0.0000000045313, 10)
    playtime_gas = round(safe_playtime * -0.0000000131, 10)

    # Interaction counts
    likes = track.like_count or 0
    boosts = track.repost_count or 0
    follows = track.track_followers_count or 0
    downloads = track.downloads_count or 0
    comments = track.comment_count or 0

    # Interaction McCC (receiver)
    mccc = playtime_mccc \
        + likes * 0.00016 \
        + boosts * 0.00016 \
        + follows * 0.02516 \
        + downloads * 0.33316 \
        + comments * 0.00016

    # Interaction Fuel (receiver)
    fuel = playtime_fuel \
        + likes * 0.00620 \
        + boosts * 0.00120 \
        + follows * 0.00120 \
        + downloads * 0.00120 \
        + comments * 0.00370

    # Interaction Gas (receiver)
    gas = playtime_gas \
        + likes * -0.00280 \
        + boosts * 0.00220 \
        + follows * -0.00280 \
        + downloads * -0.00280 \
        + comments * -0.00280

    return {
        "McCC": round(mccc, 10),
        "Fuel": round(fuel, 10),
        "Gas": round(gas, 10)
    }

def compute_given_tokens(track):
    # Playtime contributions (listener)
    safe_playtime = max(track.playtime or 0, 0)

    playtime_mccc = round(safe_playtime * 0.0000003521316, 10)
    playtime_fuel = round(safe_playtime * -0.0000007, 10)
    playtime_gas = round(safe_playtime * 0.0000003, 10)

    # Interaction counts
    likes = track.like_count or 0
    boosts = track.repost_count or 0
    follows = track.track_followers_count or 0
    downloads = track.downloads_count or 0
    comments = track.comment_count or 0

    # Interaction McCC (sender)
    mccc = playtime_mccc \
        + likes * 0.00023 \
        + boosts * 0.00023 \
        + follows * -0.02477 \
        + downloads * -0.33277 \
        + comments * 0.00023

    # Interaction Fuel (sender)
    fuel = playtime_fuel \
        + likes * -0.00850 \
        + boosts * -0.00350 \
        + follows * -0.00380 \
        + downloads * -0.00350 \
        + comments * -0.00100

    # Interaction Gas (sender)
    gas = playtime_gas \
        + likes * 0.00120 \
        + boosts * -0.00380 \
        + follows * 0.00120 \
        + downloads * 0.00120 \
        + comments * -0.00130

    return {
        "McCC": round(mccc, 10),
        "Fuel": round(fuel, 10),
        "Gas": round(gas, 10)
    }

def print_user_tracks(username):
    user = User.query.filter_by(username=username).first()

    if user is None:
        print("User not found")
    else:
        # Now safe to call tracks_data_for_user
        for track, owner in tracks_data_for_user(user):
            print(track.id, owner.username)

MCCC_RATES_LISTENER = {
    'per_sec': 0.00000000361,
    'like_count': 0.00016,
    'repost_count': 0.00016,
    'track_followers_count': 0.02516,
    'downloads_count': 0.33316,
    'comment_count': 0.00016,
}
MCCC_RATES_LISTENING = {
    'per_sec': 0.0000003521316,
    'like_count': 0.00023,
    'repost_count': 0.00023,
    'track_followers_count': -0.02477,
    'downloads_count': -0.33277,
    'comment_count': 0.00023,
}
MCCC_RATES_CHAIN = {
    'per_sec': 0.00000000301,
    'like_count': 0.00120,
    'repost_count': 0.00120,
    'track_followers_count': 0.00120,
    'downloads_count': 0.00120,
    'comment_count': 0.00120,
}

FUEL_RATES_LISTENING = {
    'per_sec': 0.0000000045313,
    'like_count': 0.00620,
    'repost_count': 0.00120,
    'track_followers_count': 0.00120,
    'downloads_count': 0.00120,
    'comment_count': 0.00370,
}
FUEL_RATES_LISTENER = {
    'per_sec': -0.0000007,
    'like_count': -0.00850,
    'repost_count': -0.00350,
    'track_followers_count': -0.00380,
    'downloads_count': -0.00350,
    'comment_count': -0.00100,
}
FUEL_RATES_CHAIN = {
    'per_sec': 0.0000000274,
    'like_count': 0.00120,
    'repost_count': 0.00120,
    'track_followers_count': 0.00120,
    'downloads_count': 0.00120,
    'comment_count': 0.00120,
}

GAS_RATES_LISTENER = {
    'per_sec': 0.00000000361,
    'like_count': -0.00280,
    'repost_count': 0.00220,
    'track_followers_count': -0.00280,
    'downloads_count': -0.00280,
    'comment_count': -0.00280,
}
GAS_RATES_LISTENING = {
    'per_sec': -0.0000000131,
    'like_count': 0.00120,
    'repost_count': -0.00380,
    'track_followers_count': 0.00120,
    'downloads_count': 0.00120,
    'comment_count': -0.00130,
}
GAS_RATES_CHAIN = {
    'per_sec': 0.0000000381,
    'like_count': 0.00120,
    'repost_count': 0.00120,
    'track_followers_count': 0.00120,
    'downloads_count': 0.00120,
    'comment_count': 0.00120,
}

@app.route("/user/<username>/analytics") 
def start(username):
    title = "MusicChain - Start"
    # Guest user check
    if username == 'guest' or not current_user.is_authenticated:
        guest = "Guest User"
        return render_template("guest_start.html", title=title, guest=guest)

    title = "MusicChain - Analytics"
    # Fetch user or 404
    user = User.query.filter_by(username=username).first_or_404()
    tracks_data_list = tracks_data_for_user(user)
    tracks = Track.query.filter_by(user_id=current_user.id).all()

    # Initialize totals
    total_received = {'McCC': 0, 'Fuel': 0, 'Gas': 0}
    total_given = {'McCC': 0, 'Fuel': 0, 'Gas': 0}

    # Sum tokens across all tracks
    for track, owner in tracks_data_list:
        ings = compute_received_tokens(track)
        eds = compute_given_tokens(track)

        total_received['McCC'] += ings.get('McCC', 0)
        total_received['Fuel'] += ings.get('Fuel', 0)
        total_received['Gas'] += ings.get('Gas', 0)

        total_given['McCC'] += eds.get('McCC', 0)
        total_given['Fuel'] += eds.get('Fuel', 0)
        total_given['Gas'] += eds.get('Gas', 0)

    # Print combined totals
    print("TOTAL Received Tokens:")
    print(f"McCC = {total_received['McCC']}, Fuel = {total_received['Fuel']}, Gas = {total_received['Gas']}")

    print("TOTAL Given Tokens:")
    print(f"McCC = {total_given['McCC']}, Fuel = {total_given['Fuel']}, Gas = {total_given['Gas']}")

    processed_tracks_data = []

    per_sec = 1

    from collections import defaultdict

    totals = defaultdict(lambda: {'mccc': 0.0, 'fuel': 0.0, 'gas': 0.0, 'total': 0.0})

    processed_tracks_data = []

    # Authenticated user view
    if current_user.is_authenticated and current_user.username == username:
        guest = None
        user_status = session.get('user_status')

        # Track info (example usage for a general track)
        track = Track.query.first()
        track_info = {"track": track} if track else None  

        # Total playtime of tracks the current user listened to (not their own tracks)
        given_playtime = (
            db.session.query(db.func.sum(UserListening.playtime))
            .join(Track)
            .filter(Track.user_id != current_user.id)
            .scalar() or 0  # Ensure fallback to 0 if None
        )

        listened_mccc = round(given_playtime * 0.0000003521316, 10)
        listened_fuel = round(given_playtime * -0.0000007, 10)
        listened_gas = round(given_playtime * 0.0000003, 10)
        liked_count_mccc = UserLike.query.join(Track).filter(Track.user_id != current_user.id).count() * 0.00023
        liked_count_fuel = UserLike.query.join(Track).filter(Track.user_id != current_user.id).count() * -0.00850
        liked_count_gas = UserLike.query.join(Track).filter(Track.user_id != current_user.id).count() * 0.00120
        reposted_count_mccc = UserRepost.query.join(Track).filter(Track.user_id != current_user.id).count() * +0.00023
        reposted_count_fuel = UserRepost.query.join(Track).filter(Track.user_id != current_user.id).count() * -0.00350
        reposted_count_gas = UserRepost.query.join(Track).filter(Track.user_id != current_user.id).count() * -0.00380
        followed_count_mccc = TrackFollower.query.filter(TrackFollower.followed_id != current_user.id).count() * -0.02477
        followed_count_fuel = TrackFollower.query.filter(TrackFollower.followed_id != current_user.id).count() * -0.00350
        followed_count_gas = TrackFollower.query.filter(TrackFollower.followed_id != current_user.id).count() * 0.00120
        downloaded_count_mccc = Downloadings.query.join(Track).filter(Track.user_id != current_user.id).count() * -0.33277
        downloaded_count_fuel = Downloadings.query.join(Track).filter(Track.user_id != current_user.id).count() * -0.00350
        downloaded_count_gas = Downloadings.query.join(Track).filter(Track.user_id != current_user.id).count() * 0.00120
        commented_count_mccc = Commentings.query.join(Track).filter(Track.user_id != current_user.id).count() * 0.00023 
        commented_count_fuel = Commentings.query.join(Track).filter(Track.user_id != current_user.id).count() * -0.00100
        commented_count_gas = Commentings.query.join(Track).filter(Track.user_id != current_user.id).count() * -0.00130

        
        # Total playtime of current user's tracks that others listened to
        received_playtime = (
            db.session.query(db.func.sum(UserListening.playtime))
            .join(Track)
            .filter(Track.user_id == current_user.id)
            .scalar() or 0
        )
        listening_gas = round(received_playtime * -0.0000000131, 10)

        # Listeneds (others listened to user)
        listening_mccc = round(received_playtime * 0.00000000361, 10)
        listening_fuel = round(received_playtime * 0.0000000045313, 10)
        listening_gas = round(received_playtime * -0.0000000131, 10)
        like_count_mccc = UserLike.query.join(Track).filter(Track.user_id == current_user.id).count() * 0.00016
        like_count_fuel = UserLike.query.join(Track).filter(Track.user_id == current_user.id).count() * 0.00620
        like_count_gas = UserLike.query.join(Track).filter(Track.user_id == current_user.id).count() * -0.00280
        repost_count_mccc = UserRepost.query.join(Track).filter(Track.user_id == current_user.id).count() * 0.00016
        repost_count_fuel = UserRepost.query.join(Track).filter(Track.user_id == current_user.id).count() * 0.00120
        repost_count_gas = UserRepost.query.join(Track).filter(Track.user_id == current_user.id).count() * 0.00220
        follow_count_mccc = TrackFollower.query.filter(TrackFollower.followed_id == current_user.id).count() * 0.02516
        follow_count_fuel = TrackFollower.query.filter(TrackFollower.followed_id == current_user.id).count() * 0.00120
        follow_count_gas = TrackFollower.query.filter(TrackFollower.followed_id == current_user.id).count() * -0.00280
        download_count_mccc = Downloadings.query.join(Track).filter(Track.user_id == current_user.id).count() * 0.33316
        download_count_fuel = Downloadings.query.join(Track).filter(Track.user_id == current_user.id).count() * 0.00120
        download_count_gas = Downloadings.query.join(Track).filter(Track.user_id == current_user.id).count() * 0.00120
        comment_count_mccc = Commentings.query.join(Track).filter(Track.user_id == current_user.id).count() * 0.00016 
        comment_count_fuel = Commentings.query.join(Track).filter(Track.user_id == current_user.id).count() * 0.00370
        comment_count_gas = Commentings.query.join(Track).filter(Track.user_id == current_user.id).count() * 0.00030

        total_mccc = listened_mccc + listening_mccc
        total_fuel = listened_fuel + listening_fuel
        total_gas = listened_gas + listening_gas

        # LIKES
        total_like_mccc = liked_count_mccc + like_count_mccc
        total_like_fuel = liked_count_fuel + like_count_fuel
        total_like_gas = liked_count_gas + like_count_gas

        # REPOSTS
        total_repost_mccc = reposted_count_mccc + repost_count_mccc
        total_repost_fuel = reposted_count_fuel + repost_count_fuel
        total_repost_gas = reposted_count_gas + repost_count_gas

        # FOLLOWS
        total_follow_mccc = followed_count_mccc + follow_count_mccc
        total_follow_fuel = followed_count_fuel + follow_count_fuel
        total_follow_gas = followed_count_gas + follow_count_gas

        # DOWNLOADS
        total_download_mccc = downloaded_count_mccc + download_count_mccc
        total_download_fuel = downloaded_count_fuel + download_count_fuel
        total_download_gas = downloaded_count_gas + download_count_gas

        # COMMENTS
        total_comment_mccc = commented_count_mccc + comment_count_mccc
        total_comment_fuel = commented_count_fuel + comment_count_fuel
        total_comment_gas = commented_count_gas + comment_count_gas

        # GRAND TOTALS
        total_total_mccc = (
            total_mccc +
            total_like_mccc +
            total_repost_mccc +
            total_follow_mccc +
            total_download_mccc +
            total_comment_mccc
        )

        total_total_fuel = (
            total_fuel +
            total_like_fuel +
            total_repost_fuel +
            total_follow_fuel +
            total_download_fuel +
            total_comment_fuel
        )

        total_total_gas = (
            total_gas +
            total_like_gas +
            total_repost_gas +
            total_follow_gas +
            total_download_gas +
            total_comment_gas
        )

        # Initialize
        interaction_stats = {}

        valid_interactions = {
        'favourite', 'stalk', 'hugg', 'promote', 'inspire', 'send_gift',
        'mentor', 'collab_request', 'propose_trade', 'remix_request'
        }  # Define the allowed interaction types

        received_data_pia = db.session.query(
                func.count(PInteraction.id).label("count"),
            ).filter_by(target_user_id=user.id).first()[0]

        given_data_pia = db.session.query(
                func.count(PInteraction.id).label("count"),
            ).filter_by(user_id=user.id).first()[0]


        for itype in valid_interactions:
            received_data = db.session.query(
                func.count(PInteraction.id).label("count"),
                func.coalesce(func.sum(PINTERACTION_REWARDS[itype]['mccc']), 0).label("mccc"),
                func.coalesce(func.sum(PINTERACTION_REWARDS[itype]['fuel']), 0).label("fuel"),
                func.coalesce(func.sum(PINTERACTION_REWARDS[itype]['gas']), 0).label("gas")
            ).filter_by(target_user_id=user.id, interaction_type=itype).first()

            given_data = db.session.query(
                func.count(PInteraction.id).label("count"),
                func.coalesce(func.sum(PINTERACTION_REWARDS[itype]['mccc']), 0).label("mccc"),
                func.coalesce(func.sum(PINTERACTION_REWARDS[itype]['fuel']), 0).label("fuel"),
                func.coalesce(func.sum(PINTERACTION_REWARDS[itype]['gas']), 0).label("gas")
            ).filter_by(user_id=user.id, interaction_type=itype).first()

            interaction_stats[itype] = {
                "received": {
                    "count": received_data.count,
                    "mccc": received_data.mccc,
                    "fuel": received_data.fuel,
                    "gas": received_data.gas,
                },
                "given": {
                    "count": given_data.count,
                    "mccc": given_data.mccc,
                    "fuel": given_data.fuel,
                    "gas": given_data.gas,
                },
        }

        summary = {"given": {"count": 0, "mccc": 0, "fuel": 0, "gas": 0},
           "received": {"count": 0, "mccc": 0, "fuel": 0, "gas": 0}}

        for stats in interaction_stats.values():
            for key in summary:
                for subkey in summary[key]:
                    summary[key][subkey] += stats[key][subkey]

        # Add combined totals:
        summary['given']['total'] = summary['given']['mccc'] + summary['given']['fuel'] + summary['given']['gas']
        summary['received']['total'] = summary['received']['mccc'] + summary['received']['fuel'] + summary['received']['gas']

        # Optional grand total (all combined):
        summary['grand_total'] = summary['given']['total'] + summary['received']['total']

        total_received = {
            "mccc": summary['received']['mccc'],
            "fuel": summary['received']['fuel'],
            "gas": summary['received']['gas'],
            "total": summary['received']['total'],
        }

        total_given = {
            "mccc": summary['given']['mccc'],
            "fuel": summary['given']['fuel'],
            "gas": summary['given']['gas'],
            "total": summary['given']['total'],
        }

        total_overall = {
            "mccc": total_received['mccc'] - total_given['mccc'],
            "fuel": total_received['fuel'] - total_given['fuel'],
            "gas": total_received['gas'] - total_given['gas'],
            "total": summary['grand_total'],
        }

        # Basic metrics
        uploaded_tracks_count = Track.query.filter_by(user_id=user.id).count()
        num_followers = UserFollower.query.filter_by(profile_followed_id=user.id).count()
        num_followings = UserFollower.query.filter_by(profile_follower_id=user.id).count()
        total_received_listenings = UserListening.query.filter_by(user_id=user.id).count()
        total_received_playtime = db.session.query(func.sum(Track.playtime)).filter_by(user_id=user.id).scalar() or 0
        # Track interaction counts
        track_following_count = TrackFollower.query.filter_by(follower_id=user.id).count()
        track_follow_count = TrackFollower.query.filter_by(followed_id=user.id).count()

        likening_count = UserLike.query.filter_by(user_id=user.id).count()
        like_count = (
            db.session.query(db.func.count(UserLike.id))
            .join(Track, UserLike.track_id == Track.id)
            .filter(Track.user_id == user.id)
            .scalar() or 0
        )

        repostening_count = UserRepost.query.filter_by(user_id=user.id).count()
        repost_count = (
            db.session.query(db.func.count(UserRepost.id))
            .join(Track, UserRepost.track_id == Track.id)
            .filter(Track.user_id == user.id)
            .scalar() or 0
        )

        downloading_count = Downloadings.query.filter_by(user_id=user.id).count()
        download_count = (
            db.session.query(db.func.count(Downloadings.id))
            .join(Track, Downloadings.track_id == Track.id)
            .filter(Track.user_id == user.id)
            .scalar() or 0
        )

        commenting_count = UserComments.query.filter_by(user_id=user.id).count()
        comment_count = (
            db.session.query(db.func.count(UserComments.id))
            .join(Track, UserComments.track_id == Track.id)
            .filter(Track.user_id == user.id)
            .scalar() or 0
        )

        # Optional: List of tracks uploaded by the user
        user_tracks = Track.query.filter_by(user_id=user.id).all()

        return render_template(
            'analytics.html',
            guest=guest,
            title=title,
            user=user,
            user_status=user_status,
            track=track,
            processed_tracks_data=processed_tracks_data,
            MCCC_RATES_LISTENER=MCCC_RATES_LISTENER,
            MCCC_RATES_LISTENING=MCCC_RATES_LISTENING,
            MCCC_RATES_CHAIN=MCCC_RATES_CHAIN,
            FUEL_RATES_LISTENER=FUEL_RATES_LISTENER,
            FUEL_RATES_LISTENING=FUEL_RATES_LISTENING,
            FUEL_RATES_CHAIN=FUEL_RATES_CHAIN,
            GAS_RATES_LISTENER=GAS_RATES_LISTENER,
            GAS_RATES_LISTENING=GAS_RATES_LISTENING,
            GAS_RATES_CHAIN=GAS_RATES_CHAIN,
            uploaded_tracks_count=uploaded_tracks_count,
            num_followers=num_followers,
            num_followings=num_followings,
            total_received_listenings=total_received_listenings,
            total_received_playtime=total_received_playtime,
            track_following_count=track_following_count,
            track_follow_count=track_follow_count,
            likening_count=likening_count,
            like_count=like_count,
            repostening_count=repostening_count,
            repost_count=repost_count,
            downloading_count=downloading_count,
            download_count=download_count,
            commenting_count=commenting_count,
            comment_count=comment_count,
            user_tracks=user_tracks,
            total_metrics=totals,

            listening_mccc=listening_mccc,
            listening_fuel=listening_fuel,
            listening_gas=listening_gas,
            like_count_mccc=like_count_mccc,
            like_count_fuel=like_count_fuel,
            like_count_gas=like_count_gas,
            repost_count_mccc=repost_count_mccc,
            repost_count_fuel=repost_count_fuel,
            repost_count_gas=repost_count_gas,
            follow_count_mccc=follow_count_mccc,
            follow_count_fuel=follow_count_fuel,
            follow_count_gas=follow_count_gas,
            download_count_mccc=download_count_mccc,
            download_count_fuel=download_count_fuel,
            download_count_gas=download_count_gas,
            comment_count_mccc=comment_count_mccc,
            comment_count_fuel=comment_count_fuel,
            comment_count_gas=comment_count_gas,

            listened_mccc=listened_mccc,
            listened_fuel=listened_fuel,
            listened_gas=listened_gas,
            liked_count_mccc=liked_count_mccc,
            liked_count_fuel=liked_count_fuel,
            liked_count_gas=liked_count_gas,
            reposted_count_mccc=reposted_count_mccc,
            reposted_count_fuel=reposted_count_fuel,
            reposted_count_gas=reposted_count_gas,
            followed_count_mccc=followed_count_mccc,
            followed_count_fuel=followed_count_fuel,
            followed_count_gas=followed_count_gas,
            downloaded_count_mccc=downloaded_count_mccc,
            downloaded_count_fuel=downloaded_count_fuel,
            downloaded_count_gas=downloaded_count_gas,
            commented_count_mccc=commented_count_mccc,
            commented_count_fuel=commented_count_fuel,
            commented_count_gas=commented_count_gas,

            total_mccc=total_mccc,
            total_fuel=total_fuel,
            total_gas=total_gas,

            total_like_mccc=total_like_mccc,
            total_like_fuel=total_like_fuel,
            total_like_gas=total_like_gas,

            total_repost_mccc=total_repost_mccc,
            total_repost_fuel=total_repost_fuel,
            total_repost_gas=total_repost_gas,

            total_follow_mccc=total_follow_mccc,
            total_follow_fuel=total_follow_fuel,
            total_follow_gas=total_follow_gas,

            total_download_mccc=total_download_mccc,
            total_download_fuel=total_download_fuel,
            total_download_gas=total_download_gas,

            total_comment_mccc=total_comment_mccc,
            total_comment_fuel=total_comment_fuel,
            total_comment_gas=total_comment_gas,

            total_total_mccc=total_total_mccc,
            total_total_fuel=total_total_fuel,
            total_total_gas=total_total_gas,

            interaction_stats=interaction_stats,

            total_received=total_received,
            total_given=total_given,
            total_overall=total_overall,

            received_data_pia=received_data_pia,
            given_data_pia=given_data_pia  
        )

    return render_template(
        'guest_start.html',
        guest="Guest User",
        title="MusicChain-Start"
    )


# Helper function to build interaction data with economy logic
def build_interaction_data(query_result, interaction_type):
    economy_map = {
        "like": {
            "sender": {"FUEL": -0.0085, "GAS": 0.0012, "McCC":  0.00023},
            "receiver": {"FUEL": +0.0062, "GAS": -0.0028, "McCC": 0.00016},
        },
        "boost": {
            "sender": {"FUEL": -0.0035, "GAS": -0.0038, "McCC": +0.00023},
            "receiver": {"FUEL": +0.0012, "GAS": 0.0022, "McCC": +0.00016},
        },
        "follow": {
            "sender": {"FUEL": -0.0035, "GAS": 0.0012, "McCC": -0.02477},
            "receiver": {"FUEL": 0.0012, "GAS": -0.0028, "McCC": +0.02516},
        },
        "download": {
            "sender": {"FUEL": -0.00350, "GAS": 0.00120, "McCC": -0.33277},
            "receiver": {"FUEL": 0.00120, "GAS": -0.00280, "McCC": +0.33316},
        },
        "comment": {
            "sender": {"FUEL": -0.00100, "GAS": -0.0013, "McCC": +0.00023},
            "receiver": {"FUEL": +0.0037, "GAS": -0.0003, "McCC": +0.00016},
        }
    }

    interaction_economy = economy_map.get(interaction_type, {})

    enriched_data = []
    for r in query_result:
        data = {
            "track_id": getattr(r, "id", None),
            "trackname": getattr(r, "trackname", None),
            "genre": getattr(r, "genre", None),
            "artist_username": getattr(r, "artist_username", None),
            "artist_user_id": getattr(r, "artist_user_id", None),
            "interaction_timestamp": getattr(r, "interaction_timestamp", None),
            "listener_username": getattr(r, "listener_username", None),
            "listener_user_id": getattr(r, "listener_user_id", None),
            "action": getattr(r, "action", None),
            "type": interaction_type,
            "interaction_username": getattr(r, "interaction_username", None),

            # Economy logic
            "sender_costs": interaction_economy.get("sender", {}),
            "receiver_gains": interaction_economy.get("receiver", {}),
            "extra": interaction_economy.get("extra", {}),
        }

        enriched_data.append(data)

    return enriched_data

@app.route("/stream", methods=["GET"])
@app.route("/stream/<int:track_id>", methods=["GET"])
@login_required
def stream(track_id=None):
    title = "MusicChain - Stream"
    user = current_user
    query = request.args.get("q", "").strip().lower()
    mode = request.args.get("mode", "track")  # 'track' or 'profile'
    track_data = None

    if track_id:
        track = Track.query.get(track_id)
        if track:
            track_data = {
                'id': track.id,
                'genre': track.genre,
                'name': track.trackname,
            }

    # ✅ Always define these, even if mode != "profile"
    total_profile_rewards = {}
    profile_interactions = []
    interaction_type_counts = {}
    PINTERACTION_REWARDS = {}

    if mode == "profile":
        valid_interactions = {
            'stalk', 'hugg', 'promote', 'favourite', 'inspire',
            'mentor', 'send_gift', 'propose_trade', 'collab_request', 'remix_request',
            'harmonie', 'peek', 'mindblown'
        }

        PINTERACTION_REWARDS = {
            'stalk': {'mccc': 0.25, 'fuel': 0.031, 'gas': 0.13},
            'hugg': {'mccc': 0, 'fuel': 0.52, 'gas': 1.03},
            'promote': {'mccc': 0.025, 'fuel': 0, 'gas': 2.13},
            'collab_request': {'mccc': 0.0013, 'fuel': 2.13, 'gas': 0},
            'inspire': {'mccc': 0.5, 'fuel': 1.31, 'gas': 0.013},
            'propose_trade': {'mccc': 0.075, 'fuel': 0.075, 'gas': 0.075},
            'favourite': {'mccc': 0.025, 'fuel': 1.013, 'gas': 1.75},
            'mentor': {'mccc': 2.13, 'fuel': 1, 'gas': 1},
            'send_gift': {'mccc': 1, 'fuel': 1, 'gas': 1},
            'remix_request': {'mccc': 0.031, 'fuel': 0.025, 'gas': 0.876},
            'mindblown': {'mccc': 1.25, 'fuel': 2.31, 'gas': 3.1},
            'peek': {'mccc': 0.049, 'fuel': 0.021, 'gas': 0.043},
        }

        # Auto-generate costs from negative reward values
        PINTERACTION_COSTS = {
            interaction: {k: -v for k, v in values.items()}
            for interaction, values in PINTERACTION_REWARDS.items()
        }
        # Build the base query
        profile_interaction_query = PInteraction.query.options(
            joinedload(PInteraction.sender_user),
            joinedload(PInteraction.receiver_user)
        ).filter(PInteraction.interaction_type.in_(valid_interactions))

        # Apply search filter
        if query:
            profile_interaction_query = profile_interaction_query.filter(
                or_(
                    User.username.ilike(f"%{query}%"),     # sender username
                    User.username.ilike(f"%{query}%")      # target username (joined aliasing handled below)
                )
            ).join(User, or_(
            PInteraction.user_id == User.id,
            PInteraction.target_user_id == User.id
        ))
                    

        # Get data
        profile_interactions = profile_interaction_query.order_by(
            PInteraction.timestamp.desc()
        ).limit(1300).all()

        total_profile_rewards = {'mccc': 0, 'fuel': 0, 'gas': 0}
        interaction_type_counts = {}

        for p in profile_interactions:
            rewards = PINTERACTION_REWARDS.get(p.interaction_type, {'mccc': 0, 'fuel': 0, 'gas': 0})
            total_profile_rewards['mccc'] += rewards['mccc']
            total_profile_rewards['fuel'] += rewards['fuel']
            total_profile_rewards['gas'] += rewards['gas']

            # Count the interaction types
            interaction_type_counts[p.interaction_type] = interaction_type_counts.get(p.interaction_type, 0) + 1

        interactions_data = [{
            'type': p.interaction_type,
            'time': p.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
            'interactor_username': p.sender_user.username if p.sender_user else "Unknown",
            'owner_username': p.receiver_user.username if p.receiver_user else "Unknown",  # <-- FIXED
            'sender_costs': PINTERACTION_REWARDS.get(p.interaction_type, {}),
            'receiver_rewards': PINTERACTION_REWARDS.get(p.interaction_type, {}),
        } for p in profile_interactions]

        # 🔥 What was burned into the MusicChain (sum of deltas going to chain)
        musicchain_burned_resources = db.session.query(
            func.sum(MusicChainLog.fuel_delta).label('burned_fuel'),
            func.sum(MusicChainLog.gas_delta).label('burned_gas'),
            func.sum(MusicChainLog.mccc_delta).label('burned_mccc')
        ).filter(
            MusicChainLog.reason == 'burned_PInteraction_passive_resource'  # Adjust if needed
        ).first()

        burned_resources = {
            'fuel': round(musicchain_burned_resources.burned_fuel or 0.0, 10),
            'gas': round(musicchain_burned_resources.burned_gas or 0.0, 10),
            'mccc': round(musicchain_burned_resources.burned_mccc or 0.0, 10),
            'total': round(
            (musicchain_burned_resources.burned_fuel or 0.0) +
            (musicchain_burned_resources.burned_gas or 0.0) +
            (musicchain_burned_resources.burned_mccc or 0.0), 10
        )
    }

        return render_template(
            "stream.html",
            track=None,
            user=user,
            title=title,
            total_profile_rewards=total_profile_rewards,
            profile_interactions=interactions_data,
            interaction_type_counts=interaction_type_counts,
            mode="profile",
            PINTERACTION_REWARDS=PINTERACTION_REWARDS,
            PINTERACTION_COSTS=PINTERACTION_COSTS,
            interactions_data=interactions_data,
            burned_resources=burned_resources
        )

    # === Track Interactions Mode ===
    def fetch_interactions(base_query, interaction_type):
        rows = base_query.limit(1300).all()
        return build_interaction_data(rows, interaction_type)

    def filter_query(base_query):
        if query:
            base_query = base_query.filter(
                or_(
                    Track.artistname.ilike(f"%{query}%"),
                    Track.trackname.ilike(f"%{query}%")
                )
            )
        return base_query
        
    interactions_data = []

    # Likes
    likes_query = db.session.query(
        Track.id, Track.trackname, Track.genre,
        Track.artistname.label("artist_username"),
        Track.user_id.label("artist_user_id"),
        TrackLikenings.timestamp.label("interaction_timestamp"),
        User.username.label("listener_username"),
        User.id.label("listener_user_id"),
        TrackLikenings.action
    ).join(TrackLikenings, TrackLikenings.track_id == Track.id) \
     .join(User, User.id == TrackLikenings.user_id) \
     .order_by(TrackLikenings.timestamp.desc())
    interactions_data.extend(fetch_interactions(filter_query(likes_query), "like"))

    # Reposts
    repost_query = db.session.query(
        Track.id, Track.trackname, Track.genre,
        Track.artistname.label("artist_username"),
        Track.user_id.label("artist_user_id"),
        UserRepost.timestamp.label("interaction_timestamp"),
        User.username.label("listener_username"),
        User.id.label("listener_user_id"),
        UserRepost.action
    ).join(UserRepost, UserRepost.track_id == Track.id) \
     .join(User, User.id == UserRepost.user_id) \
     .order_by(UserRepost.timestamp.desc())
    interactions_data.extend(fetch_interactions(filter_query(repost_query), "boost"))

    # Follows
    follow_query = db.session.query(
        Track.id, Track.trackname, Track.genre,
        Track.artistname.label("artist_username"),
        Track.user_id.label("artist_user_id"),
        TrackFollower.timestamp.label("interaction_timestamp"),
        User.username.label("listener_username"),
        User.id.label("listener_user_id"),
        TrackFollower.action
    ).join(TrackFollower, TrackFollower.track_id == Track.id) \
     .join(User, User.id == TrackFollower.follower_id) \
     .order_by(TrackFollower.timestamp.desc())
    interactions_data.extend(fetch_interactions(filter_query(follow_query), "follow"))

    # Downloads
    download_query = db.session.query(
        Track.id, Track.trackname, Track.genre,
        Track.artistname.label("artist_username"),
        Track.user_id.label("artist_user_id"),
        Downloadings.timestamp.label("interaction_timestamp"),
        User.username.label("listener_username"),
        User.id.label("listener_user_id"),
        Downloadings.action
    ).join(Downloadings, Downloadings.track_id == Track.id) \
     .join(User, User.id == Downloadings.user_id) \
     .order_by(Downloadings.timestamp.desc())
    interactions_data.extend(fetch_interactions(filter_query(download_query), "download"))

    # Comments
    comment_query = db.session.query(
        Track.id, Track.trackname, Track.genre,
        Track.artistname.label("artist_username"),
        Track.user_id.label("artist_user_id"),
        Commentings.timestamp.label("interaction_timestamp"),
        User.username.label("listener_username"),
        User.id.label("listener_user_id"),
        Commentings.action
    ).join(Commentings, Commentings.track_id == Track.id) \
     .join(User, User.id == Commentings.user_id) \
     .order_by(Commentings.timestamp.desc())
    interactions_data.extend(fetch_interactions(filter_query(comment_query), "comment"))

    # Final sorting
    interactions_data.sort(key=lambda x: x["interaction_timestamp"], reverse=True)

    # Cost metadata
    costs = {
        'like': {
            'mccc': [0.00023, 0.00016, 0.0000466],
            'fuel': [-0.00850, 0.00620, 0.0012],
            'gas': [0.00120, -0.00280, 0.0012]
        },
        'boost': {
            'mccc': [0.00023, 0.00016, 0.000046],
            'fuel': [-0.00350, 0.00120, 0.0012],
            'gas': [-0.00380, 0.00220, 0.0012]
        },
        'follow': {
            'mccc': [-0.02477, 0.02516, 0.000466],
            'fuel': [-0.00350, 0.00120, 0.0012],
            'gas': [0.00120, -0.00280, 0.0012]
        },
        'download': {
            'mccc': [-0.33277, 0.33316, 0.076],
            'fuel': [-0.00350, 0.00120,  0.0166],
            'gas': [0.00120, -0.00280,  0.0166]
        },
        'comment': {
            'mccc': [0.00023, 0.00016, 0.000466],
            'fuel': [-0.00100, 0.00370, 0.0012],
            'gas': [-0.00130, -0.00030, 0.0012]
        }
    }

    def sum_costs(count, values):
        return {
            'listener': round(count * values[0], 10),
            'creator': round(count * values[1], 10),
            'musicchain': round(count * values[2], 10)
        }

    # Counts per interaction type
    like_count = UserLike.query.count()
    repost_count = UserRepost.query.count()
    follow_count = TrackFollower.query.count()
    download_count = Downloadings.query.count()
    comment_count = Commentings.query.count()

    interactions = {
        'like': {
            'count': like_count,
            'mccc': sum_costs(like_count, costs['like']['mccc']),
            'fuel': sum_costs(like_count, costs['like']['fuel']),
            'gas': sum_costs(like_count, costs['like']['gas']),
        },
        'boost': {
            'count': repost_count,
            'mccc': sum_costs(repost_count, costs['boost']['mccc']),
            'fuel': sum_costs(repost_count, costs['boost']['fuel']),
            'gas': sum_costs(repost_count, costs['boost']['gas']),
        },
        'follow': {
            'count': follow_count,
            'mccc': sum_costs(follow_count, costs['follow']['mccc']),
            'fuel': sum_costs(follow_count, costs['follow']['fuel']),
            'gas': sum_costs(follow_count, costs['follow']['gas']),
        },
        'download': {
            'count': download_count,
            'mccc': sum_costs(download_count, costs['download']['mccc']),
            'fuel': sum_costs(download_count, costs['download']['fuel']),
            'gas': sum_costs(download_count, costs['download']['gas']),
        },
        'comment': {
            'count': comment_count,
            'mccc': sum_costs(comment_count, costs['comment']['mccc']),
            'fuel': sum_costs(comment_count, costs['comment']['fuel']),
            'gas': sum_costs(comment_count, costs['comment']['gas']),
        }
    }

    total_rewards = {
        'mccc': {'listener': 0, 'creator': 0, 'musicchain': 0},
        'fuel': {'listener': 0, 'creator': 0, 'musicchain': 0},
        'gas': {'listener': 0, 'creator': 0, 'musicchain': 0},
    }

    for interaction in interactions.values():
        for token in ['mccc', 'fuel', 'gas']:
            for role in ['listener', 'creator', 'musicchain']:
                total_rewards[token][role] += interaction[token][role]

    for token in total_rewards:
        for role in total_rewards[token]:
            total_rewards[token][role] = round(total_rewards[token][role], 10)

    # 🔥 What was burned into the MusicChain (sum of deltas going to chain)
    musicchain_burned_resources = db.session.query(
        func.sum(MusicChainLog.fuel_delta).label('burned_fuel'),
        func.sum(MusicChainLog.gas_delta).label('burned_gas'),
        func.sum(MusicChainLog.mccc_delta).label('burned_mccc')
    ).filter(
        MusicChainLog.reason == 'burned_TInteraction_passive_resource'  # Adjust if needed
    ).first()

    burned_resources = {
        'fuel': round(musicchain_burned_resources.burned_fuel or 0.0, 10),
        'gas': round(musicchain_burned_resources.burned_gas or 0.0, 10),
        'mccc': round(musicchain_burned_resources.burned_mccc or 0.0, 10),
        'total': round(
        (musicchain_burned_resources.burned_fuel or 0.0) +
        (musicchain_burned_resources.burned_gas or 0.0) +
        (musicchain_burned_resources.burned_mccc or 0.0), 10
    )
    }

    return render_template(
        "stream.html",
        interactions=interactions_data,
        track=track_data,
        user=user,
        title=title,
        interaction_costs=interactions,
        total_rewards=total_rewards,
        mode="track",
        burned_resources=burned_resources
    )


def fetch_tracks_data(user_id):
    tracks_data = []
    track_ids = []

    # Hypothetical function to fetch user data based on user_id
    user_data = get_user_data(user_id)
    if user_data:
        for track in user_data.get('tracks', []):
            if isinstance(track, dict):
                track_ids.append(track.get('id'))
                tracks_data.append(track)  # Populate with more specific track data if needed

    return tracks_data, track_ids, user_id  # Only return three values

def fetch_user_data(user_id):
    # Fetch user data from the database based on user_id
    user = db.session.query(User).filter_by(id=user_id).first()
    if user:
        # Example: return user data including tracks
        tracks = db.session.query(Track).filter_by(user_id=user_id).all()
        return {
            'user_id': user.id,
            'tracks': [{'id': track.id, 'name': track.trackname} for track in tracks]
        }
    return None

@app.route("/musicchain/", methods=["GET"])
@app.route("/musicchain/<int:track_id>", methods=["GET"])
def musicchain(track_id=None):
    title = "Welcome On MusicChain"

    user = current_user if current_user.is_authenticated else None
    guest = None if user else "Guest User"
    user_status = session.get('user_status')

    track = Track.query.filter_by(id=track_id).first_or_404() if track_id else None

    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')

    type_filter = request.args.get('type', '').strip().lower()

    # Base query for recent tracks (unfiltered by default)
    base_query = db.session.query(
        Track.id.label('track_id'),
        Track.trackname,
        Track.genre,
        Track.listenings.label('total_listenings'),
        Track.playtime.label('total_playtime'),
        Track.artistname.label('artist_username'),
        Track.user_id.label('artist_user_id'),
        UserListening.listened_at,
        UserListening.user_id,
        User.username.label('listener_username'),
        UserListening.user_given_listening_specific_track,
        UserListening.user_given_playtime_specific_track,
        UserListening.listenings.label('user_total_given_listenings'),
        UserListening.playtime.label('user_total_given_playtime'),
    ).join(UserListening, UserListening.track_id == Track.id
    ).join(User, User.id == UserListening.user_id
    ).filter(UserListening.track_id == Track.id
    ).filter(UserListening.user_given_listening_specific_track >= 1)

    # Clone query for optional filtering
    recent_tracks_query = base_query

    # Apply search filters only if a query exists
    if search_query:
        try:
            if filter_by == 'username':
                recent_tracks_query = recent_tracks_query.filter(User.username.ilike(f"%{search_query}%"))
            elif filter_by == 'genre':
                recent_tracks_query = recent_tracks_query.filter(Track.genre.ilike(f"%{search_query}%"))
            elif filter_by == 'trackname':
                recent_tracks_query = recent_tracks_query.filter(Track.trackname.ilike(f"%{search_query}%"))
            elif filter_by == 'user_id' and search_query.isdigit():
                recent_tracks_query = recent_tracks_query.filter(Track.user_id == int(search_query))
        except ValueError as e:
            logger.error(f"Filtering error: {e}")

    recent_tracks = recent_tracks_query.order_by(UserListening.listened_at.desc()).limit(1300).all()

    # Fetch musicchain balances
    musicchain = db.session.query(MusicChain).first()
    musicchain_user_data = db.session.query(
    MusicChain.id,
    MusicChain.notes,
    MusicChain.musicchain_balance_mccc,
    MusicChain.musicchain_balance_gas,
    MusicChain.musicchain_balance_fuel,
    MusicChain.musicchain_balance_itc
    ).first()
    if musicchain:
        total_balance = (
            musicchain.musicchain_balance_mccc +
            musicchain.musicchain_balance_itc +
            musicchain.musicchain_balance_gas +
            musicchain.musicchain_balance_fuel
        )
        musicchain_balance = {
            'total_balance': total_balance,
            'mccc_balance': musicchain.musicchain_balance_mccc,
            'itc_balance': musicchain.musicchain_balance_itc,
            'gas_balance': musicchain.musicchain_balance_gas,
            'fuel_balance': musicchain.musicchain_balance_fuel
        }
    else:
        musicchain_balance = {
            'total_balance': 0.0,
            'mccc_balance': 0.0,
            'itc_balance': 0.0,
            'gas_balance': 0.0,
            'fuel_balance': 0.0
        }

    # Aggregate track and sender data
    track_data_r = db.session.query(
        MusicChainLog.track_id,
        func.sum(MusicChainLog.fuel_delta).label('track_fuel_gain'),
        func.sum(MusicChainLog.gas_delta).label('track_gas_loss'),
        func.sum(MusicChainLog.mccc_delta).label('track_mccc_gain')
    ).group_by(MusicChainLog.track_id).all()

    sender_data = db.session.query(
        MusicChainLog.user_id,
        MusicChainLog.track_id,
        func.sum(MusicChainLog.fuel_delta).label('sender_fuel_loss'),
        func.sum(MusicChainLog.gas_delta).label('sender_gas_gain'),
        func.sum(MusicChainLog.mccc_delta).label('sender_mccc_gain')
    ).group_by(MusicChainLog.user_id, MusicChainLog.track_id).all()

    # 🔥 What was burned into the MusicChain (sum of deltas going to chain)
    musicchain_burned_resources = db.session.query(
        func.sum(MusicChainLog.fuel_delta).label('burned_fuel'),
        func.sum(MusicChainLog.gas_delta).label('burned_gas'),
        func.sum(MusicChainLog.mccc_delta).label('burned_mccc')
    ).filter(
        MusicChainLog.reason == 'burned_listening_passive_resource'  # Adjust if needed
    ).first()

    burned_resources = {
        'fuel': round(musicchain_burned_resources.burned_fuel or 0.0, 10),
        'gas': round(musicchain_burned_resources.burned_gas or 0.0, 10),
        'mccc': round(musicchain_burned_resources.burned_mccc or 0.0, 10),
        'total': round(
            (musicchain_burned_resources.burned_fuel or 0.0) +
            (musicchain_burned_resources.burned_gas or 0.0) +
            (musicchain_burned_resources.burned_mccc or 0.0), 10
        )
    }

    # Process tracks data
    tracks_data = []
    for row in recent_tracks:
        if row.listened_at is None:
            listened_at_formatted = "-"
        elif isinstance(row.listened_at, str):
            listened_at_formatted = datetime.strptime(row.listened_at, '%Y-%m-%d %H:%M:%S').strftime('%Y-%m-%d %H:%M:%S')
        else:
            listened_at_formatted = row.listened_at.strftime('%Y-%m-%d %H:%M:%S')

        listener_user = User.query.filter_by(username=row.listener_username).first()
        artist_user = User.query.filter_by(username=row.artist_username).first()

        listener_icon = artist_icon = ""
        if listener_user:
            update_user_tier(listener_user)
            listener_icon = TIER_ICONS.get(listener_user.tier, "")
        if artist_user:
            update_user_tier(artist_user)
            artist_icon = TIER_ICONS.get(artist_user.tier, "")

        user_fuel_balance = 0.0
        user_gas_balance = 0.0
        user_mccc_balance = 0.0

        artist_fuel_balance = 0.0
        artist_gas_balance = 0.0
        artist_mccc_balance = 0.0

        for sender in sender_data:
            if sender.user_id == row.user_id and sender.track_id == row.track_id:
                user_fuel_balance += sender.sender_fuel_loss
                user_gas_balance += sender.sender_gas_gain
                user_mccc_balance += sender.sender_mccc_gain

        for track_balance in track_data_r:
            if track_balance.track_id == row.track_id:
                artist_fuel_balance += track_balance.track_fuel_gain
                artist_gas_balance += track_balance.track_gas_loss
                artist_mccc_balance += track_balance.track_mccc_gain

        musicchain_fuel_balance = 0.0
        musicchain_gas_balance = 0.0
        musicchain_mccc_balance = 0.0

                # Real per-second reward rates
        mccc_per_sec_listener = 0.0000003521316
        mccc_per_sec_creator = 0.00000000361
        mccc_per_sec_chain = 0.00000000301

        fuel_per_sec_listener = -0.0000007
        fuel_per_sec_creator = 0.0000000045313
        fuel_per_sec_chain = 0.0000000274

        gas_per_sec_listener = 0.0000003
        gas_per_sec_creator = -0.0000000131
        gas_per_sec_chain = 0.0000000381

        total_listener_rewards = {'mccc': 0.0000003521316, 'fuel': -0.0000007, 'gas': 0.0000003}
        total_artist_rewards = {'mccc': 0.00000000361, 'fuel': 0.0000000045313, 'gas': -0.0000000131}

        playtime = row.user_given_playtime_specific_track  # assign first

        rewards = {
            'listener': {
                'mccc': round(playtime * mccc_per_sec_listener, 10),
                'gas': round(playtime * gas_per_sec_listener, 10),
                'fuel': round(playtime * fuel_per_sec_listener, 10)
            },
            'creator': {
                'mccc': round(playtime * mccc_per_sec_creator, 10),
                'gas': round(playtime * gas_per_sec_creator, 10),
                'fuel': round(playtime * fuel_per_sec_creator, 10)
            },
            'musicchain': {
                'mccc': round(playtime * mccc_per_sec_chain, 10),
                'gas': round(playtime * gas_per_sec_chain, 10),
                'fuel': round(playtime * fuel_per_sec_chain, 10)
            }
        }

        # Sum totals:
        for resource in ['mccc', 'fuel', 'gas']:
            total_listener_rewards[resource] += rewards['listener'][resource]
            total_artist_rewards[resource] += rewards['creator'][resource]

            # Apply accurate reward calculation
            rewards2 = {
                'listener': {
                    'mccc': round(playtime * mccc_per_sec_listener, 10),
                    'gas': round(playtime * gas_per_sec_listener, 10),
                    'fuel': round(playtime * fuel_per_sec_listener, 10)
                },
                'creator': {
                    'mccc': round(playtime * mccc_per_sec_creator, 10),
                    'gas': round(playtime * gas_per_sec_creator, 10),
                    'fuel': round(playtime * fuel_per_sec_creator, 10)
                },
                'musicchain': {
                    'mccc': round(playtime * mccc_per_sec_chain, 10),
                    'gas': round(playtime * gas_per_sec_chain, 10),
                    'fuel': round(playtime * fuel_per_sec_chain, 10)
                }
            }

        # After your loop, you have raw sums:
        total_rewards = {
            'listener': total_listener_rewards,
            'artist': total_artist_rewards,
        }

        tracks_data.append({
            'track_id': row.track_id,
            'trackname': row.trackname,
            'genre': row.genre,
            'listenings_count': row.total_listenings,
            'playtime': row.total_playtime,
            'total_listenings': row.total_listenings,
            'total_playtime': row.total_playtime,
            'artist_username': row.artist_username,
            'listener_username': row.listener_username,
            'listened_at': listened_at_formatted,
            'user_given_listening_specific_track': row.user_given_listening_specific_track,
            'user_given_playtime_specific_track': playtime,
            'user_total_given_listenings': row.user_total_given_listenings,
            'user_total_given_playtime': row.user_total_given_playtime,
            'listener_icon': listener_icon,
            'artist_icon': artist_icon,
            'user_fuel_balance': user_fuel_balance,
            'user_gas_balance': user_gas_balance,
            'user_mccc_balance': user_mccc_balance,
            'artist_fuel_balance': artist_fuel_balance,
            'artist_gas_balance': artist_gas_balance,
            'artist_mccc_balance': artist_mccc_balance,
            'rewards': rewards,
            'rewards2': rewards2,
            'musicchain_fuel_balance': musicchain_fuel_balance,
            'musicchain_gas_balance': musicchain_gas_balance,
            'musicchain_mccc_balance': musicchain_mccc_balance,
            'musicchain_notes': musicchain_user_data.notes if musicchain_user_data else "",
        })

    return render_template(
        "musicchain.html",
        title=title,
        user=user,
        guest=guest,
        user_status=user_status,
        track=track,
        tracks_data=tracks_data,
        musicchain_balance=musicchain_balance,
        search_query=search_query,
        filter_by=filter_by,
        burned_resources=burned_resources,
        total_rewards=total_rewards,
    )

@app.route("/tracks/", methods=["GET"])
@login_required
def tracks():
    title = "Your Tracks"
    trackname = request.args.get('trackname')
    
    # Retrieve tracks data, track IDs, and user ID, pass the current user's ID
    tracks_data, track_ids, user_id = fetch_tracks_data(current_user.id)
    
    # Add default values for missing data
    for track in tracks_data:
        if not track.get('genre'):  # Access 'genre' using the dictionary key
            track['genre'] = 'Unknown Genre'  # Set default genre if missing
    
    # Get user status from the session
    user_status = session.get('user_status')
    
    # Fetch users with tracks using explicit onclause
    users_with_tracks = db.session.query(User).join(Track, Track.user_id == User.id).distinct().all()
    
    # Render the template with processed data
    return render_template(
        'tracks.html',
        title=title,
        user=current_user,
        user_status=user_status,
        tracks_data=tracks_data,
        track_ids=track_ids,
        user_id=user_id,
        trackname=trackname,
        users=users_with_tracks
    )


@app.route("/get_tracks", methods=["GET"])
@login_required
def get_tracks():
    # Call get_tracks_data to retrieve tracks data, track IDs, and user ID
    tracks_data, track_ids, user_id = fetch_tracks_data(current_user.id)

    # Return the tracks data as a JSON response
    return jsonify(tracks_data=tracks_data, track_ids=track_ids, user_id=user_id)

from sqlalchemy.exc import IntegrityError

# Set up logging
logger = logging.getLogger(__name__)

def process_pinteraction(sender, receiver, interaction_type):
    """
    Handles the outcome of a PIA (personal interaction) between users.
    Applies fuel/gas transfers, burns, and logs the interaction.
    """
    # 1. Check sender fuel
    if sender.fuel_balance < FUEL_COST_SENDER:
        raise ValueError("Sender has insufficient Fuel.")

    # 2. Split interaction value
    total_value = INTERACTION_VALUE
    active_fuel_gain = total_value * FUEL_SHARE_ACTIVE
    active_gas_gain = total_value * GAS_SHARE_ACTIVE
    passive_gas_gain = total_value * GAS_SHARE_PASSIVE
    passive_fuel_gain = total_value * FUEL_SHARE_PASSIVE

    # 3. Apply balances
    sender.fuel_balance -= FUEL_COST_SENDER
    sender.fuel_balance += active_fuel_gain
    sender.gas_balance += active_gas_gain

    receiver.fuel_balance += passive_fuel_gain
    receiver.gas_balance += passive_gas_gain
    receiver.gas_balance -= GAS_COST_RECEIVER  # Receiver pays small gas fee

    # 4. Burn into MusicChain totals
    musicchain = MusicChain.query.first()
    if musicchain:
        musicchain.total_burned_fuel += BURN_RATE_FUEL
        musicchain.total_burned_gas += BURN_RATE_GAS

    # 5. Log interaction
    db.session.add(PInteraction(
        user_id=sender.id,
        target_user_id=receiver.id,
        interaction_type=interaction_type,
        timestamp=datetime.utcnow()
    ))

    db.session.commit()

def process_tinteraction(sender, receiver, interaction_type):
    """
    Handles the outcome of a TIA (transaction interaction) between users.
    Applies fuel/gas transfers, burns, and logs the interaction.
    """
    # 1. Check sender fuel
    if sender.fuel_balance < FUEL_COST_SENDER:
        raise ValueError("Sender has insufficient Fuel.")

    # 2. Split interaction value
    total_value = INTERACTION_VALUE
    active_fuel_gain = total_value * FUEL_SHARE_ACTIVE
    active_gas_gain = total_value * GAS_SHARE_ACTIVE
    passive_gas_gain = total_value * GAS_SHARE_PASSIVE
    passive_fuel_gain = total_value * FUEL_SHARE_PASSIVE

    # 3. Apply balances
    sender.fuel_balance -= FUEL_COST_SENDER
    sender.fuel_balance += active_fuel_gain
    sender.gas_balance += active_gas_gain

    receiver.fuel_balance += passive_fuel_gain
    receiver.gas_balance += passive_gas_gain
    receiver.gas_balance -= GAS_COST_RECEIVER  # Receiver pays small gas fee

    # 4. Burn into MusicChain totals
    musicchain = MusicChain.query.first()
    if musicchain:
        musicchain.total_burned_fuel += BURN_RATE_FUEL
        musicchain.total_burned_gas += BURN_RATE_GAS

    # 5. Log interaction
    db.session.add(TInteraction(
        user_id=sender.id,
        target_user_id=receiver.id,
        interaction_type=interaction_type,
        timestamp=datetime.utcnow()
    ))

    db.session.commit()

@app.route('/pinteraction/<string:interaction_type>', methods=['POST'])
@app.route('/pinteraction/<string:interaction_type>/<int:user_id>', methods=['POST'])
@requires_min_resources(min_fuel=-0.03, min_gas=-0.03, min_mccc=-0.03)
@login_required
def pinteraction_user_route(interaction_type, user_id=None):
    from decimal import Decimal
    from sqlalchemy import and_
    from datetime import datetime, timedelta, timezone
    import json

    valid_interactions = {
        'stalk', 'hugg', 'promote', 'favourite', 'inspire',
        'mentor', 'send_gift', 'propose_trade', 'collab_request', 'remix_request',
        'harmonie', 'peek', 'mindblown'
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

    target_user = db.session.get(User, user_id)
    if not target_user:
        return jsonify({'error': 'Target user not found'}), 404

    if (current_user.fuel_balance or 0) <= 0.0035:
        return jsonify({'error': 'Not enough FUEL available'}), 400

    if (target_user.gas_balance or 0) <= 0.0028:
        return jsonify({'error': 'Creator has not enough GAS available'}), 400

    existing = db.session.query(PInteraction).filter_by(
        user_id=current_user.id,
        target_user_id=user_id,
        interaction_type=interaction_type
    ).first()
    if existing:
        return jsonify({'error': f'Already doing this {interaction_type}.'}), 400

    if current_user.pinteraction_balance <= 0:
        return jsonify({'error': 'Not enough pinteractions available'}), 400

    # Deduct balance and create interaction record
    current_user.pinteraction_balance -= 1
    new_interaction = PInteraction(
        user_id=current_user.id,
        target_user_id=user_id,
        interaction_type=interaction_type,
        timestamp=datetime.utcnow()
    )
    db.session.add(new_interaction)

    # === Reward logic ===
    INTERACTION_VALUE = Decimal("0.013")
    BURN_RATE = Decimal("0.18")

    ACTIVE_FUEL_SHARE = Decimal("0.331")
    ACTIVE_GAS_SHARE = Decimal("0.113")
    PASSIVE_GAS_SHARE = Decimal("0.264")
    PASSIVE_FUEL_SHARE = Decimal("0.111")
    PASSIVE_MCCC_GAIN_MUSICCHAIN = Decimal("0.0131")

    ACTIVE_MCCC_GAIN = Decimal("0.00023")
    PASSIVE_MCCC_GAIN = Decimal("0.00016")

    burned = INTERACTION_VALUE * BURN_RATE
    remaining_value = INTERACTION_VALUE - burned

    fuel_active = remaining_value * ACTIVE_FUEL_SHARE
    gas_active = remaining_value * ACTIVE_GAS_SHARE
    fuel_passive = remaining_value * PASSIVE_FUEL_SHARE
    gas_passive = remaining_value * PASSIVE_GAS_SHARE

    burned_gas = burned * PASSIVE_GAS_SHARE
    burned_fuel = burned * PASSIVE_FUEL_SHARE
    burned_mccc = burned * PASSIVE_MCCC_GAIN_MUSICCHAIN

    PINTERACTION_REWARDS = {
        'stalk': {'mccc': 0.25, 'fuel': 0.031, 'gas': 0.13},
        'hugg': {'mccc': 0, 'fuel': 0.52, 'gas': 1.03},
        'promote': {'mccc': 0.025, 'fuel': 0, 'gas': 2.13},
        'collab_request': {'mccc': 0.0013, 'fuel': 2.13, 'gas': 0},
        'inspire': {'mccc': 0.5, 'fuel': 1.31, 'gas': 0.013},
        'propose_trade': {'mccc': 0.075, 'fuel': 0.075, 'gas': 0.075},
        'favourite': {'mccc': 0.025, 'fuel': 1.013, 'gas': 1.75},
        'mentor': {'mccc': 2.13, 'fuel': 1, 'gas': 1},
        'send_gift': {'mccc': 1, 'fuel': 1, 'gas': 1},
        'remix_request': {'mccc': 0.031, 'fuel': 0.025, 'gas': 0.876},
        'mindblown': {'mccc': 1.25, 'fuel': 2.31, 'gas': 3.1},
        'peek': {'mccc': 0.049, 'fuel': 0.021, 'gas': 0.043},
    }

    reward = PINTERACTION_REWARDS.get(interaction_type, {'mccc': 0, 'fuel': 0, 'gas': 0})
    if (
        (current_user.mccc_balance or 0) < reward['mccc'] or
        (current_user.fuel_balance or 0) < reward['fuel'] or
        (current_user.gas_balance or 0) < reward['gas']
    ):
        return jsonify({'error': 'Not enough resources to perform this interaction'}), 400

    # Apply balances
    current_user.fuel_balance -= reward['fuel']
    current_user.gas_balance -= reward['gas']
    current_user.mccc_balance -= reward['mccc']

    current_user.fuel_balance -= float(fuel_active)
    current_user.gas_balance += float(gas_active)
    current_user.mccc_balance += float(ACTIVE_MCCC_GAIN)

    target_user.fuel_balance += float(fuel_passive)
    target_user.gas_balance -= float(gas_passive)
    target_user.mccc_balance += float(PASSIVE_MCCC_GAIN)

    # MusicChain logs
    musicchain = db.session.query(MusicChain).first()
    if not musicchain:
        musicchain = MusicChain(
            musicchain_balance_gas=burned_gas,
            musicchain_balance_fuel=burned_fuel,
            musicchain_balance_mccc_musicchain=float(burned_mccc),
            musicchain_interaction=INTERACTION_VALUE
        )
        db.session.add(musicchain)
    else:
        musicchain.musicchain_balance_gas += float(burned_gas)
        musicchain.musicchain_balance_fuel += float(burned_fuel)
        musicchain.musicchain_balance_mccc += float(burned_mccc)
        musicchain.musicchain_interaction += float(INTERACTION_VALUE)

        db.session.add(MusicChainLog(
            user_id=current_user.id,
            fuel_delta=burned_fuel,
            gas_delta=burned_gas,
            mccc_delta=burned_mccc,
            reason='burned_PInteraction_passive_resource',
            timestamp=datetime.now(timezone.utc)
        ))

    # Notification
    try:
        group_key = f"profile_{target_user.id}_{interaction_type}"
        recent_window = datetime.utcnow() - timedelta(hours=12)
        existing_notif = Notification.query.filter(
            and_(
                Notification.user_id == target_user.id,
                Notification.group_key == group_key,
                Notification.timestamp >= recent_window,
                Notification.is_read == False
            )
        ).first()

        if existing_notif:
            existing_notif.count += 1
            existing_notif.timestamp = datetime.utcnow()
        else:
            db.session.add(Notification(
                user_id=target_user.id,
                notif_type=interaction_type,
                message=f"{emoji} {current_user.username} sent you the {interaction_type} PInteraction! {emoji}",
                message2=f"🔥 You received +{reward['mccc']} McCC, +{reward['fuel']} FUEL, +{reward['gas']} GAS.",
                group_key=group_key,
                timestamp=datetime.utcnow()
            ))
    except Exception as e:
        current_app.logger.error("Notification creation failed: %s", str(e))

    # 1. Create Transaction (not committed yet)
    tx = TransactionModel(
        from_user=current_user.id,
        to_user=target_user.id,
        track_id=None,
        amount=reward['mccc'],
        tx_type=f'pinteraction_{interaction_type}',
        user_id=current_user.id,
        data=json.dumps({
            'activist_fuel': float(fuel_active),
            'activist_gas': float(gas_active),
            'activist_mccc': float(ACTIVE_MCCC_GAIN),
            'creator_fuel': float(fuel_passive),
            'creator_gas': float(gas_passive),
            'creator_mccc': float(PASSIVE_MCCC_GAIN),
            'burned_fuel': float(burned_fuel),
            'burned_gas': float(burned_gas),
            'burned_mccc': float(burned_mccc),
            'FUEL': float(fuel_passive - fuel_active + burned_fuel),
            'GAS': float(gas_active - gas_passive + burned_gas),
            'McCC': 0.01349,
            'PIA': -1,
            'Present': {
                'P_FUEL': float(reward['fuel']),
                'P_GAS': float(reward['gas']),
                'P_McCC': float(reward['mccc']),
            },
            'interaction': interaction_type,
            'emoji': emoji
        }),
        timestamp=datetime.utcnow()
    )

    # 2. Create BlockchainBlock (in-memory only)
    new_block = BlockchainBlock(
        index=blockchain.get_last_block().index + 1,
        timestamp=datetime.utcnow(),
        transactions=[tx.to_dict()],
        previous_hash=BlockchainBlock.compute_hash(blockchain.get_last_block()),
        proof=blockchain.proof_of_work(blockchain.get_last_block().proof),
        block_type="interactions",
        creator_id=current_user.id
    )

    latest_block = db.session.query(BlockModel).order_by(BlockModel.index.desc()).first()
    new_index = latest_block.index + 1 if latest_block else 1

    # ✅ Manually compute and assign hash before using it in the DB model
    new_block.hash = BlockchainBlock.compute_hash(new_block)

    # 3. Add to in-memory chain
    blockchain.add_block(new_block)

    # 4. Create corresponding BlockModel
    block_model = BlockModel(
        timestamp=new_block.timestamp,
        previous_hash=new_block.previous_hash,
        proof=new_block.proof,
        block_type=new_block.block_type,
        creator_id=new_block.creator_id,
        data=json.dumps(new_block.to_dict())  # if applicable
    )
    block_model.index = new_index  # ✅ CORRECT
    block_model.hash = new_block.hash
    db.session.add(block_model)
    db.session.commit()  # 💥 Commit first so block_model.id is available

    # 5. Now assign block_id from DB-generated ID
    tx.block_id = block_model.id
    db.session.add(tx)

    # 6. Add to Pentapool + optional auto-mine
    if not hasattr(blockchain, "pentapool") or not isinstance(blockchain.pentapool, dict):
        blockchain.pentapool = {
            "listenings": [],
            "interactions": [],
            "generations": [],
            "trades": [],
            "shop": []
        }

    if hasattr(current_app.blockchain, 'try_auto_mine'):
        current_app.blockchain.try_auto_mine()

    db.session.commit()

    try:
        # --- Compute total resources for pseudo Pentablock ---
        total_mccc = 0.01349
        total_fuel = float(fuel_passive - fuel_active + burned_fuel)
        total_gas = float(gas_active - gas_passive + burned_gas)

        if total_mccc > 0 or total_fuel > 0 or total_gas > 0:
            pentablock_id = str(uuid4())  # new batch
            subblock_id = str(uuid4())    # unique per subblock

            # Save directly to DB
            i3_subblock = I3SubBlock(
                pentablock_id=block_model.id,   # string FK or UUID
                mc_used=total_mccc,
                fuel_used=total_fuel,
                gas_used=total_gas,
                meta={
                    "interaction_type": interaction_type,
                    "user_id": current_user.id,
                    "target_user_id": target_user.id,
                    "PIA": -1,
                    "TIA": 0,
                    "timestamp": datetime.utcnow().isoformat(),
                    "emoji": emoji,
                    "source": "pinteraction"
                }
            )

            db.session.add(i3_subblock)
            db.session.commit()

            # Push into pipeline
            process_mined_pentablock(pentablock_id)

            app.logger.info(
                f"✅ PInteraction subblock saved: "
                f"SubBlockID={subblock_id}, PentablockID={pentablock_id}, "
                f"McCC={total_mccc}, FUEL={total_fuel}, GAS={total_gas}"
            )

    except Exception as e:
        app.logger.exception(f"Failed to feed PInteraction into i3 pipeline: {e}")

    return jsonify({
        'success': True,
        'message': f'{emoji} {interaction_type.capitalize()} interaction sent!',
        'interaction_count': db.session.query(PInteraction).filter_by(
            user_id=current_user.id,
            interaction_type=interaction_type
        ).count(),
        'new_balance': current_user.pinteraction_balance,
        'target_user_id': user_id
    }), 200


from decimal import Decimal
from datetime import datetime

@app.route('/tracks')
@login_required
def show_tracks():
    tracks = db.session.query(Track).all()

    liked_track_ids = {tid for (tid,) in db.session.query(UserLike.track_id).filter_by(user_id=current_user.id).all()}
    reposted_track_ids = {tid for (tid,) in db.session.query(UserRepost.track_id).filter_by(user_id=current_user.id).all()}
    followed_track_ids = {tid for (tid,) in db.session.query(UserFollow.track_id).filter_by(user_id=current_user.id).all()}
    downloaded_track_ids = {tid for (tid,) in db.session.query(UserDownload.track_id).filter_by(user_id=current_user.id).all()}
    commented_track_ids = {tid for (tid,) in db.session.query(UserComment.track_id).filter_by(user_id=current_user.id).all()}

    track_list = []
    for track in tracks:
        actions = []
        if track.id in liked_track_ids:
            actions.append('liked')
        if track.id in reposted_track_ids:
            actions.append('reposted')
        if track.id in followed_track_ids:
            actions.append('followed')
        if track.id in downloaded_track_ids:
            actions.append('downloaded')
        if track.id in commented_track_ids:
            actions.append('commented')

        track_list.append({
            'id': track.id,
            'actions': actions,
            # add other track info as needed
        })

    return render_template('tracks.html', tracks=track_list)

@app.route('/like_track', methods=['POST'])
@app.route('/like/<int:track_id>', methods=['POST'])
@requires_min_resources(min_fuel=-0.03, min_gas=-0.03, min_mccc=-0.03)
@login_required
def like_track(track_id=None):
    try:
        # Get track_id from JSON, form, or URL param
        if track_id is None:
            if request.is_json:
                data = request.get_json()
                track_id = data.get('track_id')
            else:
                track_id = request.form.get('track_id')

        if not track_id:
            return jsonify({'error': 'Track ID is required'}), 400

        track = db.session.get(Track, track_id)
        if not track:
            return jsonify({'error': 'Track not found'}), 404

        if track.user_id == current_user.id:
            flash('⚠️ Cannot like your own Track.', 'warning')
            return jsonify({'error': 'Cannot like your own Track'}), 400

        # Check user balances
        if current_user.tinteraction_balance <= 0:
            flash('⚠️ Not enough TInteractions available.', 'warning')
            return jsonify({'error': 'Not enough TInteractions available'}), 400

        if current_user.fuel_balance <= 0.0085:
            flash('⚠️ Not enough FUEL available.', 'warning')
            return jsonify({'error': 'Not enough FUEL available'}), 400

        if (track.user.gas_balance or 0) <= 0.0028:
            flash('⚠️ Creator has not enough GAS available.', 'warning')
            return jsonify({'error': 'Creator has not enough GAS available'}), 400

        # Prevent duplicate likes
        existing_like = db.session.query(UserLike).filter_by(user_id=current_user.id, track_id=track_id).first()
        if existing_like:
            return jsonify({'error': 'Already liked'}), 400

        INTERACTION_FUEL_COST = Decimal("0.0050")
        BURN_RATE = Decimal("0.18")
        MUSICCHAIN_TIA_MCCC_GEN = Decimal("0.000076")

        ACTIVE_FUEL_SHARE = Decimal("0.331")
        ACTIVE_GAS_SHARE = Decimal("0.113")
        PASSIVE_GAS_SHARE = Decimal("0.264")
        PASSIVE_FUEL_SHARE = Decimal("0.111")

        if current_user.fuel_balance is None or current_user.fuel_balance < float(INTERACTION_FUEL_COST):
            flash('⚠️ Not enough FUEL to like this Track.', 'warning')
            return jsonify({'error': 'Not enough FUEL to like this track'}), 400

        # Deduct FUEL cost
        current_user.fuel_balance -= float(INTERACTION_FUEL_COST)

        # Record like
        db.session.add(UserLike(user_id=current_user.id, track_id=track_id))
        db.session.add(TrackLikenings(user_id=current_user.id, track_id=track_id, timestamp=datetime.utcnow()))

        track.like_count = (track.like_count or 0) + 1

        # Rewards calculation
        burned = INTERACTION_FUEL_COST * BURN_RATE
        remaining_value = INTERACTION_FUEL_COST - burned

        fuel_active = remaining_value * ACTIVE_FUEL_SHARE
        gas_active = remaining_value * ACTIVE_GAS_SHARE
        fuel_passive = remaining_value * PASSIVE_FUEL_SHARE
        gas_passive = remaining_value * PASSIVE_GAS_SHARE

        # Sender reward changes
        current_user.fuel_balance -= float(fuel_active)
        current_user.gas_balance = (current_user.gas_balance or 0) + float(gas_active)

        # Receiver reward changes
        target_user = db.session.get(User, track.user_id)
        if not target_user:
            return jsonify({'error': 'Target user not found'}), 404

        target_user.fuel_balance = (target_user.fuel_balance or 0) + float(fuel_passive)
        target_user.gas_balance = (target_user.gas_balance or 0) - float(gas_passive)

        # MusicChain burn updates
        burned_gas = burned * PASSIVE_GAS_SHARE
        burned_fuel = burned * PASSIVE_FUEL_SHARE

        reward = {
            'fuel': float(fuel_active + fuel_passive),
            'gas': float(gas_active - gas_passive)
        }

        musicchain = db.session.query(MusicChain).first()
        if not musicchain:
            musicchain = MusicChain(
                musicchain_balance_gas=burned_gas,
                musicchain_balance_fuel=burned_fuel,
                musicchain_interaction=float(INTERACTION_FUEL_COST),
                musicchain_balance_mccc=float(MUSICCHAIN_TIA_MCCC_GEN),
            )
            db.session.add(musicchain)
        else:
            musicchain.musicchain_balance_gas = (musicchain.musicchain_balance_gas or 0) + float(burned_gas)
            musicchain.musicchain_balance_fuel = (musicchain.musicchain_balance_fuel or 0) + float(burned_fuel)
            musicchain.musicchain_interaction = (musicchain.musicchain_interaction or 0.0) + float(INTERACTION_FUEL_COST)
            musicchain.musicchain_balance_mccc = (musicchain.musicchain_balance_mccc or 0) + float(MUSICCHAIN_TIA_MCCC_GEN)
        
        # 🔥 Log only the burned amounts into MusicChain
        musicchain_log = MusicChainLog(
            user_id=current_user.id,
            track_id=track_id,
            fuel_delta=burned_fuel,
            gas_delta=burned_gas,
            mccc_delta=MUSICCHAIN_TIA_MCCC_GEN,
            reason='burned_TInteraction_passive_resource',
            timestamp=datetime.now(timezone.utc)
        )
        db.session.add(musicchain_log)

        user = track.user  # Assuming relationship exists; else use User.query.get(track.user_id)

        if user is None:
            return jsonify(success=False, message="User not found"), 404

        if user.id != current_user.id:  # compare actual IDs
            recent_notification = Notification.query.filter_by(
                user_id=track.user_id,
                track_id=track.id,
                notif_type='liked'
            ).order_by(Notification.timestamp.desc()).first()

            if not recent_notification or (datetime.utcnow() - recent_notification.timestamp).total_seconds() > 600:
                create_notification(
                    user_id=track.user_id,
                    track_id=track.id,
                    notif_type='liked',
                    message=f"💖 {current_user.username} liked your Track '{track.title}' for now a Total of {track.like_count} Likes! 💖",
                    message2=f"🔥 You, {user.username} received +0.00016 McCC 🤑💎 & +0.00620 FUEL ⛽ but lost -0.00280 GAS 🛢️ because your Track was liked. 🔥"
                )

        db.session.commit()

        # Optionally: get updated liked track IDs for current user
        liked_track_ids = [tid for (tid,) in db.session.query(UserLike.track_id).filter_by(user_id=current_user.id).all()]

        # Log the like interaction
        new_tinteraction = TInteraction(
            user_id=user.id,
            track_id=track_id,
            interaction_type='like',
            timestamp=datetime.utcnow()
        )
        db.session.add(new_tinteraction)
        db.session.commit()

        flash(
            f"You Liked 💖  "
            f"-1 TIA & -{INTERACTION_FUEL_COST} FUEL to {target_user.username} ~ "
            f"You gained +{gas_active:.4f} GAS & +0.00023 McCC but lost -{fuel_active:.4f} FUEL ~ "
            f"{target_user.username} gained +{float(fuel_passive):.4f} FUEL & +0.00016 McCC but lost -{float(gas_passive):.4f} GAS ~ "
            f"Burned into MusicChain: {burned_fuel:.4f} FUEL, {burned_gas:.4f} GAS, {MUSICCHAIN_TIA_MCCC_GEN:.6f} McCC",
            "success"
        )

        target_user = track.user  # ✅ Get the owner of the track

        # 1. Create Transaction (not committed yet)
        tx = TransactionModel(
            from_user=current_user.id,
            to_user=target_user.id,
            track_id=track.id,
            amount='0.00016',
            tx_type=f'tinteraction_like',
            user_id=current_user.id,
            data=json.dumps({
                'activist_fuel': float(fuel_active),
                'activist_gas': float(gas_active),
                'activist_mccc': 0.00016,
                'creator_fuel': float(fuel_passive),
                'creator_gas': float(gas_passive),
                'creator_mccc': 0.00023,
                'burned_fuel': float(burned_fuel),
                'burned_gas': float(burned_gas),
                'burned_mccc': float(MUSICCHAIN_TIA_MCCC_GEN),
                'FUEL': reward['fuel'],
                'GAS': reward['gas'],
                'McCC': 0.000466,
                'TIA': -1,
                'interaction': 'like',
                'emoji': '💖'
            }),
            timestamp=datetime.utcnow()
        )

        # 2. Create BlockchainBlock (in-memory only)
        new_block = BlockchainBlock(
            index=blockchain.get_last_block().index + 1,
            timestamp=datetime.utcnow(),
            transactions=[tx.to_dict()],
            previous_hash=BlockchainBlock.compute_hash(blockchain.get_last_block()),
            proof=blockchain.proof_of_work(blockchain.get_last_block().proof),
            block_type="interactions",
            creator_id=current_user.id
        )

        latest_block = db.session.query(BlockModel).order_by(BlockModel.index.desc()).first()
        new_index = latest_block.index + 1 if latest_block else 1

        # ✅ Manually compute and assign hash before using it in the DB model
        new_block.hash = BlockchainBlock.compute_hash(new_block)

        # 3. Add to in-memory chain
        blockchain.add_block(new_block)

        # 4. Create corresponding BlockModel
        block_model = BlockModel(
            timestamp=new_block.timestamp,
            previous_hash=new_block.previous_hash,
            proof=new_block.proof,
            block_type=new_block.block_type,
            creator_id=new_block.creator_id,
            data=json.dumps(new_block.to_dict())  # if applicable
        )
        block_model.index = new_index  # ✅ CORRECT
        block_model.hash = new_block.hash
        db.session.add(block_model)
        db.session.commit()  # 💥 Commit first so block_model.id is available

        # 5. Now assign block_id from DB-generated ID
        tx.block_id = block_model.id
        db.session.add(tx)

        # 6. Add to Pentapool + optional auto-mine
        if not hasattr(blockchain, "pentapool") or not isinstance(blockchain.pentapool, dict):
            blockchain.pentapool = {
                "listenings": [],
                "interactions": [],
                "generations": [],
                "trades": [],
                "shop": []
            }

        db.session.commit()

        if hasattr(current_app.blockchain, 'try_auto_mine'):
            mined_block = current_app.blockchain.try_auto_mine()
            if mined_block:
                process_mined_pentablock(mined_block)
                app.logger.info(f"✅ Processed like Pentablock {mined_block.id} into ITC blockchain.")

        db.session.commit()

        app.logger.info(f"[TInteraction] Like transaction added to pentapool for track {track.id}")
        app.logger.info(f"[TInteraction] Pentapool size: {len(blockchain.pentapool['interactions'])}")

        try:
            # --- Compute total resources for pseudo Pentablock ---
            total_mccc = MUSICCHAIN_TIA_MCCC_GEN + Decimal("0.00039")
            total_fuel = float(fuel_passive - fuel_active + burned_fuel)
            total_gas = float(gas_active - gas_passive + burned_gas)

            if total_mccc > 0 or total_fuel > 0 or total_gas > 0:
                pentablock_id = str(uuid4())  # new batch
                subblock_id = str(uuid4())    # unique per subblock

                # Save directly to DB
                i3_subblock = I3SubBlock(
                    pentablock_id=block_model.id,   # string FK or UUID
                    mc_used=total_mccc,
                    fuel_used=total_fuel,
                    gas_used=total_gas,
                    meta={
                        "interaction_type": "like",
                        "user_id": current_user.id,
                        "target_user_id": target_user.id,
                        "PIA": 0,
                        "TIA": -1,
                        "timestamp": datetime.utcnow().isoformat(),
                        "emoji": '💖',
                        "source": "tinteraction"
                    }
                )

                db.session.add(i3_subblock)
                db.session.commit()

                # Push into pipeline
                process_mined_pentablock(pentablock_id)

                app.logger.info(
                    f"✅ TInteraction subblock saved: "
                    f"SubBlockID={subblock_id}, PentablockID={pentablock_id}, "
                    f"McCC={total_mccc}, FUEL={total_fuel}, GAS={total_gas}"
                )

        except Exception as e:
            app.logger.exception(f"Failed to feed TInteraction into i3 pipeline: {e}")

        return jsonify({
            'status': 'Liked',
            'message': f'Liked',
            'like_count': track.like_count,
            'fuel_spent': float(INTERACTION_FUEL_COST),
            'fuel_remaining': float(current_user.fuel_balance),
            'musicchain': {
                'balance_fuel': float(musicchain.musicchain_balance_fuel),
                'balance_gas': float(musicchain.musicchain_balance_gas),
                'interaction': float(musicchain.musicchain_interaction),
                'generation': float(musicchain.musicchain_generation or 0.0)
            },
            'rewards': {
                'burned': {
                    'total': float(burned),
                    'fuel': float(burned_fuel),
                    'gas': float(burned_gas)
                },
                'active_sender': {
                    'fuel': float(fuel_active),
                    'gas': float(gas_active)
                },
                'passive_receiver': {
                    'fuel': float(fuel_passive),
                    'gas': float(gas_passive),
                    'receiver': target_user.username
                }
            },
            # This helps frontend update UI dynamically if needed
            'user_liked_track_ids': liked_track_ids
        }), 200

    except Exception as e:
        import traceback
        tb_str = traceback.format_exc()
        app.logger.error(f'Like error: {str(e)}\n{tb_str}')
        db.session.rollback()
        return jsonify({'error': 'An error occurred while liking the track'}), 500


@app.route('/repost_track', methods=['POST'])
@requires_min_resources(min_fuel=-0.03, min_gas=-0.03, min_mccc=-0.03)
@login_required
def repost_track():
    from decimal import Decimal
    from datetime import datetime
    import traceback

    try:
        data = request.get_json()
        track_id = data.get('track_id')
        if not track_id:
            return jsonify({'error': 'Track ID is required'}), 400

        track = db.session.get(Track, track_id)
        if not track:
            return jsonify({'error': 'Track not found'}), 404
        
        if track.user_id == current_user.id:
            flash('⚠️ Cannot boost your own Track.', 'warning')
            return jsonify({'error': 'Cannot boost your own Track'}), 400

        # Validate balances
        if current_user.tinteraction_balance <= 0:
            flash('⚠️ Not enough TIAs available to perform this interaction.', 'warning')
            return jsonify({'error': 'Not enough tinteractions available'}), 400

        if current_user.fuel_balance <= 0.0035:
            flash('⚠️ Not enough FUEL available to perform this interaction.', 'warning')
            return jsonify({'error': 'Not enough FUEL available'}), 400

        if current_user.gas_balance <= 0.0038:
            flash('⚠️ Not enough GAS available to perform this interaction.', 'warning')
            return jsonify({'error': 'Not enough GAS available'}), 400

        if (track.user.gas_balance or 0) <= 0.0028:
            flash('⚠️ The creator does not have enough GAS to receive this interaction.', 'warning')
            return jsonify({'error': 'Creator has not enough GAS available'}), 400

        user_id = current_user.id
        track_owner = track.user

        result = handle_reposts(track_id, user_id)
        if result.get('status') == 'error':
            return jsonify({'error': result.get('message')}), 400

        INTERACTION_GAS_COST = Decimal("0.0050")
        SPENT_AMOUNT = Decimal("0.025")  # fixed amount spent per repost
        MUSICCHAIN_TIA_MCCC_GEN = Decimal("0.000076")

        # Reward shares
        ACTIVE_FUEL_SHARE = Decimal("0.331")
        ACTIVE_GAS_SHARE = Decimal("0.113")
        PASSIVE_GAS_SHARE = Decimal("0.264")
        PASSIVE_FUEL_SHARE = Decimal("0.111")
        BURNED_SHARE = Decimal("0.05")

        # Active rewards (to reposting user)
        reward_fuel = SPENT_AMOUNT * ACTIVE_FUEL_SHARE
        reward_gas = SPENT_AMOUNT * ACTIVE_GAS_SHARE

        # Passive rewards (to track owner)
        reward_fuel_passive = SPENT_AMOUNT * PASSIVE_FUEL_SHARE
        reward_gas_passive = SPENT_AMOUNT * PASSIVE_GAS_SHARE

        # Burned portion
        burned_fuel = SPENT_AMOUNT * BURNED_SHARE
        burned_gas = SPENT_AMOUNT * BURNED_SHARE
        burned_amount = burned_fuel + burned_gas

        # Deduct balances from current user
        current_user.tinteraction_balance -= 1
        current_user.gas_balance -= float(INTERACTION_GAS_COST)

        # Apply active rewards
        current_user.fuel_balance = (current_user.fuel_balance or 0) - float(reward_fuel)
        current_user.gas_balance = (current_user.gas_balance or 0) + float(reward_gas)

        reward = {
            'fuel': float(reward_fuel + reward_fuel_passive),
            'gas': float(reward_gas - reward_gas_passive)
        }

        # Apply passive rewards (if not self)
        if track_owner.id != current_user.id:
            track_owner.fuel_balance = (track_owner.fuel_balance or 0) + float(reward_fuel_passive)
            track_owner.gas_balance = (track_owner.gas_balance or 0) + float(reward_gas_passive)

        # Burn into MusicChain
        musicchain = db.session.query(MusicChain).first()
        if not musicchain:
            musicchain = MusicChain(
                musicchain_balance_gas=float(burned_gas),
                musicchain_balance_fuel=float(burned_fuel),
                musicchain_balance_mccc=float(MUSICCHAIN_TIA_MCCC_GEN),
                musicchain_interaction=float(SPENT_AMOUNT)
            )
            db.session.add(musicchain)
        else:
            musicchain.musicchain_balance_gas = (musicchain.musicchain_balance_gas or 0) + float(burned_gas)
            musicchain.musicchain_balance_fuel = (musicchain.musicchain_balance_fuel or 0) + float(burned_fuel)
            musicchain.musicchain_balance_mccc = (musicchain.musicchain_balance_mccc or 0) + float(MUSICCHAIN_TIA_MCCC_GEN)
            musicchain.musicchain_interaction = (musicchain.musicchain_interaction or 0) + float(SPENT_AMOUNT)

            # 🔥 Log only the burned amounts into MusicChain
            musicchain_log = MusicChainLog(
                user_id=current_user.id,
                track_id=track_id,
                fuel_delta=burned_fuel,
                gas_delta=burned_gas,
                mccc_delta=MUSICCHAIN_TIA_MCCC_GEN,
                reason='burned_TInteraction_passive_resource',
                timestamp=datetime.now(timezone.utc)
            )
            db.session.add(musicchain_log)

        user = track.user  # Assuming relationship exists; else use User.query.get(track.user_id)

        if user is None:
            return jsonify(success=False, message="User not found"), 404

        if user.id != current_user.id:  # compare actual IDs
            recent_notification = Notification.query.filter_by(
                user_id=track.user_id,
                track_id=track.id,
                notif_type='boosted'
            ).order_by(Notification.timestamp.desc()).first()

            if not recent_notification or (datetime.utcnow() - recent_notification.timestamp).total_seconds() > 600:
                create_notification(
                    user_id=track.user_id,
                    track_id=track.id,
                    notif_type='boosted',
                    message=f"🔋 {current_user.username} boosted your Track '{track.title}' for now a Total of {track.repost_count} Boosts! 🔋",
                    message2=f"🔥 You, {user.username} received +0.00016 McCC 🤑💎, +0.00120 FUEL ⛽ & +0.00220 GAS 🛢️ because your Track was boosted. 🔥"
                )

        # Log the repost interaction
        new_tinteraction = TInteraction(
            user_id=user_id,
            track_id=track_id,
            interaction_type='boost',
            timestamp=datetime.utcnow()
        )
        db.session.add(new_tinteraction)
        db.session.commit()

        flash(
            f"You Boosted 🔋 "
            f"-1 TIA ~ -{float(INTERACTION_GAS_COST):.4f} GAS to {track_owner.username} ~ "
            f"You lost -{reward_fuel:.4f} FUEL but gained +{reward_gas:.4f} GAS & 0.00023 McCC ~ "
            f"{track_owner.username} +{float(reward_fuel_passive):.4f} FUEL & +{float(reward_gas_passive):.4f} GAS & +0.00016 McCC ~ "
            f"Burned into MusicChain: {burned_fuel:.4f} FUEL, {burned_gas:.4f} GAS, {MUSICCHAIN_TIA_MCCC_GEN:.6f} McCC",
            "success"
        )

        target_user = track.user  # ✅ Get the owner of the track
        # === Pentablock Integration: PInteraction (boost_track) ===
        # 1. Create Transaction (not committed yet)
        tx = TransactionModel(
            from_user=current_user.id,
            to_user=target_user.id,
            track_id=track.id,
            amount='0.00016',
            tx_type=f'tinteraction_boost',
            user_id=current_user.id,
            data=json.dumps({
                'activist_fuel': float(reward_fuel),
                'activist_gas': float(reward_gas),
                'activist_mccc': 0.00016,
                'creator_fuel': float(reward_fuel_passive),
                'creator_gas': float(reward_gas_passive),
                'creator_mccc': 0.00023,
                'burned_fuel': float(burned_fuel),
                'burned_gas': float(burned_gas),
                'burned_mccc': float(MUSICCHAIN_TIA_MCCC_GEN),
                'FUEL': reward['fuel'],
                'GAS': reward['gas'],
                'McCC': 0.000466,
                'TIA': -1,
                'interaction': 'boost',
                'emoji': '🔋'
            }),
            timestamp=datetime.utcnow()
        )

        # 2. Create BlockchainBlock (in-memory only)
        new_block = BlockchainBlock(
            index=blockchain.get_last_block().index + 1,
            timestamp=datetime.utcnow(),
            transactions=[tx.to_dict()],
            previous_hash=BlockchainBlock.compute_hash(blockchain.get_last_block()),
            proof=blockchain.proof_of_work(blockchain.get_last_block().proof),
            block_type="interactions",
            creator_id=current_user.id
        )

        latest_block = db.session.query(BlockModel).order_by(BlockModel.index.desc()).first()
        new_index = latest_block.index + 1 if latest_block else 1

        # ✅ Manually compute and assign hash before using it in the DB model
        new_block.hash = BlockchainBlock.compute_hash(new_block)

        # 3. Add to in-memory chain
        blockchain.add_block(new_block)

        # 4. Create corresponding BlockModel
        block_model = BlockModel(
            timestamp=new_block.timestamp,
            previous_hash=new_block.previous_hash,
            proof=new_block.proof,
            block_type=new_block.block_type,
            creator_id=new_block.creator_id,
            data=json.dumps(new_block.to_dict())  # if applicable
        )
        block_model.index = new_index  # ✅ CORRECT
        block_model.hash = new_block.hash
        db.session.add(block_model)
        db.session.commit()  # 💥 Commit first so block_model.id is available

        # 5. Now assign block_id from DB-generated ID
        tx.block_id = block_model.id
        db.session.add(tx)

        # 6. Add to Pentapool + optional auto-mine
        if not hasattr(blockchain, "pentapool") or not isinstance(blockchain.pentapool, dict):
            blockchain.pentapool = {
                "listenings": [],
                "interactions": [],
                "generations": [],
                "trades": [],
                "shop": []
            }

        if hasattr(current_app.blockchain, 'try_auto_mine'):
            current_app.blockchain.try_auto_mine()

        db.session.commit()

        app.logger.info(f"[TInteraction] Boost transaction added to pentapool for track {track.id}")
        app.logger.info(f"[TInteraction] Pentapool size: {len(blockchain.pentapool['interactions'])}")

        if hasattr(current_app.blockchain, 'try_auto_mine'):
            mined_block = current_app.blockchain.try_auto_mine()
            if mined_block:
                process_mined_pentablock(mined_block)
                app.logger.info(f"✅ Processed like Pentablock {mined_block.id} into ITC blockchain.")

        db.session.commit()

        try:
            # --- Compute total resources for pseudo Pentablock ---
            total_mccc = MUSICCHAIN_TIA_MCCC_GEN + Decimal("0.00039")
            total_fuel = float(reward_fuel_passive - reward_fuel + burned_fuel)
            total_gas = float(reward_gas - reward_gas_passive + burned_gas)

            if total_mccc > 0 or total_fuel > 0 or total_gas > 0:
                pentablock_id = str(uuid4())  # new batch
                subblock_id = str(uuid4())    # unique per subblock

                # Save directly to DB
                i3_subblock = I3SubBlock(
                    pentablock_id=block_model.id,   # string FK or UUID
                    mc_used=total_mccc,
                    fuel_used=total_fuel,
                    gas_used=total_gas,
                    meta={
                        "interaction_type": "boost",
                        "user_id": current_user.id,
                        "target_user_id": target_user.id,
                        "PIA": 0,
                        "TIA": -1,
                        "timestamp": datetime.utcnow().isoformat(),
                        'emoji': '🔋',
                        "source": "tinteraction"
                    }
                )

                db.session.add(i3_subblock)
                db.session.commit()

                # Push into pipeline
                process_mined_pentablock(pentablock_id)

                app.logger.info(
                    f"✅ TInteraction subblock saved: "
                    f"SubBlockID={subblock_id}, PentablockID={pentablock_id}, "
                    f"McCC={total_mccc}, FUEL={total_fuel}, GAS={total_gas}"
                )

        except Exception as e:
            app.logger.exception(f"Failed to feed TInteraction into i3 pipeline: {e}")

        return jsonify({
            'status': 'success',
            'message': 'Track boosted',
            'repost_count': result.get('repost_count'),
            'tinteraction_id': new_tinteraction.id,
            'remaining_tinteraction_balance': current_user.tinteraction_balance,
            'remaining_gas': current_user.gas_balance
        }), 200

    except Exception as e:
        tb_str = traceback.format_exc()
        print(tb_str)
        app.logger.error(f'Repost error: {str(e)}\n{tb_str}')
        db.session.rollback()
        return jsonify({'error': 'An error occurred while reposting the track'}), 500
    
def handle_reposts(track_id, user_id):
    try:
        track = db.session.get(Track, track_id)
        if not track:
            return {'status': 'error', 'message': 'Track not found'}

        existing_repost = db.session.query(UserRepost).filter_by(user_id=user_id, track_id=track_id).first()

        if existing_repost:
            # Check if the repost was made within the last 7 days
            if datetime.utcnow() - existing_repost.timestamp < timedelta(days=7):
                return {'status': 'error', 'message': 'You can only boost this track once every 7 days.'}

            # Update the repost timestamp if it has been more than 7 days
            existing_repost.timestamp = datetime.utcnow()
        else:
            # Create a new UserRepost record
            new_repost = UserRepost(user_id=user_id, track_id=track_id, timestamp=datetime.utcnow())
            db.session.add(new_repost)

        # Increment repost count
        track.repost_count = (track.repost_count or 0) + 1
        db.session.commit()

        # Return updated repost count in the response
        return {'status': 'success', 'repost_count': track.repost_count}

    except Exception as e:
        db.session.rollback()
        logger.error(f'Error handling repost: {str(e)}')  # Log the error
        return {'status': 'error', 'message': f'An error occurred while boosting the track: {str(e)}'}

@app.route('/follow_track/<int:track_id>', methods=['POST'])
@requires_min_resources(min_fuel=-0.03, min_gas=-0.03, min_mccc=-0.03)
@login_required
def follow_track(track_id):
    from decimal import Decimal
    from datetime import datetime

    try:
        track = db.session.get(Track, track_id)
        if not track:
            return jsonify({'error': 'Track not found'}), 404

        track = db.session.get(Track, track_id)
        if not track:
            return jsonify({'error': 'Track not found'}), 404

        if track.user_id == current_user.id:
            flash('⚠️ Cannot follow your own Track.', 'warning')
            return jsonify({'error': 'Cannot follow your own Track'}), 400
        
        # Pre-check balances
        if current_user.tinteraction_balance <= 0:
            flash('⚠️ Not enough TIAs available to perform this interaction.', 'warning')
            return jsonify({'error': 'Not enough tinteractions available'}), 400

        if current_user.mccc_balance is None or current_user.mccc_balance < 0.025:
            flash('⚠️ Not enough McCC available to perform this interaction.', 'warning')
            return jsonify({'error': 'Not enough McCC available'}), 400

        if (track.user.gas_balance or 0) < 0.0028:
            flash('⚠️ Creator has not enough GAS available to perform this interaction.', 'warning')
            return jsonify({'error': 'Creator has not enough GAS available'}), 400

        # Check if already followed
        already_followed = TrackFollower.query.filter_by(
            follower_id=current_user.id, track_id=track_id).first()
        if already_followed:
            return jsonify({
                'status': 'already_followed',
                'track_followers_count': track.track_followers_count
            }), 200

        # Register follow
        db.session.add(TrackFollower(
            follower_id=current_user.id,
            track_id=track_id,
            followed_id=track.user_id
        ))

        track.track_followers_count += 1
        current_user.tinteraction_balance -= 1

        user = track.user  # Assuming relationship exists; else use User.query.get(track.user_id)

        # Log interaction
        tinteraction = TInteraction(
            user_id=current_user.id,
            track_id=track_id,
            interaction_type='follow',
            timestamp=datetime.utcnow()
        )
        db.session.add(tinteraction)

        # Transfer McCC
        SPENT_AMOUNT = Decimal("0.025")
        MUSICCHAIN_TIA_MCCC_GEN = Decimal("0.0076")

        target_user = track.user  # ✅ Fix missing variable

        if target_user is None:
            return jsonify({'error': 'Target user not found'}), 404

        current_user.mccc_balance -= float(SPENT_AMOUNT)
        target_user.mccc_balance = (target_user.mccc_balance or 0) + float(SPENT_AMOUNT)

        # Reward shares
        ACTIVE_FUEL_SHARE = Decimal("0.331")
        ACTIVE_GAS_SHARE = Decimal("0.113")
        PASSIVE_GAS_SHARE = Decimal("0.264")
        PASSIVE_FUEL_SHARE = Decimal("0.111")
        BURNED_SHARE = Decimal("0.05")

        reward_fuel_active = SPENT_AMOUNT * ACTIVE_FUEL_SHARE
        reward_gas_active = SPENT_AMOUNT * ACTIVE_GAS_SHARE
        reward_fuel_passive = SPENT_AMOUNT * PASSIVE_FUEL_SHARE
        reward_gas_passive = SPENT_AMOUNT * PASSIVE_GAS_SHARE

        burned_fuel = SPENT_AMOUNT * BURNED_SHARE
        burned_gas = SPENT_AMOUNT * BURNED_SHARE

        # Apply active rewards (to follower)
        current_user.fuel_balance = (current_user.fuel_balance or 0) - float(reward_fuel_active)
        current_user.gas_balance = (current_user.gas_balance or 0) + float(reward_gas_active)

        # Apply passive rewards (to track owner)
        target_user.fuel_balance = (target_user.fuel_balance or 0) + float(reward_fuel_passive)
        target_user.gas_balance = (target_user.gas_balance or 0) - float(reward_gas_passive)

        reward = {
            'fuel': float(reward_fuel_active + reward_fuel_passive),
            'gas': float(reward_gas_active - reward_gas_passive)
        }

        # Burn into MusicChain
        musicchain = db.session.query(MusicChain).first()
        if not musicchain:
            musicchain = MusicChain(
                musicchain_balance_gas=float(burned_gas),
                musicchain_balance_fuel=float(burned_fuel),
                musicchain_balance_mccc=float(MUSICCHAIN_TIA_MCCC_GEN),
                musicchain_interaction=float(SPENT_AMOUNT)
            )
            db.session.add(musicchain)
        else:
            musicchain.musicchain_balance_gas = (musicchain.musicchain_balance_gas or 0) + float(burned_gas)
            musicchain.musicchain_balance_fuel = (musicchain.musicchain_balance_fuel or 0) + float(burned_fuel)
            musicchain.musicchain_balance_mccc = (musicchain.musicchain_balance_mccc or 0) + float(MUSICCHAIN_TIA_MCCC_GEN)
            musicchain.musicchain_interaction = (musicchain.musicchain_interaction or 0) + float(SPENT_AMOUNT)

            # 🔥 Log only the burned amounts into MusicChain
            musicchain_log = MusicChainLog(
                user_id=current_user.id,
                track_id=track_id,
                fuel_delta=burned_fuel,
                gas_delta=burned_gas,
                mccc_delta=MUSICCHAIN_TIA_MCCC_GEN,
                reason='burned_TInteraction_passive_resource',
                timestamp=datetime.now(timezone.utc)
            )
            db.session.add(musicchain_log)

        if user is None:
            return jsonify(success=False, message="User not found"), 404

        if user.id != current_user.id:  # compare actual IDs
            recent_notification = Notification.query.filter_by(
                user_id=track.user_id,
                track_id=track.id,
                notif_type='t-followed'
            ).order_by(Notification.timestamp.desc()).first()

            if not recent_notification or (datetime.utcnow() - recent_notification.timestamp).total_seconds() > 600:
                create_notification(
                    user_id=track.user_id,
                    track_id=track.id,
                    notif_type='t-followed',
                    message=f"👀 {current_user.username} followed your Track '{track.title}' for now a Total of {track.track_followers_count} Follows! 👣",
                    message2=f"🔥 You, {user.username} received +0.02516 McCC 🤑💎 & +0.00120 FUEL ⛽ but lost -0.00280 GAS 🛢️ because your Track was followed. 🔥"
                )

        db.session.commit()

        flash(
            f"You followed a track! 👀👣 "
            f"-1 TIA & -{SPENT_AMOUNT:.5f} McCC to {target_user.username} ~ "
            f"You lost -{reward_fuel_active:.4f} FUEL, but gained +{reward_gas_active:.4f} GAS & + 0.00023 McCC ~ "
            f"{target_user.username} gained +{reward_fuel_passive:.4f} FUEL & +0.00016 McCC But lost -{reward_gas_passive:.4f} GAS ~ "
            f"Burned into MusicChain: {burned_fuel:.4f} FUEL, {burned_gas:.4f} GAS, {MUSICCHAIN_TIA_MCCC_GEN:.4f} McCC",
            "success"
        )

        target_user = track.user  # ✅ Get the owner of the track
        # === Pentablock Integration: PInteraction (boost_track) ===
        # 1. Create Transaction (not committed yet)
        tx = TransactionModel(
            from_user=current_user.id,
            to_user=target_user.id,
            track_id=track.id,
            amount='0.00016',
            tx_type=f'tinteraction_track-follow',
            user_id=current_user.id,
            data=json.dumps({
                'activist_fuel': float(reward_fuel_active),
                'activist_gas': float(reward_gas_active),
                'activist_mccc': -0.02477,
                'creator_fuel': float(reward_fuel_passive),
                'creator_gas': float(reward_gas_passive),
                'creator_mccc': 0.02516,
                'burned_fuel': float(burned_fuel),
                'burned_gas': float(burned_gas),
                'burned_mccc': float(MUSICCHAIN_TIA_MCCC_GEN),
                'FUEL': reward['fuel'],
                'GAS': reward['gas'],
                'McCC': 0.00799,
                'TIA': -1,
                'interaction': 'track-follow',
                'emoji': '👣'
            }),
            timestamp=datetime.utcnow()
        )

        # 2. Create BlockchainBlock (in-memory only)
        new_block = BlockchainBlock(
            index=blockchain.get_last_block().index + 1,
            timestamp=datetime.utcnow(),
            transactions=[tx.to_dict()],
            previous_hash=BlockchainBlock.compute_hash(blockchain.get_last_block()),
            proof=blockchain.proof_of_work(blockchain.get_last_block().proof),
            block_type="interactions",
            creator_id=current_user.id
        )

        latest_block = db.session.query(BlockModel).order_by(BlockModel.index.desc()).first()
        new_index = latest_block.index + 1 if latest_block else 1

        # ✅ Manually compute and assign hash before using it in the DB model
        new_block.hash = BlockchainBlock.compute_hash(new_block)

        # 3. Add to in-memory chain
        blockchain.add_block(new_block)

        # 4. Create corresponding BlockModel
        block_model = BlockModel(
            timestamp=new_block.timestamp,
            previous_hash=new_block.previous_hash,
            proof=new_block.proof,
            block_type=new_block.block_type,
            creator_id=new_block.creator_id,
            data=json.dumps(new_block.to_dict())  # if applicable
        )
        block_model.index = new_index  # ✅ CORRECT
        block_model.hash = new_block.hash
        db.session.add(block_model)
        db.session.commit()  # 💥 Commit first so block_model.id is available

        # 5. Now assign block_id from DB-generated ID
        tx.block_id = block_model.id
        db.session.add(tx)

        # 6. Add to Pentapool + optional auto-mine
        if not hasattr(blockchain, "pentapool") or not isinstance(blockchain.pentapool, dict):
            blockchain.pentapool = {
                "listenings": [],
                "interactions": [],
                "generations": [],
                "trades": [],
                "shop": []
            }

        db.session.commit()

        if hasattr(current_app.blockchain, 'try_auto_mine'):
            mined_block = current_app.blockchain.try_auto_mine()
            if mined_block:
                process_mined_pentablock(mined_block)
                app.logger.info(f"✅ Processed like Pentablock {mined_block.id} into ITC blockchain.")

        db.session.commit()

        app.logger.info(f"[TInteraction] Track-Follow transaction added to pentapool for track {track.id}")
        app.logger.info(f"[TInteraction] Pentapool size: {len(blockchain.pentapool['interactions'])}")

        if hasattr(current_app.blockchain, 'try_auto_mine'):
            current_app.blockchain.try_auto_mine()

        try:
            # --- Compute total resources for pseudo Pentablock ---
            total_mccc = Decimal("0.00799")
            total_fuel = float(reward_fuel_passive - reward_fuel_active + burned_fuel)
            total_gas = float(reward_gas_active - reward_gas_passive + burned_gas)

            if total_mccc > 0 or total_fuel > 0 or total_gas > 0:
                pentablock_id = str(uuid4())  # new batch
                subblock_id = str(uuid4())    # unique per subblock

                # Save directly to DB
                i3_subblock = I3SubBlock(
                    pentablock_id=block_model.id,   # string FK or UUID
                    mc_used=total_mccc,
                    fuel_used=total_fuel,
                    gas_used=total_gas,
                    meta={
                        "interaction_type": "track-follow",
                        "user_id": current_user.id,
                        "target_user_id": target_user.id,
                        "PIA": 0,
                        "TIA": -1,
                        "timestamp": datetime.utcnow().isoformat(),
                        'emoji': '👣',
                        "source": "tinteraction"
                    }
                )

                db.session.add(i3_subblock)
                db.session.commit()

                # Push into pipeline
                process_mined_pentablock(pentablock_id)

                app.logger.info(
                    f"✅ TInteraction subblock saved: "
                    f"SubBlockID={subblock_id}, PentablockID={pentablock_id}, "
                    f"McCC={total_mccc}, FUEL={total_fuel}, GAS={total_gas}"
                )

        except Exception as e:
            app.logger.exception(f"Failed to feed TInteraction into i3 pipeline: {e}")

        return jsonify({
            'status': 'followed',
            'message': 'Track followed',
            'track_followers_count': track.track_followers_count,
            'tinteraction_id': tinteraction.id,
            'remaining_tinteraction_balance': current_user.tinteraction_balance,
            'musicchain': {
                'balance_fuel': float(musicchain.musicchain_balance_fuel),
                'balance_gas': float(musicchain.musicchain_balance_gas),
                'interaction': float(musicchain.musicchain_interaction),
                'generation': float(musicchain.musicchain_generation or 0.0)
            },
            'rewards': {
                'burned': {
                    'fuel': float(burned_fuel),
                    'gas': float(burned_gas)
                },
                'active_sender': {
                    'fuel': float(reward_fuel_active),
                    'gas': float(reward_gas_active)
                },
                'passive_receiver': {
                    'fuel': float(reward_fuel_passive),
                    'gas': float(reward_gas_passive),
                    'receiver': target_user.username
                }
            }
        }), 200

    except Exception as e:
        import traceback
        tb_str = traceback.format_exc()
        print(tb_str)
        app.logger.error(f'Follow error: {str(e)}\n{tb_str}')
        db.session.rollback()
        return jsonify({'error': 'An error occurred while following the track'}), 500
        
app.config['UPLOAD_FOLDER'] = r'/var/www/myflaskapp/MusicChain-iThree/static/uploads'

ALLOWED_AUDIO_EXTENSIONS = {'mp3', 'wav'}
ALLOWED_VIDEO_EXTENSIONS = {'mp4', 'mov', 'avi'}
ALLOWED_IMAGE_EXTENSIONS = {'jpg', 'jpeg'}

# Ensure the upload folder exists
if not os.path.exists(app.config['UPLOAD_FOLDER']):
    os.makedirs(app.config['UPLOAD_FOLDER'])

def generate_waveform_ffmpeg(input_file, output_image, width=1280, height=240):
    """
    Generates a waveform image from an input audio file using FFmpeg.
    """
    if not os.path.isfile(input_file):
        app.logger.error(f"The input file does not exist: {input_file}")
        return False

    command = [
        'ffmpeg',
        '-i', input_file,
        '-filter_complex', f'aformat=channel_layouts=stereo,showwavespic=s={width}x{height}',
        '-frames:v', '1',
        '-y', output_image
    ]

    app.logger.info("Running FFmpeg command: %s", " ".join(command))

    try:
        result = subprocess.run(
            command,
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        app.logger.info("FFmpeg Output: %s", result.stdout)
        app.logger.error("FFmpeg Error Output: %s", result.stderr)

        # Check if the output file is not empty
        if not os.path.exists(output_image) or os.path.getsize(output_image) < 1000:  # Adjust size threshold if necessary
            app.logger.error(f"Output image is too small or does not exist: {os.path.getsize(output_image)} bytes")
            return False

        app.logger.info(f"Waveform image successfully generated at {output_image}")
        return True
    except subprocess.CalledProcessError as e:
        app.logger.error(f"Error generating waveform image: %s", e)
        app.logger.error("FFmpeg Error Output: %s", e.stderr)
        return False

def generate_and_save_waveform_image(audio_filename, save_dir):
    """
    Generate a waveform image from the audio file and save it.
    Returns the filename of the saved waveform image.
    """
    # Generate waveform image (implement the actual logic)
    waveform_image_filename = f"{os.path.splitext(audio_filename)[0]}_waveform.jpg"

    # Assuming you have a function to create and save the waveform image
    # create_waveform_image(audio_file_path, os.path.join(save_dir, waveform_image_filename))

    # Simulate saving the waveform image (for demonstration)
    with open(os.path.join(save_dir, waveform_image_filename), 'w') as f:
        f.write('Waveform image placeholder')  # Replace with actual image saving logic

    return waveform_image_filename

def save_waveform_image(file):
    """
    Save the waveform image file and return its filename.
    If no file is provided, return None.
    """
    if file:
        # Ensure the file has a valid extension
        if file and allowed_file(file.filename, {'png', 'jpg', 'jpeg'}):
            filename = secure_filename(file.filename)
            file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(file_path)
            return filename
    return None

from decimal import Decimal

@app.route('/download_file/<path:filename>', methods=['GET'])
@requires_min_resources(min_fuel=-0.03, min_gas=-0.03, min_mccc=-0.03)
@login_required
def download_track_by_filename(filename):
    from decimal import Decimal
    from datetime import datetime
    import os
    
    try:
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        if not os.path.exists(file_path):
            return jsonify({'error': 'File not found'}), 404

        # Look up the track by filename
        track = Track.query.filter(
            (Track.audio_filename == filename) | (Track.video_filename == filename)
        ).first()

        if not track:
            return jsonify({'error': 'Track not found'}), 404
        
        if track.user_id == current_user.id:
            flash('⚠️ Cannot download your own Track.', 'warning')
            return jsonify({'error': 'Cannot download your own Track'}), 400
        
        if current_user.tinteraction_balance <= 0:
            flash('⚠️ Not enough TIAs available to perform this interaction.', 'warning')
            return jsonify({'error': 'Not enough tinteractions available'}), 400

        if current_user.mccc_balance is None or current_user.mccc_balance < 0.333:
            flash('⚠️ Not enough McCC available to perform this interaction.', 'warning')
            return jsonify({'error': 'Not enough McCC available'}), 400

        if (track.user.gas_balance or 0) < 0.0028:
            flash('⚠️ Creator has not enough GAS available to perform this interaction.', 'warning')
            return jsonify({'error': 'Creator has not enough GAS available'}), 400

        already_downloaded = Downloadings.query.filter_by(
            user_id=current_user.id, track_id=track.id).first()
        if already_downloaded:
            return send_from_directory(app.config['UPLOAD_FOLDER'], filename, as_attachment=True)

        track.downloads_count += 1
        Downloadings.count += 1
        current_user.tinteraction_balance -= 1

        target_user = track.user

        if target_user.id != current_user.id:  # compare actual IDs
            recent_notification = Notification.query.filter_by(
                user_id=track.user_id,
                track_id=track.id,
                notif_type='downloaded'
            ).order_by(Notification.timestamp.desc()).first()

            if not recent_notification or (datetime.utcnow() - recent_notification.timestamp).total_seconds() > 600:
                create_notification(
                    user_id=track.user_id,
                    track_id=track.id,
                    notif_type='downloaded',
                    message=f"💾 {current_user.username} downloaded your Track '{track.title}' for now a Total of {track.downloads_count} Downloads! 📥",
                    message2=f"🔥 You, {target_user.username} received +0.33316 McCC 🤑💎 & +0.00120 FUEL ⛽ but lost -0.00280 GAS 🛢️ because your Track was downloaded. 🔥"
                )
                        

        # Log interaction
        tinteraction = TInteraction(
            user_id=current_user.id,
            track_id=track.id,
            interaction_type='download',
            timestamp=datetime.utcnow()
        )
        db.session.add(tinteraction)

        # Create download record
        db.session.add(Downloadings(
            user_id=current_user.id,
            track_id=track.id
        ))

        current_user.tinteraction_balance -= 1
        SPENT_AMOUNT = Decimal("0.333")
        MUSICCHAIN_TIA_MCCC_GEN = Decimal("0.076")
        target_user = track.user

        current_user.mccc_balance -= float(SPENT_AMOUNT)
        target_user.mccc_balance = (target_user.mccc_balance or 0) + float(SPENT_AMOUNT)

        # Reward logic
        ACTIVE_FUEL_SHARE = Decimal("0.341")
        ACTIVE_GAS_SHARE = Decimal("0.117")
        PASSIVE_GAS_SHARE = Decimal("0.261")
        PASSIVE_FUEL_SHARE = Decimal("0.106")
        BURNED_SHARE = Decimal("0.05")

        reward_fuel_active = SPENT_AMOUNT * ACTIVE_FUEL_SHARE
        reward_gas_active = SPENT_AMOUNT * ACTIVE_GAS_SHARE
        reward_fuel_passive = SPENT_AMOUNT * PASSIVE_FUEL_SHARE
        reward_gas_passive = SPENT_AMOUNT * PASSIVE_GAS_SHARE
        burned_fuel = SPENT_AMOUNT * BURNED_SHARE
        burned_gas = SPENT_AMOUNT * BURNED_SHARE

        current_user.fuel_balance = (current_user.fuel_balance or 0) - float(reward_fuel_active)
        current_user.gas_balance = (current_user.gas_balance or 0) + float(reward_gas_active)

        target_user.fuel_balance = (target_user.fuel_balance or 0) + float(reward_fuel_passive)
        target_user.gas_balance = (target_user.gas_balance or 0) - float(reward_gas_passive)

        reward = {
            'fuel': float(reward_fuel_active + reward_fuel_passive),
            'gas': float(reward_gas_active - reward_gas_passive)
        }

        # Burn into MusicChain
        musicchain = db.session.query(MusicChain).first()
        if not musicchain:
            musicchain = MusicChain(
                musicchain_balance_gas=float(burned_gas),
                musicchain_balance_fuel=float(burned_fuel),
                musicchain_balance_mccc=float(MUSICCHAIN_TIA_MCCC_GEN),
                musicchain_interaction=float(SPENT_AMOUNT)
            )
            db.session.add(musicchain)
        else:
            musicchain.musicchain_balance_gas = (musicchain.musicchain_balance_gas or 0) + float(burned_gas)
            musicchain.musicchain_balance_fuel = (musicchain.musicchain_balance_fuel or 0) + float(burned_fuel)
            musicchain.musicchain_balance_mccc = (musicchain.musicchain_balance_mccc or 0) + float(MUSICCHAIN_TIA_MCCC_GEN)
            musicchain.musicchain_interaction = (musicchain.musicchain_interaction or 0) + float(SPENT_AMOUNT)

            # 🔥 Log only the burned amounts into MusicChain
            musicchain_log = MusicChainLog(
                user_id=current_user.id,
                track_id=track.id,
                fuel_delta=burned_fuel,
                gas_delta=burned_gas,
                mccc_delta=MUSICCHAIN_TIA_MCCC_GEN,
                reason='burned_TInteraction_passive_resource',
                timestamp=datetime.now(timezone.utc)
            )
            db.session.add(musicchain_log)

        db.session.commit()

        flash(
            f"You downloaded a Track! 📥 "
            f"-1 TIA & -{SPENT_AMOUNT:.3f} McCC to {target_user.username} ~ "
            f"You lost -{reward_fuel_active:.4f} FUEL but gained +{reward_gas_active:.4f} GAS & 0.00023 McCC ~ "
            f"{target_user.username} gained +{reward_fuel_passive:.4f} FUEL & lost -{reward_gas_passive:.4f} GAS ~ "
            f"Burned into MusicChain: {burned_fuel:.4f} FUEL, {burned_gas:.4f} GAS, {MUSICCHAIN_TIA_MCCC_GEN:.4f} McCC",
            "success"
        )

        download_url = url_for('static', filename=f"uploads/{filename}")

        target_user = track.user  # ✅ Get the owner of the track
        # === Pentablock Integration: PInteraction (boost_track) ===
        # 1. Create Transaction (not committed yet)
        tx = TransactionModel(
            from_user=current_user.id,
            to_user=target_user.id,
            track_id=track.id,
            amount='0.00016',
            tx_type=f'tinteraction_download',
            user_id=current_user.id,
            data=json.dumps({
                'activist_fuel': float(reward_fuel_active),
                'activist_gas': float(reward_gas_active),
                'activist_mccc': -0.33277,
                'creator_fuel': float(reward_fuel_passive),
                'creator_gas': float(reward_gas_passive),
                'creator_mccc': 0.33316,
                'burned_fuel': float(burned_fuel),
                'burned_gas': float(burned_gas),
                'burned_mccc': float(MUSICCHAIN_TIA_MCCC_GEN),
                'FUEL': reward['fuel'],
                'GAS': reward['gas'],
                'McCC': 0.07639,
                'TIA': -1,
                'interaction': 'download',
                'emoji': '📥'
            }),
            timestamp=datetime.utcnow()
        )

        # 2. Create BlockchainBlock (in-memory only)
        new_block = BlockchainBlock(
            index=blockchain.get_last_block().index + 1,
            timestamp=datetime.utcnow(),
            transactions=[tx.to_dict()],
            previous_hash=BlockchainBlock.compute_hash(blockchain.get_last_block()),
            proof=blockchain.proof_of_work(blockchain.get_last_block().proof),
            block_type="interactions",
            creator_id=current_user.id
        )

        latest_block = db.session.query(BlockModel).order_by(BlockModel.index.desc()).first()
        new_index = latest_block.index + 1 if latest_block else 1

        # ✅ Manually compute and assign hash before using it in the DB model
        new_block.hash = BlockchainBlock.compute_hash(new_block)

        # 3. Add to in-memory chain
        blockchain.add_block(new_block)

        # 4. Create corresponding BlockModel
        block_model = BlockModel(
            timestamp=new_block.timestamp,
            previous_hash=new_block.previous_hash,
            proof=new_block.proof,
            block_type=new_block.block_type,
            creator_id=new_block.creator_id,
            data=json.dumps(new_block.to_dict())  # if applicable
        )
        block_model.index = new_index  # ✅ CORRECT
        block_model.hash = new_block.hash
        db.session.add(block_model)
        db.session.commit()  # 💥 Commit first so block_model.id is available

        # 5. Now assign block_id from DB-generated ID
        tx.block_id = block_model.id
        db.session.add(tx)

        # 6. Add to Pentapool + optional auto-mine
        if not hasattr(blockchain, "pentapool") or not isinstance(blockchain.pentapool, dict):
            blockchain.pentapool = {
                "listenings": [],
                "interactions": [],
                "generations": [],
                "trades": [],
                "shop": []
            }

        db.session.commit()

        if hasattr(current_app.blockchain, 'try_auto_mine'):
            mined_block = current_app.blockchain.try_auto_mine()
            if mined_block:
                process_mined_pentablock(mined_block)
                app.logger.info(f"✅ Processed like Pentablock {mined_block.id} into ITC blockchain.")

        db.session.commit()

        app.logger.info(f"[TInteraction] Download transaction added to pentapool for track {track.id}")
        app.logger.info(f"[TInteraction] Pentapool size: {len(blockchain.pentapool['interactions'])}")
        db.session.commit()

        if hasattr(current_app.blockchain, 'try_auto_mine'):
            current_app.blockchain.try_auto_mine()

        try:
            # --- Compute total resources for pseudo Pentablock ---
            total_mccc = Decimal("0.07639")
            total_fuel = float(reward_fuel_passive - reward_fuel_active + burned_fuel)
            total_gas = float(reward_gas_active - reward_gas_passive + burned_gas)

            if total_mccc > 0 or total_fuel > 0 or total_gas > 0:
                pentablock_id = str(uuid4())  # new batch
                subblock_id = str(uuid4())    # unique per subblock

                # Save directly to DB
                i3_subblock = I3SubBlock(
                    pentablock_id=block_model.id,   # string FK or UUID
                    mc_used=total_mccc,
                    fuel_used=total_fuel,
                    gas_used=total_gas,
                    meta={
                        "interaction_type": "download",
                        "user_id": current_user.id,
                        "target_user_id": target_user.id,
                        "PIA": 0,
                        "TIA": -1,
                        "timestamp": datetime.utcnow().isoformat(),
                        'emoji': '📥',
                        "source": "tinteraction"
                    }
                )

                db.session.add(i3_subblock)
                db.session.commit()

                # Push into pipeline
                process_mined_pentablock(pentablock_id)

                app.logger.info(
                    f"✅ TInteraction subblock saved: "
                    f"SubBlockID={subblock_id}, PentablockID={pentablock_id}, "
                    f"McCC={total_mccc}, FUEL={total_fuel}, GAS={total_gas}"
                )

        except Exception as e:
            app.logger.exception(f"Failed to feed TInteraction into i3 pipeline: {e}")

        return jsonify({
            'message': 'Track downloaded',
            'download_url': download_url,
        })

    except Exception as e:
        import traceback
        tb_str = traceback.format_exc()
        print(tb_str)
        app.logger.error(f'Download error: {str(e)}\n{tb_str}')
        db.session.rollback()
        return jsonify({'error': 'An error occurred while downloading the track'}), 500

from flask import get_flashed_messages

@app.route('/track/<int:track_id>/comment', methods=['POST'])
@requires_min_resources(min_fuel=-0.03, min_gas=-0.03, min_mccc=-0.03)
@login_required
def add_comment(track_id):
    try:
        data = request.get_json()
        comment_text = data.get('text', '').strip()
        
        if not comment_text:
            return jsonify({'error': 'Comment text is required'}), 400
        
        track = db.session.get(Track, track_id)
        if not track:
            return jsonify({'error': 'Track not found'}), 404
                
        if track.user_id == current_user.id:
            flash('⚠️ Cannot comment your own Track.', 'warning')
            return jsonify({'error': 'Cannot comment your own Track'}), 400
        
        # Check balances before proceeding
        if current_user.tinteraction_balance <= 0:
            flash('⚠️ Not enough Tias available to perform this interaction.', 'warning')
            return jsonify({'error': 'Not enough tinteractions available'}), 400
        if current_user.fuel_balance <= 0.001:
            flash('⚠️ Not enough FUEL available to perform this interaction.', 'warning')
            return jsonify({'error': 'Not enough FUEL available'}), 400
        if current_user.gas_balance <= 0.013:
            flash('⚠️ Not enough GAS available to perform this interaction.', 'warning')
            return jsonify({'error': 'Not enough GAS available'}), 400
        if track.user.gas_balance <= 0.0030:
            flash('⚠️ Creator has not enough GAS available to perform this interaction.', 'warning')
            return jsonify({'error': 'Creator has not enough GAS available'}), 400
        
        # Deduct balances and increment comment count
        current_user.tinteraction_balance -= 1
        track.comment_count = (track.comment_count or 0) + 1
        
        creator = track.user

        if creator != current_user.id:  # compare actual IDs
            recent_notification = Notification.query.filter_by(
                user_id=track.user_id,
                track_id=track.id,
                notif_type='commented'
            ).order_by(Notification.timestamp.desc()).first()

            if not recent_notification or (datetime.utcnow() - recent_notification.timestamp).total_seconds() > 600:
                create_notification(
                    user_id=track.user_id,
                    track_id=track.id,
                    notif_type='commented',
                    message=f"💬 {current_user.username} commented your Track '{track.title}' for now a Total of {track.comment_count} Comments! 💬",
                    message2=f"🔥 You, {creator.username} received +0.00016 McCC 🤑💎 & +0.00370 FUEL ⛽ but lost -0.00030 GAS 🛢️ because your Track was commented. 🔥"
                )

        # Save new comment
        with db.session.no_autoflush:
            new_comment = UserComments(  # your model
                user_id=current_user.id,
                track_id=track.id,
                timestamp=datetime.utcnow(),
                text=comment_text,
                action='comment'
            )
            db.session.add(new_comment)
            db.session.commit()
        
        # Log interaction
        now = datetime.utcnow()
        db.session.add(TInteraction(user_id=current_user.id, track_id=track_id, interaction_type='comment', timestamp=now))
        db.session.add(Commentings(user_id=current_user.id, track_id=track_id, action='comment', timestamp=now))
        
        creator = track.user
        
        MUSICCHAIN_TIA_MCCC_GEN = Decimal("0.000076")
        FUEL_COST_TO_CREATOR = Decimal("0.025")
        GAS_COST_TO_CREATOR = Decimal("0.025")
        
        interaction_value = Decimal("0.005")
        burn_rate = Decimal("0.18")
        burned = interaction_value * burn_rate
        remaining = interaction_value - burned
        
        fuel_active = remaining * Decimal("0.5")
        gas_active = remaining * Decimal("0.5")
        
        fuel_passive = Decimal("0")
        gas_passive = Decimal("0")
        
        ACTIVE_MCCC_GAIN = Decimal("0.00023")
        PASSIVE_MCCC_GAIN = Decimal("0.00016")
        
        # Update McCC balances
        current_user.mccc_balance = (current_user.mccc_balance or 0) + float(ACTIVE_MCCC_GAIN)
        creator.mccc_balance = (creator.mccc_balance or 0) + float(PASSIVE_MCCC_GAIN)
        
        # Update fuel/gas balances for current_user
        current_user.fuel_balance = (current_user.fuel_balance or 0) - float(fuel_active) - float(FUEL_COST_TO_CREATOR)
        current_user.gas_balance = (current_user.gas_balance or 0) + float(gas_active) - float(GAS_COST_TO_CREATOR)
        
        # Update fuel/gas balances for creator
        creator.fuel_balance = (creator.fuel_balance or 0) + float(fuel_active) + float(FUEL_COST_TO_CREATOR)
        creator.gas_balance = (creator.gas_balance or 0) - float(gas_active) + float(GAS_COST_TO_CREATOR)
        
        # Update MusicChain burned balances
        burned_fuel = float(burned) * 0.5
        burned_gas = float(burned) * 0.5
        
        reward = {
            'fuel': float(fuel_active + fuel_passive),
            'gas': float(gas_active - gas_passive)
        }


        musicchain = db.session.query(MusicChain).first()
        if not musicchain:
            musicchain = MusicChain(
                musicchain_balance_fuel=burned_fuel,
                musicchain_balance_gas=burned_gas,
                musicchain_interaction=float(interaction_value),
                musicchain_balance_mccc=float(MUSICCHAIN_TIA_MCCC_GEN),
            )
            db.session.add(musicchain)
        else:
            musicchain.musicchain_balance_fuel = (musicchain.musicchain_balance_fuel or 0) + burned_fuel
            musicchain.musicchain_balance_gas = (musicchain.musicchain_balance_gas or 0) + burned_gas
            musicchain.musicchain_interaction = (musicchain.musicchain_interaction or 0) + float(interaction_value)
            musicchain.musicchain_balance_mccc = (musicchain.musicchain_balance_mccc or 0) + float(MUSICCHAIN_TIA_MCCC_GEN)

            # 🔥 Log only the burned amounts into MusicChain
            musicchain_log = MusicChainLog(
                user_id=current_user.id,
                track_id=track_id,
                fuel_delta=burned_fuel,
                gas_delta=burned_gas,
                mccc_delta=MUSICCHAIN_TIA_MCCC_GEN,
                reason='burned_TInteraction_passive_resource',
                timestamp=datetime.now(timezone.utc)
            )
            db.session.add(musicchain_log)

        db.session.commit()
        
        flash(
            f"You commented on a Track 💬 -1 TIA ~ "
            f"You lost -{float(fuel_active):.4f} FUEL but gained +{float(gas_active):.4f} GAS & +{float(ACTIVE_MCCC_GAIN)} McCC & "
            f"{creator.username} gained +{float(fuel_passive):.4f} FUEL, +{float(gas_passive):.4f} GAS & "
            f"+{float(PASSIVE_MCCC_GAIN)} McCC & +{float(FUEL_COST_TO_CREATOR)} FUEL & -{float(GAS_COST_TO_CREATOR)} GAS ~ "
            f"Burned into MusicChain: {burned_fuel:.4f} FUEL, {burned_gas:.4f} GAS, {MUSICCHAIN_TIA_MCCC_GEN:.4f} McCC",
            "success"
        )
        
        target_user = track.user  # ✅ Get the owner of the track
        # === Pentablock Integration: PInteraction (boost_track) ===
        # 1. Create Transaction (not committed yet)
        tx = TransactionModel(
            from_user=current_user.id,
            to_user=target_user.id,
            track_id=track.id,
            amount='0.00016',
            tx_type=f'tinteraction_comment',
            user_id=current_user.id,
            data=json.dumps({
                'activist_fuel': -0.00100,
                'activist_gas': -0.00130,
                'activist_mccc': float(ACTIVE_MCCC_GAIN),
                'creator_fuel': 0.00370 ,
                'creator_gas': -0.00030,
                'creator_mccc': float(PASSIVE_MCCC_GAIN),
                'burned_fuel': float(burned_fuel),
                'burned_gas': float(burned_gas),
                'burned_mccc': float(MUSICCHAIN_TIA_MCCC_GEN),
                'FUEL': 0.00395,
                'GAS': -0.00035,
                'McCC': float(ACTIVE_MCCC_GAIN + PASSIVE_MCCC_GAIN + MUSICCHAIN_TIA_MCCC_GEN),
                'TIA': -1,
                'interaction': 'comment',
                'emoji': '💬'
            }),
            timestamp=datetime.utcnow()
        )

        # 2. Create BlockchainBlock (in-memory only)
        new_block = BlockchainBlock(
            index=blockchain.get_last_block().index + 1,
            timestamp=datetime.utcnow(),
            transactions=[tx.to_dict()],
            previous_hash=BlockchainBlock.compute_hash(blockchain.get_last_block()),
            proof=blockchain.proof_of_work(blockchain.get_last_block().proof),
            block_type="interactions",
            creator_id=current_user.id
        )

        latest_block = db.session.query(BlockModel).order_by(BlockModel.index.desc()).first()
        new_index = latest_block.index + 1 if latest_block else 1

        # ✅ Manually compute and assign hash before using it in the DB model
        new_block.hash = BlockchainBlock.compute_hash(new_block)

        # 3. Add to in-memory chain
        blockchain.add_block(new_block)

        # 4. Create corresponding BlockModel
        block_model = BlockModel(
            timestamp=new_block.timestamp,
            previous_hash=new_block.previous_hash,
            proof=new_block.proof,
            block_type=new_block.block_type,
            creator_id=new_block.creator_id,
            data=json.dumps(new_block.to_dict())  # if applicable
        )
        block_model.index = new_index  # ✅ CORRECT
        block_model.hash = new_block.hash
        db.session.add(block_model)
        db.session.commit()  # 💥 Commit first so block_model.id is available

        # 5. Now assign block_id from DB-generated ID
        tx.block_id = block_model.id
        db.session.add(tx)

        # 6. Add to Pentapool + optional auto-mine
        if not hasattr(blockchain, "pentapool") or not isinstance(blockchain.pentapool, dict):
            blockchain.pentapool = {
                "listenings": [],
                "interactions": [],
                "generations": [],
                "trades": [],
                "shop": []
            }

        if hasattr(current_app.blockchain, 'try_auto_mine'):
            current_app.blockchain.try_auto_mine()

        db.session.commit()

        if hasattr(current_app.blockchain, 'try_auto_mine'):
            mined_block = current_app.blockchain.try_auto_mine()
            if mined_block:
                process_mined_pentablock(mined_block)
                app.logger.info(f"✅ Processed like Pentablock {mined_block.id} into ITC blockchain.")

        app.logger.info(f"[TInteraction] Comment transaction added to pentapool for track {track.id}")
        app.logger.info(f"[TInteraction] Pentapool size: {len(blockchain.pentapool['interactions'])}")
        db.session.commit()

        if hasattr(current_app.blockchain, 'try_auto_mine'):
            current_app.blockchain.try_auto_mine()

        try:
            # --- Compute total resources for pseudo Pentablock ---
            total_mccc = float(ACTIVE_MCCC_GAIN + PASSIVE_MCCC_GAIN + MUSICCHAIN_TIA_MCCC_GEN)
            total_fuel = Decimal("0.00395")
            total_gas = Decimal("-0.00035")

            if total_mccc > 0 or total_fuel > 0 or total_gas > 0:
                pentablock_id = str(uuid4())  # new batch
                subblock_id = str(uuid4())    # unique per subblock

                # Save directly to DB
                i3_subblock = I3SubBlock(
                    pentablock_id=block_model.id,   # string FK or UUID
                    mc_used=total_mccc,
                    fuel_used=total_fuel,
                    gas_used=total_gas,
                    meta={
                        "interaction_type": "comment",
                        "user_id": current_user.id,
                        "target_user_id": target_user.id,
                        "PIA": 0,
                        "TIA": -1,
                        "timestamp": datetime.utcnow().isoformat(),
                        'emoji': '💬',
                        "source": "tinteraction"
                    }
                )

                db.session.add(i3_subblock)
                db.session.commit()

                # Push into pipeline
                process_mined_pentablock(pentablock_id)

                app.logger.info(
                    f"✅ TInteraction subblock saved: "
                    f"SubBlockID={subblock_id}, PentablockID={pentablock_id}, "
                    f"McCC={total_mccc}, FUEL={total_fuel}, GAS={total_gas}"
                )

        except Exception as e:
            app.logger.exception(f"Failed to feed TInteraction into i3 pipeline: {e}")

        return jsonify({
        'success': True,
        'message': 'Track commented',
        'comment': {
            'id': new_comment.id,
            'text': new_comment.text,
            'user_id': new_comment.user_id
        },
        'comment_count': track.comment_count,
        'remaining_tinteraction_balance': current_user.tinteraction_balance,
        'musicchain': {
            'burned_fuel': burned_fuel,
            'burned_gas': burned_gas,
            'interaction_value': float(interaction_value)
        },
        'rewards': {
            'active_sender': {
                'fuel': float(fuel_active),
                'gas': float(gas_active),
            },
            'passive_receiver': {
                'fuel': float(fuel_passive),
                'gas': float(gas_passive),
            },
            'burned': {
                'total': float(burned)
            }
        },
        'flash': get_flashed_messages(with_categories=True)  # 🔥 include this
    }), 201
        
    except Exception as e:
        db.session.rollback()
        app.logger.error(f'Comment error: {str(e)}')
        return jsonify({'error': 'Internal server error'}), 500

@app.route('/favourite', methods=['POST'])
@login_required
def favourite_track():
    data = request.get_json()
    track_id = data.get('track_id')

    if not track_id:
        return jsonify(success=False, message="Missing track ID.")

    track = db.session.get(Track, track_id)
    if not track:
        return jsonify(success=False, message="Track not found.")

    favourite = UserFavourite.query.filter_by(user_id=current_user.id, track_id=track_id).first()

    if favourite:
        db.session.delete(favourite)
        db.session.commit()
        return jsonify(success=True, message="Removed from favourites.")
    else:
        new_fav = UserFavourite(user_id=current_user.id, track_id=track_id)
        db.session.add(new_fav)
        db.session.commit()
        return jsonify(success=True, message="Added to favourites.")
    
@app.route('/list_audio_files')
def list_audio_files():
    files = os.listdir(app.config['UPLOAD_FOLDER'])
    return jsonify(files)

@app.route('/list_video_files')
def list_video_files():
    files = os.listdir(app.config['UPLOAD_FOLDER'])
    return jsonify(files)

# Ensure the upload folder exists
if not os.path.exists(app.config['UPLOAD_FOLDER']):
    os.makedirs(app.config['UPLOAD_FOLDER'])

@app.route("/artists/")
@login_required
def artists():
    if not current_user.is_authenticated:
        return redirect(url_for("login"))  # Prevents errors if user somehow isn't authenticated

    user = current_user
    user_id = current_user.id
    title = "MusicChain - Artists"
    search_query = request.args.get('search_query', '')

    # Query users who have uploaded tracks
    users_with_tracks = (
        User.query
        .join(Track, Track.user_id == User.id)
        .filter(Track.id.isnot(None))  # Ensures only users with tracks are included
    )

    # Apply search filter (e.g., username or genre)
    if search_query:
        users_with_tracks = users_with_tracks.filter(
            (User.username.ilike(f"%{search_query}%")) |
            (Track.artistname.ilike(f"%{search_query}%")) |
            (Track.genre.ilike(f"%{search_query}%"))
        )

    # Fetch additional track data, track IDs, and the first track
    tracks_data, track_ids, track = fetch_tracks_data(user_id)

    # Fetch user status from the session (default to "guest" if missing)
    user_status = session.get('user_status', 'guest')

    # Safely get the track name if `track` is not None
    trackname = track.trackname if isinstance(track, Track) else None

    # Render the template with all necessary data
    return render_template(
        'artists.html',
        title=title,
        user=user,
        users=users_with_tracks,
        user_status=user_status,
        trackname=trackname,
        tracks_data=tracks_data,
        track_ids=track_ids,
        user_id=user_id,
        search_query=search_query,
        nonce=getattr(g, 'nonce', None)  # Prevents `AttributeError` if `g.nonce` is missing
    )

UPLOAD_DIR = 'static/uploads'

@app.route('/static/uploads/<path:filename>')
def serve_file(filename):
    # Decode the filename to handle spaces and other URL-encoded characters
    filename = unquote(filename)  # URL-decoding the filename
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    
    # Check if the file exists
    if not os.path.isfile(file_path):
        abort(404, description="Resource not found")
    
    # Return the file from the upload folder
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)
    

@app.route('/get_image_url')
def get_image_url():
    # Example dynamic filename from a request parameter
    filename = request.args.get('filename')
    
    if not filename:
        abort(400, "Filename is required")
    
    # URL-encode the filename
    encoded_filename = quote(filename)
    
    # Generate URL to serve the file
    file_url = url_for('serve_file', filename=encoded_filename)
    
    return f'<img src="{file_url}" alt="Waveform Image">'



from sqlalchemy.orm import sessionmaker
from sqlalchemy import create_engine

# Define your database URL (adjust as necessary for your database configuration)
DATABASE_URL = 'mysql://root:KickerZ123-913132579@localhost/MusicChainDatabase'

# Create the SQLAlchemy engine
engine = create_engine(DATABASE_URL)

# Create a configured "Session" class
Session = sessionmaker(bind=engine)

# Create a session instance
db_session = Session()

# Ensure soundfile is installed and ready to process audio
def process_audio(audio_file_path, output_file_path, target_dBFS=-20.0):
    try:
        # Check if the audio file exists
        if not os.path.exists(audio_file_path):
            raise FileNotFoundError(f"Audio file does not exist: {audio_file_path}")

        # Load the audio file
        y, sr = librosa.load(audio_file_path, sr=None)

        # Compute the current dBFS
        rms = np.sqrt(np.mean(np.square(y)))
        current_dBFS = 20 * np.log10(rms) if rms > 0 else -np.inf
        
        # Calculate the gain needed to achieve the target dBFS
        gain_dB = target_dBFS - current_dBFS
        gain = 10 ** (gain_dB / 20)
        
        # Apply the gain to the audio signal
        y_adjusted = y * gain
        
        # Save the processed audio to a new file
        sf.write(output_file_path, y_adjusted, sr)
        
        print(f"Audio processed and saved to {output_file_path}")

    except FileNotFoundError as fnf_error:
        print(fnf_error)
    except Exception as e:
        print(f"Error: {e}")

def generate_waveform_image(audio_file_path, output_image_path):
    try:
        # Load the audio file
        y, sr = librosa.load(audio_file_path, sr=None)
        
        # Normalize the waveform to the range [-1, 1]
        y = y / np.max(np.abs(y))
        
        # Generate time axis in seconds
        times = np.linspace(0, len(y) / sr, len(y))
        
        # Apply smoothing to the waveform for better visual appearance
        y_smoothed = uniform_filter1d(y, size=5)
        
        # Plot the waveform with a black background
        plt.figure(figsize=(10, 4), facecolor='black')  # Set figure background to black
        ax = plt.gca()
        ax.set_facecolor('black')  # Set plot background to black
        plt.plot(times, y_smoothed, color='#FF0000')  # Waveform color
        
        # Plot the waveform
        plt.figure(figsize=(10, 4))
        plt.plot(times, y_smoothed, color='#FF0000')
        plt.title('Waveform')
        plt.xlabel('Time (s)')
        plt.ylabel('Amplitude')
        plt.grid(True)
        
        # Save the figure
        plt.savefig(output_image_path, bbox_inches='tight', facecolor='black')
        plt.close()
        
    except Exception as e:
        print(f"Error generating waveform image: {e}")

def insert_data(conn, data):
    try:
        with conn:
            conn.execute('INSERT INTO musicchain_Data (id, ...) VALUES (?, ...)', (data['id'], ...))
    except sqlite3.IntegrityError as e:
        print(f"Error inserting data: {e}")

def allowed_file(filename, allowed_extensions):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in allowed_extensions

# Check if the audio file can be opened
def check_audio_file(audio_file_path):
    try:
        with sf.SoundFile(audio_file_path) as f:
            print(f.format, f.samplerate, f.channels)
    except Exception as e:
        print("Invalid audio file:", e)

import sqlite3

def insert_data(conn, data):
    try:
        with conn:
            conn.execute('INSERT INTO musicchain_Data (id, ...) VALUES (?, ...)', (data['id'], ...))
    except sqlite3.IntegrityError as e:
        print(f"Error inserting data: {e}")

def allowed_file(filename, allowed_extensions):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in allowed_extensions

def extract_audio_from_video(video_file_path, audio_output_path):
    try:
        if not os.path.exists(video_file_path):
            raise FileNotFoundError(f"Video file does not exist: {video_file_path}")

        video = VideoFileClip(video_file_path)
        audio = video.audio
        audio.write_audiofile(audio_output_path)
        print(f"Audio extracted and saved to {audio_output_path}")
    except Exception as e:
        print(f"Error extracting audio: {e}")

def normalize_audio(audio_file_path, output_file_path, target_dBFS=-20.0):
    try:
        if not os.path.exists(audio_file_path):
            raise FileNotFoundError(f"Audio file does not exist: {audio_file_path}")

        y, sr = librosa.load(audio_file_path, sr=None)
        rms = np.sqrt(np.mean(np.square(y)))
        current_dBFS = 20 * np.log10(rms) if rms > 0 else -np.inf
        gain_dB = target_dBFS - current_dBFS
        gain = 10 ** (gain_dB / 20)
        y_adjusted = y * gain
        sf.write(output_file_path, y_adjusted, sr)

        print(f"Audio normalized and saved to {output_file_path}")
    except Exception as e:
        print(f"Error normalizing audio: {e}")

def generate_waveform_image(audio_file_path, output_image_path):
    try:
        y, sr = librosa.load(audio_file_path, sr=None)
        y = y / np.max(np.abs(y))
        times = np.linspace(0, len(y) / sr, len(y))
        y_smoothed = uniform_filter1d(y, size=5)

        plt.figure(figsize=(10, 4), facecolor='black')
        ax = plt.gca()
        ax.set_facecolor('black')
        plt.plot(times, y_smoothed, color='#FF0000')
        plt.axis('off')
        plt.savefig(output_image_path, bbox_inches='tight', facecolor='black', pad_inches=0)
        plt.close()
        print(f"Waveform image saved to {output_image_path}")
    except Exception as e:
        print(f"Error generating waveform image: {e}")

@app.route('/user/<username>/upload_track', methods=['GET', 'POST'])
@login_required
def upload_track(username):
    user = current_user if current_user.is_authenticated else None
    user_status = session.get('user_status', {}) 

    background_image = request.files.get('background_image')
    video = request.files.get('video')
    audio = request.files.get('audio')

    if not get_remaining_uploads(current_user):
        flash('⚠️ Upload limit reached for your Membership.', 'warning')
        return redirect(request.referrer or url_for('index'))

    if audio and video:
        flash("⚠️ You can only upload either an audio or a video file, not both.", "error")
        return redirect(request.url)

    if request.method == 'POST':
        app.logger.debug(f"Form data: {request.form}")
        app.logger.debug(f"Uploaded files: {request.files}")
        app.logger.debug(f"Audio: {audio}, Video: {video}, Background: {background_image}")

        try:
            if not (audio or video):
                flash('⚠️ You must upload either an audio or a video file.')
                return redirect(request.url)

            artistname = request.form.get('artistname')
            trackname = request.form.get('trackname')
            title = request.form.get('title')
            genre = request.form.get('genre')
            description = request.form.get('description', '#iThreeMusicChain!')
            track_image_file = request.files.get('track_image')
            background_image_file = request.files.get('background_image')

            existing_artist = Track.query.filter_by(artistname=artistname).first()
            if existing_artist:
                existing_track = Track.query.filter_by(artist_id=existing_artist.id, trackname=trackname).first()
                if existing_track:
                    flash('⚠️ This Track from this Artist is already uploaded.')
                    return redirect(request.url)

            if not (artistname and trackname and title):
                flash('⚠️ Please fill out all required fields')
                return redirect(request.url)

            save_dir = app.config['UPLOAD_FOLDER']

            if audio:
                filename = secure_filename(audio.filename.strip())
                if allowed_file(filename, {'mp3', 'wav', 'flac', 'mp4'}):
                    unique_filename = f"{uuid.uuid4()}_{filename}"
                    audio_file_path = os.path.join(save_dir, unique_filename)
                    audio.save(audio_file_path)

                    # Try to read duration
                    try:
                        mutagen_audio = MutagenFile(audio_file_path)
                        duration_seconds = mutagen_audio.info.length if mutagen_audio and mutagen_audio.info else 0
                        duration_minutes = duration_seconds / 60
                    except Exception as e:
                        app.logger.error(f"⚠️ Failed to read audio metadata: {e}")
                        flash('⚠️ Failed to process the audio file. Please upload a valid MP3/WAV/FLAC file.')
                        return redirect(request.url)

                    track_type = "mix" if duration_minutes > 13 else "song"

                    # Save optional images
                    track_image_filename = None
                    if track_image_file and allowed_file(track_image_file.filename, {'jpg', 'jpeg', 'png'}):
                        track_image_filename = secure_filename(track_image_file.filename)
                        track_image_file.save(os.path.join(save_dir, track_image_filename))

                    background_image_filename = None
                    if background_image_file and allowed_file(background_image_file.filename, {'jpg', 'jpeg', 'png'}):
                        background_image_filename = secure_filename(background_image_file.filename)
                        background_image_file.save(os.path.join(save_dir, background_image_filename))

                    waveform_filename = unique_filename + '.png'
                    waveform_file_path = os.path.join(save_dir, waveform_filename)
                    generate_waveform_image(audio_file_path, waveform_file_path)

                    artist_instance = Artist.query.filter_by(name=artistname).first()
                    if not artist_instance:
                        artist_instance = Artist(name=artistname)
                        db.session.add(artist_instance)
                        db.session.commit()

                    artistname = artist_instance.name

                    new_track = Track(
                        user_id=user.id if user else None,
                        artist_id=artist_instance.id,
                        artistname=artistname,
                        trackname=trackname,
                        title=title,
                        audio_filename=unique_filename,
                        track_image_filename=track_image_filename,
                        waveform_image_filename=waveform_filename,
                        background_image_filename=background_image_filename,
                        video_filename=None,
                        genre=genre,
                        description=description,
                        type=track_type
                    )
                else:
                    flash('⚠️ Invalid audio file format')
                    return redirect(request.url)

            elif video:
                filename = secure_filename(video.filename.strip())
                if allowed_file(filename, {'mp4', 'mov', 'avi'}):
                    unique_filename = f"{uuid.uuid4()}_{filename}"
                    video_file_path = os.path.join(save_dir, unique_filename)
                    video.save(video_file_path)

                    extracted_audio_path = os.path.join(save_dir, f"{uuid.uuid4()}_extracted.wav")
                    normalize_audio_path = os.path.join(save_dir, f"{uuid.uuid4()}_normalized.wav")

                    extract_audio_from_video(video_file_path, extracted_audio_path)
                    normalize_audio(extracted_audio_path, normalize_audio_path)

                    waveform_filename = f"{uuid.uuid4()}_waveform.png"
                    waveform_image_path = os.path.join(save_dir, waveform_filename)
                    generate_waveform_image(normalize_audio_path, waveform_image_path)

                    track_image_filename = None
                    if track_image_file and allowed_file(track_image_file.filename, {'jpg', 'jpeg', 'png'}):
                        track_image_filename = secure_filename(track_image_file.filename)
                        track_image_file.save(os.path.join(save_dir, track_image_filename))

                    track_type = "mix"

                    artist_instance = Artist.query.filter_by(name=artistname).first()
                    if not artist_instance:
                        artist_instance = Artist(name=artistname)
                        db.session.add(artist_instance)
                        db.session.commit()

                    artistname = artist_instance.name

                    new_track = Track(
                        user_id=user.id if user else None,
                        artist_id=artist_instance.id,
                        artistname=artistname,
                        trackname=trackname,
                        title=title,
                        video_filename=unique_filename,
                        track_image_filename=track_image_filename,
                        background_image_filename=None,
                        waveform_image_filename=waveform_filename,
                        genre=genre,
                        description=description,
                        type=track_type,
                        audio_filename=None
                    )
                else:
                    flash('⚠️ Invalid video file format')
                    return redirect(request.url)

            # Get the user's current tier
            user_tier = user.badge or "Iron"
            tier_rules = TIER_UPLOAD_RULES.get(user_tier, TIER_UPLOAD_RULES["Iron"])


            # Deduct fuel and gas costs based on user's tier
            user.pinteraction_balance -= tier_rules["pinteraction_balance"]
            user.tinteraction_balance -= tier_rules["tinteraction_balance"]
            user.fuel_balance -= tier_rules["fuel_cost"]
            user.gas_balance += tier_rules["gas_gain"]

            db.session.commit()

            db.session.add(new_track)
            db.session.commit()

            flash(f'🚀 Track uploaded successfully. Fuel and gas have been adjusted according to your {user_tier} tier.🚀 '
                f'💥⚡🔥Pinteraction cost: {tier_rules["pinteraction_balance"]}🔥 | 📼Tinteraction cost: {tier_rules["tinteraction_balance"]}📼⚡💥'
                f'Fuel cost: {tier_rules["fuel_cost"]}⛽ | Gas gain: {tier_rules["gas_gain"]}. 💨 ', 'success')

            return redirect(url_for('library', user=user, user_status=user_status))

        except IntegrityError as ie:
            app.logger.error(f"⚠️ IntegrityError: {ie}")
            db.session.rollback()
            flash('⚠️ Integrity error occurred while handling the upload. Please check your data.')
            return redirect(request.url)
        except Exception as e:
            app.logger.error(f"⚠️ An error occurred while handling the upload: {e}")
            flash('⚠️ An error occurred while handling the upload. Please try again.')
            return redirect(request.url)

    return render_template('upload_track.html', user=user, username=username, user_status=user_status)

@app.route('/waveforms/<filename>')
def serve_waveform(filename):
    """
    Serves the waveform image file from the waveform directory.
    """
    return send_from_directory(app.config['WAVEFORM_FOLDER'], filename)

def generate_waveform_output_path(filename, save_dir):
    """
    Generates the output path for the waveform image based on the input file path.
    """
    base_name, _ = os.path.splitext(filename)
    return os.path.join(save_dir, f"{base_name}_waveform.jpg")

from urllib.parse import quote_plus
from math import ceil

@app.route('/user/<username>/uploaded_tracks/<int:track_id>', methods=['GET'])
@login_required
def uploaded_tracks(username, track_id):
    user = User.query.filter_by(username=username).first_or_404()
    track = Track.query.filter_by(id=track_id, user_id=user.id).first() if track_id else None
    user_tracks = Track.query.filter_by(user_id=user.id).all() or []

    per_page = 13
    page = request.args.get('page', 1, type=int)

    # Constants for MCCC calculations
    MCCC_PER_SEC_LISTENER = 0
    MCCC_PER_SEC_CREATOR = 0.00000000361
    MCCC_PER_SEC_CHAIN = 0

    FUEL_PER_SEC_LISTENER = 0
    FUEL_PER_SEC_CREATOR = 0.0000000045313
    FUEL_PER_SEC_CHAIN = 0

    GAS_PER_SEC_LISTENER = 0
    GAS_PER_SEC_CREATOR = -0.0000000131
    GAS_PER_SEC_CHAIN = 0

    uploaded_tracks = []

    for t in user_tracks:
        playtime = t.playtime or 0
        like_count = len(t.likes) if hasattr(t, 'likes') else 0
        repost_count = len(t.reposts) if hasattr(t, 'reposts') else 0
        comment_count = len(t.comments) if hasattr(t, 'comments') else 0
        track_followers_count = t.track_followers_count or 0
        downloads_count = t.downloads_count or 0

        # MCCC calculations per track
        listener_mccc = round(playtime * MCCC_PER_SEC_LISTENER, 10)
        creator_mccc = round(playtime * MCCC_PER_SEC_CREATOR, 10)
        chain_mccc = round(playtime * MCCC_PER_SEC_CHAIN, 10)
        likes_mccc = like_count * 0.00016
        boosts_mccc = repost_count * 0.00016
        followers_mccc = track_followers_count * 0.02516
        downloads_mccc = downloads_count * 0.33316
        comments_mccc = comment_count * 0.00016

        total_mccc = round(
            listener_mccc + creator_mccc + chain_mccc +
            likes_mccc + boosts_mccc + followers_mccc +
            downloads_mccc + comments_mccc, 10
        )

        listener_fuel = round(playtime * FUEL_PER_SEC_LISTENER, 10)
        creator_fuel = round(playtime * FUEL_PER_SEC_CREATOR, 10)
        chain_fuel = round(playtime * FUEL_PER_SEC_CHAIN, 10)
        likes_fuel = like_count * 0.0062
        boosts_fuel = repost_count * 0.0012
        followers_fuel = track_followers_count * 0.0012
        downloads_fuel = downloads_count * 0.0012
        comments_fuel = comment_count * 0.0037

        total_fuel = round(
            listener_fuel + creator_fuel + chain_fuel +
            likes_fuel + boosts_fuel + followers_fuel +
            downloads_fuel + comments_fuel, 10
        )

        listener_gas = round(playtime * GAS_PER_SEC_LISTENER, 10)
        creator_gas = round(playtime * GAS_PER_SEC_CREATOR, 10)
        chain_gas = round(playtime * GAS_PER_SEC_CHAIN, 10)
        likes_gas = like_count * -0.0028
        boosts_gas = repost_count * 0.0022
        followers_gas = track_followers_count * -0.0028
        downloads_gas = downloads_count * -0.0028
        comments_gas = comment_count * -0.0003

        total_gas = round(
            listener_gas + creator_gas + chain_gas +
            likes_gas + boosts_gas + followers_gas +
            downloads_gas + comments_gas, 10
        )

        uploaded_tracks.append({
            'track': t.to_dict(),
            'encoded_title': quote_plus(t.trackname),
            'listenings': t.listenings or 0,
            'playtime': playtime,
            'formatted_playtime': format_time(playtime) if playtime else '0:00',
            'like_count': like_count,
            'repost_count': repost_count,
            'track_followers_count': track_followers_count,
            'downloads_count': downloads_count,
            'comment_count': comment_count,
            'genre': t.genre or 'Unknown',
            'listener_mccc': listener_mccc,
            'creator_mccc': creator_mccc,
            'chain_mccc': chain_mccc,
            'likes_mccc': likes_mccc,
            'boosts_mccc': boosts_mccc,
            'followers_mccc': followers_mccc,
            'downloads_mccc': downloads_mccc,
            'comments_mccc': comments_mccc,
            'total_mccc': total_mccc,
            'listener_fuel': listener_fuel,
            'creator_fuel': creator_fuel,
            'chain_fuel': chain_fuel,
            'likes_fuel': likes_fuel,
            'boosts_fuel': boosts_fuel,
            'followers_fuel': followers_fuel,
            'downloads_fuel': downloads_fuel,
            'comments_fuel': comments_fuel,
            'total_fuel': total_fuel,
            'listener_gas': listener_gas,
            'creator_gas': creator_gas,
            'chain_gas': chain_gas,
            'likes_gas': likes_gas,
            'boosts_gas': boosts_gas,
            'followers_gas': followers_gas,
            'downloads_gas': downloads_gas,
            'comments_gas': comments_gas,
            'total_gas': total_gas,
            'available_owner_gas': user.gas_balance or 0
        })

    total_pages = ceil(len(uploaded_tracks) / per_page)
    paginated_tracks = uploaded_tracks[(page - 1) * per_page: page * per_page]

    return render_template(
        'uploaded_tracks.html',
        user=user,
        track=track,
        title="📊 Your Uploaded Tracks 📊",
        uploaded_tracks=paginated_tracks,
        track_id=track_id,
        page=page,
        total_pages=total_pages
    )


def get_followed_users(user):
    # Assuming `followed` is a relationship defined in the User model
    return user.followers.all()  # Fetch all users that the current user follows

@app.route('/user/<int:user_id>/tinteractions/<int:track_id>/<string:username>')
@login_required
def TInteractions(user_id, track_id, username):
    # Constants for MCCC calculations
    MCCC_PER_SEC_LISTENER = 0.0000003521316
    FUEL_PER_SEC_LISTENER = -0.0000007
    GAS_PER_SEC_LISTENER = 0.0000003
    LIKE_MCCC = 0.00023
    LIKE_FUEL = -0.00850
    LIKE_GAS = -0.00023
    BOOST_MCCC = 0.00039
    BOOST_FUEL = -0.00350
    BOOST_GAS = -0.00380
    FOLLOW_MCCC = -0.02477
    FOLLOW_FUEL = -0.00350
    FOLLOW_GAS = 0.00120
    DOWNLOAD_MCCC = -0.33277
    DOWNLOAD_FUEL = -0.00350
    DOWNLOAD_GAS = 0.00120
    COMMENT_MCCC = 0.00023
    COMMENT_FUEL = -0.00100
    COMMENT_GAS = -0.00130

    user = User.query.filter_by(username=username).first_or_404()
    tracks = Track.query.filter_by(user_id=user.id).all()
    track = db.session.get(Track, track_id)
    other_tracks = Track.query.filter(Track.user_id != user.id).all()

    per_page = 31
    page = request.args.get('page', 1, type=int)

    interactions_data = []

    for t in other_tracks:
        listenings = UserListening.query.filter_by(user_id=user.id, track_id=t.id).all()
        listenings_count = len(listenings)
        total_playtime = sum(l.playtime for l in listenings)

        liked = t.like_count > 0
        reposted = t.repost_count > 0
        downloaded = t.downloads_count > 0
        followed = t.track_followers_count > 0
        commented = t.comment_count > 0

        if liked or reposted or downloaded or followed or commented or listenings_count:
            # Calculate MCCC components
            listener_mccc = round(total_playtime * MCCC_PER_SEC_LISTENER, 10)
            likes_mccc = (t.like_count or 0) * LIKE_MCCC
            boosts_mccc = (t.repost_count or 0) * BOOST_MCCC
            followers_mccc = (t.track_followers_count or 0) * FOLLOW_MCCC
            downloads_mccc = (t.downloads_count or 0) * DOWNLOAD_MCCC
            comments_mccc = (t.comment_count or 0) * COMMENT_MCCC
            total_mccc = round(
                listener_mccc +
                likes_mccc + boosts_mccc + followers_mccc +
                downloads_mccc + comments_mccc, 10
            )
            listener_fuel = round(total_playtime * FUEL_PER_SEC_LISTENER, 10)
            likes_fuel = (t.like_count or 0) * LIKE_FUEL
            boosts_fuel = (t.repost_count or 0) * BOOST_FUEL
            followers_fuel = (t.track_followers_count or 0) * FOLLOW_FUEL
            downloads_fuel = (t.downloads_count or 0) * DOWNLOAD_FUEL
            comments_fuel = (t.comment_count or 0) * COMMENT_FUEL
            total_fuel = round(
                listener_fuel +
                likes_fuel + boosts_fuel + followers_fuel +
                downloads_fuel + comments_fuel, 10
            )
            listener_gas = round(total_playtime * GAS_PER_SEC_LISTENER, 10)
            likes_gas = (t.like_count or 0) * LIKE_GAS
            boosts_gas = (t.repost_count or 0) * BOOST_GAS
            followers_gas = (t.track_followers_count or 0) * FOLLOW_GAS
            downloads_gas = (t.downloads_count or 0) * DOWNLOAD_GAS
            comments_gas = (t.comment_count or 0) * COMMENT_GAS
            total_gas = round(
                listener_gas +
                likes_gas + boosts_gas + followers_gas +
                downloads_gas + comments_gas, 10
            )

            interactions_data.append({
                'track': t.to_dict(),
                'encoded_title': t.trackname.replace(" ", "+"),
                'liked': liked,
                'reposted': reposted,
                'downloaded': downloaded,
                'followed': followed,
                'commented': commented,
                'listenings_count': listenings_count,
                'total_playtime': total_playtime,
                'genre': t.genre,
                'artist': t.artistname,
                'track_id': t.id,
                'listener_mccc': listener_mccc,
                'total_mccc': total_mccc,
                'listener_fuel': listener_fuel,
                'total_fuel': total_fuel,
                'listener_gas': listener_gas,
                'total_gas': total_gas,
            })

    total_pages = ceil(len(interactions_data) / per_page)
    paginated_data = interactions_data[(page - 1) * per_page: page * per_page]

    return render_template(
        'TInteractions.html',
        user=user,
        track=track,
        tracks=tracks,
        interactions_data=paginated_data,
        title="📊 TInteractions 📊",
        page=page,
        total_pages=total_pages
    )

@app.route('/user/<int:user_id>/pinteractions')
@login_required
def PInteractions(user_id):
    from math import ceil
    from datetime import datetime
    import json

    user = db.session.get(User, user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404

    per_page = 31
    page = request.args.get('page', 1, type=int)

    # Fetch PInteractions where this user is either sender or receiver
    pias = (
        db.session.query(PInteraction)
        .filter(
            (PInteraction.user_id == user.id) |
            (PInteraction.target_user_id == user.id)
        )
        .order_by(PInteraction.timestamp.desc())
        .all()
    )

    PINTERACTION_REWARDS = {
        'stalk': {'mccc': 0.25, 'fuel': 0.031, 'gas': 0.13},
        'hugg': {'mccc': 0, 'fuel': 0.52, 'gas': 1.03},
        'promote': {'mccc': 0.025, 'fuel': 0, 'gas': 2.13},
        'collab_request': {'mccc': 0.0013, 'fuel': 2.13, 'gas': 0},
        'inspire': {'mccc': 0.5, 'fuel': 1.31, 'gas': 0.013},
        'propose_trade': {'mccc': 0.075, 'fuel': 0.075, 'gas': 0.075},
        'favourite': {'mccc': 0.025, 'fuel': 1.013, 'gas': 1.75},
        'mentor': {'mccc': 2.13, 'fuel': 1, 'gas': 1},
        'send_gift': {'mccc': 1, 'fuel': 1, 'gas': 1},
        'remix_request': {'mccc': 0.031, 'fuel': 0.025, 'gas': 0.876},
        'mindblown': {'mccc': 1.25, 'fuel': 2.31, 'gas': 3.1},
        'peek': {'mccc': 0.049, 'fuel': 0.021, 'gas': 0.043},
    }

    history_data = []
    for pia in pias:
        reward = PINTERACTION_REWARDS.get(pia.interaction_type, {'mccc': 0, 'fuel': 0, 'gas': 0})
        sender = db.session.get(User, pia.user_id)
        receiver = db.session.get(User, pia.target_user_id)
        history_data.append({
            'id': pia.id,
            'interaction_type': pia.interaction_type,
            'timestamp': pia.timestamp,
            'mccc': reward['mccc'],
            'fuel': reward['fuel'],
            'gas': reward['gas'],
            'direction': 'sent' if pia.user_id == user.id else 'received',
            'sender': sender.username if sender else 'Unknown',
            'receiver': receiver.username if receiver else 'Unknown',
        })

    total_pages = ceil(len(history_data) / per_page)
    paginated_data = history_data[(page - 1) * per_page: page * per_page]

    return render_template(
        'PInteractions.html',
        user=user,
        interactions_data=paginated_data,
        page=page,
        total_pages=total_pages,
        title="📊 PInteractions 📊"
    )

@app.route('/track/<int:track_id>/genre')
@login_required
def genre(track_id):
    title = "MusicChain - Genre"  # Adjust the title as needed
    user_status = session.get('user_status')
    user = current_user
    page = request.args.get('page', 1, type=int)

    # Retrieve the specific track
    track = Track.query.get_or_404(track_id)

    track_type = request.args.get('track_type')
    has_video = request.args.get('has_video')
    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')


    per_page = 13  # Customize how many tracks per page

    query = db.session.query(Track, User.username).join(User, Track.user_id == User.id)

    if track_type == 'song':
        query = query.filter(Track.type == 'song')
    elif track_type == 'mix':
        query = query.filter(Track.type == 'mix')

    if has_video == 'video':
        query = query.filter(Track.video_filename.isnot(None))
    elif has_video == 'novideo':
        query = query.filter(Track.video_filename.is_(None))

    if search_query:
        try:
            if filter_by == 'username':
                query = query.filter(User.username.ilike(f"%{search_query}%"))
            elif filter_by == 'genre':
                query = query.filter(Track.genre.ilike(f"%{search_query}%"))
            elif filter_by == 'created_at':
                search_date = datetime.strptime(search_query, '%Y-%m-%d')
                query = query.filter(Track.uploaded_at >= search_date)
            elif filter_by == 'user_id' and search_query.isdigit():
                query = query.filter(Track.user_id == int(search_query))
        except ValueError as e:
            logger.error(f"Filtering error: {e}")

    total_tracks = query.count()
    total_pages = ceil(total_tracks / per_page)

    tracks_data = query.order_by(Track.uploaded_at.desc()).offset((page - 1) * per_page).limit(per_page).all()
    MCCC_PER_SEC_LISTENER = 0.0000003521316
    MCCC_PER_SEC_CREATOR = 0.00000000361
    MCCC_PER_SEC_CHAIN = 0.00000000301

    # Initialize accumulators
    total_mccc_listener = 0.0
    total_mccc_creator = 0.0
    total_mccc_chain = 0.0
    total_mccc_combined = 0.0

    processed_tracks_data = []

    for track, username in tracks_data:
        playtime = track.playtime or 0

        playtime = track.playtime or 0

        listener_mccc = round(playtime * MCCC_PER_SEC_LISTENER, 10)
        creator_mccc = round(playtime * MCCC_PER_SEC_CREATOR, 10)
        chain_mccc = round(playtime * MCCC_PER_SEC_CHAIN, 10)
        likes_mccc = (track.like_count or 0) * 0.000466
        boosts_mccc = (track.repost_count or 0) * 0.000466
        followers_mccc = (track.track_followers_count or 0) * 0.02477
        downloads_mccc = (track.downloads_count or 0) * 0.33277
        comments_mccc = (track.comment_count or 0) * 0.000466
        total_mccc = round(listener_mccc + creator_mccc + chain_mccc + likes_mccc + boosts_mccc + followers_mccc + downloads_mccc + comments_mccc, 10)

        # Accumulate totals
        total_mccc_listener += listener_mccc
        total_mccc_creator += creator_mccc
        total_mccc_chain += chain_mccc
        total_mccc_combined += total_mccc

        processed_tracks_data.append({
            'id': track.id,
            'title': track.title,
            'artistname': track.artistname,
            'username': username,
            'encoded_title': quote_plus(track.title),
            'genre': track.genre,
            'uploaded_at': track.uploaded_at,
            'audio_filename': track.audio_filename,
            'track_image_filename': track.track_image_filename,
            'background_image_filename': track.background_image_filename,
            'video_filename': track.video_filename,
            'listenings': track.listenings,
            'playtime': playtime,
            'like_count': track.like_count,
            'repost_count': track.repost_count,
            'track_followers_count': track.track_followers_count,
            'downloads_count': track.downloads_count,
            'description': track.description,
            'type': track.type,
            'listener_mccc': listener_mccc,
            'creator_mccc': creator_mccc,
            'chain_mccc': chain_mccc,
            'total_mccc': total_mccc,
            'available_owner_gas': owner.gas_balance or 0 
        })


    # Retrieve comment counts for all tracks
    try:
        comment_counts = (
            db.session.query(UserComments.track_id, db.func.count().label('comment_count'))
            .group_by(UserComments.track_id)
            .all()
        )
        comment_count_dict = {track_id: count for track_id, count in comment_counts}
        logger.debug(f'Comment Count Dictionary: {comment_count_dict}')  # Debugging output
    except Exception as e:
        logger.error(f"Error retrieving comment counts: {e}")
        comment_count_dict = {}
    
    # Retrieve followed users
    session = Session()
    try:
        followed_users = {follow.follower_id for follow in TrackFollower.query.filter_by(followed_id=user.id).all()}
    except Exception as e:
        logger.error(f"Error retrieving followed users: {e}")
        followed_users = set()
    finally:
        session.close()

    # Enrich track data
    all_tracks_data = [repost["track"] for repost in reposted_tracks]
    enriched_tracks_data = enrich_track_data(all_tracks_data, processed_tracks_data, followed_users)

    # Add comment count to each track
    for track_data in enriched_tracks_data:
        track_id = track_data.get('id')
        track_data['comment_count'] = comment_count_dict.get(track_id, 0)
        logger.debug(f"Track ID: {track_id}, Comment Count: {track_data['comment_count']}")  # Debugging output

    # Encode the track titles for URL
    for track_data in enriched_tracks_data:
        track_data['encoded_title'] = quote_plus(track_data['title'])

    # Pass the current track and all tracks to the template
    return render_template(
        'genre.html',
        title=title,
        tracks_data=enriched_tracks_data,
        user=user,
        user_status=user_status,
        track=track,
        search_query=search_query,
        filter_by=filter_by,
        track_type=track_type,
        has_video=has_video,
        page=page,
        total_pages=total_pages,
        total_mccc_listener=total_mccc_listener,
        total_mccc_creator=total_mccc_creator,
        total_mccc_chain=total_mccc_chain,
        total_mccc_combined=total_mccc_combined
    )


@app.route('/track/<int:track_id>/genres')
@login_required
def genres(track_id):
    user_status = session.get('user_status')
    user = current_user
    track = Track.query.get_or_404(track_id)
    tracks_data = get_all_tracks_data()

    followed_users = get_followed_users(user)
    enriched_tracks_data = enrich_track_data(tracks_data, followed_users)
    # Pass the first track or whatever track you're focusing on
    track = enriched_tracks_data[0] if enriched_tracks_data else None
    title = f"tracks"
    return render_template('genres.html', track=track, tracks_data=enriched_tracks_data, title=title, user=user, user_status=user_status)

def add_download(user_id, track_id, count):
    try:
        # Check if the download entry already exists
        existing_download = db.session.query(Download).filter_by(user_id=user_id, track_id=track_id).first()
        
        if existing_download:
            # Update the existing record
            existing_download.count += count
            db.session.commit()
        else:
            # Create a new download record
            new_download = Download(user_id=user_id, track_id=track_id, download_date=datetime.utcnow(), count=count)
            db.session.add(new_download)
            db.session.commit()
    except IntegrityError:
        db.session.rollback()
        # Handle the case where the record already exists in case of a race condition
        existing_download = db.session.query(Download).filter_by(user_id=user_id, track_id=track_id).first()
        if existing_download:
            existing_download.count += count
            db.session.commit()

@app.route('/track/<int:track_id>/descriptions', methods=['GET'])
@login_required
def descriptions(track_id):
    title = "MusicChain - Descriptions"
    user_status = session.get('user_status')
    user = current_user

    # Constants
    MCCC_PER_SEC_LISTENER = 0.0000003521316
    MCCC_PER_SEC_CREATOR = 0.00000000361
    MCCC_PER_SEC_CHAIN = 0.00000000301

    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')

    # Retrieve the selected track
    track = Track.query.get_or_404(track_id)
    owner = track.user  # get the owner for gas_balance

    # Base query
    query = db.session.query(Track, User).join(User, Track.user_id == User.id)

    if search_query:
        try:
            if filter_by == 'username':
                query = query.filter(User.username.ilike(f"%{search_query}%"))
            elif filter_by == 'genre':
                query = query.filter(Track.genre.ilike(f"%{search_query}%"))
            elif filter_by == 'trackname':
                query = query.filter(Track.trackname.ilike(f"%{search_query}%"))
            elif filter_by == 'created_at':
                search_date = datetime.strptime(search_query, '%Y-%m-%d')
                query = query.filter(Track.uploaded_at >= search_date)
            elif filter_by == 'user_id' and search_query.isdigit():
                query = query.filter(Track.user_id == int(search_query))
        except ValueError as e:
            app.logger.error(f"Filtering error: {e}")

    # Comment Descriptions
    try:
        descriptions = db.session.query(Track.id, Track.description).filter(Track.description.isnot(None)).all()
        descriptions_dict = {track_id: description for track_id, description in descriptions}
    except Exception as e:
        app.logger.error(f"Error retrieving descriptions: {e}")
        descriptions_dict = {}

    # Followed artists
    try:
        followed_artists = {
            follow.follower_id for follow in TrackFollower.query.filter_by(followed_id=user.id).all()
        }
    except Exception as e:
        app.logger.error(f"Error retrieving followed artists: {e}")
        followed_artists = set()

    # Calculate MCCC & Gas for the selected track
    playtime = track.playtime or 0

    listener_mccc = round(playtime * MCCC_PER_SEC_LISTENER, 10)
    creator_mccc = round(playtime * MCCC_PER_SEC_CREATOR, 10)
    chain_mccc = round(playtime * MCCC_PER_SEC_CHAIN, 10)
    likes_mccc = (track.like_count or 0) * 0.000466
    boosts_mccc = (track.repost_count or 0) * 0.000466
    followers_mccc = (track.track_followers_count or 0) * 0.02477
    downloads_mccc = (track.downloads_count or 0) * 0.33277
    comments_mccc = (track.comment_count or 0) * 0.000466
    total_mccc = round(listener_mccc + creator_mccc + chain_mccc + likes_mccc + boosts_mccc + followers_mccc + downloads_mccc + comments_mccc, 10)

    tracks_data = query.all()

    # Process and enrich track data
    processed_tracks_data = []
    for track_item, owner_item in tracks_data:
        pt = track_item.playtime or 0

        listener_val = round(pt * MCCC_PER_SEC_LISTENER, 10)
        creator_val = round(pt * MCCC_PER_SEC_CREATOR, 10)
        chain_val = round(pt * MCCC_PER_SEC_CHAIN, 10)
        downloads_val = (track_item.downloads_count or 0) * 0.333
        followers_val = (track_item.track_followers_count or 0) * 0.025
        total_val = round(listener_val + creator_val + chain_val + downloads_val + followers_val, 10)

        processed_tracks_data.append({
            'id': track_item.id,
            'title': track_item.title,
            'trackname': track_item.trackname,
            'artistname': track_item.artistname,
            'username': owner_item.username,
            'encoded_title': quote_plus(track_item.title),
            'genre': track_item.genre,
            'uploaded_at': track_item.uploaded_at,
            'audio_filename': track_item.audio_filename,
            'track_image_filename': track_item.track_image_filename,
            'background_image_filename': track_item.background_image_filename,
            'video_filename': track_item.video_filename,
            'listenings': track_item.listenings,
            'playtime': pt,
            'like_count': track_item.like_count,
            'repost_count': track_item.repost_count,
            'track_followers_count': track_item.track_followers_count,
            'downloads_count': track_item.downloads_count,
            'description': descriptions_dict.get(track_item.id, 'No description available'),
            'type': track_item.type,
            'listener_mccc': listener_val,
            'creator_mccc': creator_val,
            'chain_mccc': chain_val,
            'total_mccc': total_val,
            'available_owner_gas': owner_item.gas_balance or 0
        })

    # Render the descriptions page
    return render_template(
        'descriptions.html',
        title=title,
        track=track,
        user=user,
        user_status=user_status,
        listener_mccc=listener_mccc,
        creator_mccc=creator_mccc,
        chain_mccc=chain_mccc,
        total_mccc=total_mccc,
        available_owner_gas=owner.gas_balance or 0,
        tracks_data=processed_tracks_data
    )

def get_track_by_id(track_id):
    return db.session.query(Track).filter(Track.id == track_id).first()

def save_track(track):
    db.session.commit()  # Commit the session to save changes

from datetime import datetime, timezone
from flask import request, jsonify
import logging

@app.route('/track/<int:track_id>/can_play', methods=['GET'])
@login_required
def can_play_track(track_id):
    track = Track.query.get(track_id)
    if not track:
        return jsonify({'can_play': False, 'reason': 'Track not found'}), 404

    if current_user.fuel_balance <= 0.0000007:
        return jsonify({'can_play': False, 'reason': 'You don’t have enough FUEL to play this track.'}), 403

    if (track.user.gas_balance or 0.0) <= 0.0001:
        return jsonify({'can_play': False, 'reason': 'Creator does not have enough GAS to receive listening.'}), 403

    return jsonify({'can_play': True}), 200

@app.route('/track/<int:track_id>/play', methods=['POST'])
@login_required
def play_track(track_id):
    resource_check = enforce_min_resources_or_abort(current_user)
    if resource_check:
        return resource_check
    try:
        track = Track.query.get(track_id)
        if not track:
            return jsonify({'error': 'Track not found'}), 404

        if track.is_playing:
            return jsonify({'error': 'Track is already playing'}), 400

        # ❗ Minimum allowed resource balance
        MIN_FUEL_LIMIT = -0.03
        MIN_GAS_LIMIT = -0.03

        # Listener FUEL check
        if (current_user.fuel_balance or 0.0) < MIN_FUEL_LIMIT:
            flash('⛽ You are too low on FUEL to play this track. Try boosting, commenting, or trading.', 'warning')
            return jsonify({
                'error': 'You need more FUEL to start playback.',
                'fuel_balance': round(current_user.fuel_balance or 0.0, 8),
                'required_fuel': MIN_FUEL_LIMIT
            }), 403

        # Creator GAS check
        if (track.user.gas_balance or 0.0) < MIN_GAS_LIMIT:
            flash('🛢️ The track creator is too low on GAS to receive play rewards. Playback is blocked.', 'warning')
            return jsonify({
                'error': 'Creator GAS too low to receive listens.',
                'creator_gas_balance': round(track.user.gas_balance or 0.0, 8),
                'required_gas': MIN_GAS_LIMIT
            }), 403

        # ✅ All checks passed — begin playback
        track.is_playing = True
        track.start_time = datetime.utcnow().replace(tzinfo=timezone.utc)
        track.current_playtime = 0
        db.session.commit()

        # Create or get UserListening entry
        user_listening = UserListening.query.filter_by(user_id=current_user.id, track_id=track.id).first()
        if not user_listening:
            user_listening = UserListening(
                user_id=current_user.id,
                track_id=track.id,
                playtime=0,
                listenings=0
            )
            db.session.add(user_listening)
            db.session.commit()

        return jsonify({
            'is_playing': True,
            'message': 'Track started playing',
            'current_playtime': 0,
            'user_listening': {
                'listenings': user_listening.listenings,
                'playtime': user_listening.playtime
            }
        }), 200

    except Exception as e:
        logging.error(f"Error starting track {track_id}: {str(e)}")
        return jsonify({'error': 'Failed to start track'}), 500

@app.route('/track/<int:track_id>/stop', methods=['POST'])
@login_required
def stop_track(track_id):
    try:
        track = Track.query.get(track_id)
        if not track:
            return jsonify({'error': 'Track not found'}), 404

        current_playtime = request.json.get('playtime')
        if track.start_time:
            now = datetime.utcnow().replace(tzinfo=timezone.utc)
            elapsed = (now - track.start_time).total_seconds()
            track.playtime += elapsed
            track.general_playtime += elapsed
            track.total_received_playtime += elapsed
        elif current_playtime:
            track.playtime += current_playtime
            track.general_playtime += current_playtime
            track.total_received_playtime += current_playtime

        track.start_time = None
        track.is_playing = False
        track.current_playtime = 0
        db.session.commit()

        return jsonify({
            'is_playing': False,
            'message': 'Track stopped',
            'total_playtime': track.playtime
        }), 200

    except Exception as e:
        logging.error(f"Error stopping track {track_id}: {str(e)}")
        return jsonify({'error': 'Failed to stop track'}), 500


@app.route('/track/<int:track_id>/pause', methods=['POST'])
def pause_track(track_id):
    try:
        track = Track.query.get(track_id)
        if not track:
            return jsonify({'error': 'Track not found'}), 404

        current_playtime = request.json.get('playtime')
        if current_playtime is not None:
            if track.start_time:
                now = datetime.utcnow()  # ✅ Naive datetime to match track.start_time
                elapsed_time = (now - track.start_time).total_seconds()
                track.playtime = (track.playtime or 0.0) + elapsed_time
                track.current_playtime = 0
            track.start_time = None

        track.is_playing = False
        db.session.commit()

        return jsonify({'is_playing': False, 'message': 'Track paused successfully'}), 200

    except Exception as e:
        logging.error(f"Error pausing track {track_id}: {str(e)}")
        return jsonify({'error': 'Failed to pause track'}), 500

@app.route('/track/<int:track_id>/end_track', methods=['POST'])
@login_required
def end_track(track_id):
    try:
        track = Track.query.get(track_id)
        if not track:
            return jsonify({'error': 'Track not found'}), 404

        user_listening = UserListening.query.filter_by(user_id=current_user.id, track_id=track_id).first()
        if not user_listening:
            return jsonify({'error': 'User listening session not found'}), 404

        now = datetime.utcnow().replace(tzinfo=timezone.utc)
        playtime = 0
        if track.start_time:
            playtime = (now - track.start_time).total_seconds()

        # Update track stats
        track.current_playtime += playtime
        track.playtime += playtime
        track.general_playtime += playtime
        track.total_received_playtime += playtime
        track.listenings += 1
        track.total_received_listenings += 1
        track.is_playing = False
        track.start_time = None
        track.end_time = now

        # Update user listening
        user_listening.playtime += playtime
        user_listening.listenings += 1
        user_listening.listened_at = now

        db.session.commit()

        return jsonify({
            'message': 'Track playback finalized',
            'final_playtime': playtime,
            'end_time': now.isoformat()
        }), 200

    except Exception as e:
        logging.error(f"Error ending track {track_id}: {str(e)}")
        return jsonify({'error': 'Failed to end track'}), 500

from flask import flash

def format_playtime(seconds: float) -> str:
    """
    Convert seconds into a string like 'Yy Mm Dh Hm Ss'.
    """
    from datetime import timedelta

    td = timedelta(seconds=int(seconds))
    total_seconds = int(td.total_seconds())

    years, remainder = divmod(total_seconds, 31536000)  # 365*24*60*60
    months, remainder = divmod(remainder, 2592000)      # 30*24*60*60
    days, remainder = divmod(remainder, 86400)          # 24*60*60
    hours, remainder = divmod(remainder, 3600)
    minutes, secs = divmod(remainder, 60)

    parts = []
    if years > 0: parts.append(f"{years}y")
    if months > 0: parts.append(f"{months}m")
    if days > 0: parts.append(f"{days}d")
    if hours > 0: parts.append(f"{hours}h")
    if minutes > 0: parts.append(f"{minutes}m")
    if secs > 0 or not parts:  # show seconds if nothing else
        parts.append(f"{secs}s")

    return " ".join(parts)


def format_balance(value):
    return f"{value:.6f}" if abs(value) >= 0.000001 else "≈0"

@app.route('/track/<int:track_id>/playtime', methods=['POST'])
@requires_min_resources(min_fuel=-0.03, min_gas=-0.03, min_mccc=-0.03)
@login_required
def update_playtime_route(track_id): 
    resource_check = enforce_min_resources_or_abort(current_user)
    if resource_check:
        return resource_check
    try:
        data = request.get_json()
        current_playtime = data.get('current_playtime')

        user_id = current_user.id
        if not user_id:
            return jsonify({'error': 'User ID is required'}), 400

        track = Track.query.get(track_id)
        if not track:
            return jsonify({'error': 'Track not found'}), 404

        if current_user.fuel_balance <= 0.0000007:
            flash('⚠️ You currently dont have enough FUEL left to play this Track.', 'warning')
            return jsonify({'error': 'You dont have enough FUEL left!'})

        if (track.user.gas_balance or 0) <= 0.0001:
            flash('⚠️ The creator does not have enough GAS to receive this Listening.', 'warning')
            return jsonify({'error': 'Creator has not enough GAS available'}), 400

        # ❗ Absolute minimum allowed before we block
        MIN_FUEL_LIMIT = -0.03
        MIN_GAS_LIMIT = -0.03

        # Check if listener has enough FUEL
        if (current_user.fuel_balance or 0.0) < MIN_FUEL_LIMIT:
            flash('⛽ You are too low on FUEL to play this track. Try boosting, commenting, or trading.', 'warning')
            return jsonify({'error': 'You need at least -0.03 FUEL to continue listening.'}), 403

        # Check if track creator has enough GAS
        if (track.user.gas_balance or 0.0) < MIN_GAS_LIMIT:
            flash('🛢️ The track creator is too low on GAS to receive play rewards. Playback is blocked.', 'warning')
            return jsonify({'error': 'Creator must refuel GAS before receiving more listens.'}), 403

        if current_playtime is not None:
            if track.last_saved_playtime is None:
                track.last_saved_playtime = current_playtime
                db.session.commit()
                return jsonify({'message': 'Initial playtime saved'}), 200

            time_difference = max(0, current_playtime - track.last_saved_playtime)

            track.playtime = track.playtime or 0.0
            track.time_difference = track.time_difference or 0.0
            track.playtime += current_playtime
            track.time_difference += time_difference
            track.last_saved_playtime = current_playtime
            current_user.user_total_given_playtime += current_playtime

            

            user_listening = UserListening.query.filter_by(user_id=user_id, track_id=track.id).first()

            time_difference = time_difference or 0.0
            
            now = datetime.now(timezone.utc)

            if user_listening:
                user_listening.playtime = user_listening.playtime or 0.0
                user_listening.time_difference = user_listening.time_difference or 0.0
                user_listening.user_given_playtime_specific_track = user_listening.user_given_playtime_specific_track or 0.0

                user_listening.playtime += current_playtime
                user_listening.time_difference += current_playtime
                user_listening.user_given_playtime_specific_track += current_playtime
                user_listening.listenings += 1
                user_listening.listened_at = now
            else:
                user_listening = UserListening(
                    user_id=user_id,
                    track_id=track.id,
                    playtime=time_difference,
                    time_difference=time_difference,
                    listenings=1,
                    user_given_playtime_specific_track=time_difference,
                    listened_at=now
                )
                db.session.add(user_listening)

            # 💰 Reward Logic
            mccc_per_sec_listener = 0.0000003521316
            mccc_per_sec_creator = 0.00000000361
            mccc_per_sec_chain = 0.00000000301

            fuel_per_sec_listener = -0.0000007
            fuel_per_sec_creator = 0.0000000045313
            fuel_per_sec_chain = 0.0000000274

            gas_per_sec_listener = 0.0000003
            gas_per_sec_creator = -0.0000000131
            gas_per_sec_chain = 0.0000000381
            ten_sec_blocks = int(time_difference)

            listener_reward_mccc = ten_sec_blocks * mccc_per_sec_listener
            creator_reward_mccc = ten_sec_blocks * mccc_per_sec_creator
            chain_reward_mccc = ten_sec_blocks * mccc_per_sec_chain

            listener_reward_fuel = ten_sec_blocks * fuel_per_sec_listener
            creator_reward_fuel = ten_sec_blocks * fuel_per_sec_creator
            chain_reward_fuel = ten_sec_blocks * fuel_per_sec_chain

            listener_reward_gas = ten_sec_blocks * gas_per_sec_listener
            creator_reward_gas = ten_sec_blocks * gas_per_sec_creator
            chain_reward_gas = ten_sec_blocks * gas_per_sec_chain
            if ten_sec_blocks > 0:
                # Reward listener
                current_user.mccc_balance = (current_user.mccc_balance or 0.0) + listener_reward_mccc
                current_user.fuel_balance = (current_user.fuel_balance or 0.0) + listener_reward_fuel
                current_user.gas_balance = (current_user.gas_balance or 0.0) + listener_reward_gas
                flash(f'🎧 You received +{listener_reward_mccc:.10f} McCC & +{listener_reward_gas:.10f} GAS for listening to "{track.trackname}" but You lost {listener_reward_fuel:.10f} FUEL')

                # Reward track owner
                if track.user_id != current_user.id:
                    track_owner = User.query.get(track.user_id)
                    if track_owner:
                        track_owner.mccc_balance = (track_owner.mccc_balance or 0.0) + creator_reward_mccc
                        track_owner.fuel_balance = (track_owner.fuel_balance or 0.0) + creator_reward_fuel
                        track_owner.gas_balance = (track_owner.gas_balance or 0.0) + creator_reward_gas
                        flash(f'🔥 "{track_owner.username}" received +{creator_reward_mccc:.10f} McCC &  +{creator_reward_fuel:.10f} FUEL but lost {creator_reward_gas:.10f} GAS because their track was listened to.')

            # Reward MusicChain balance
            musicchain = MusicChain.query.get(1)
            if musicchain:
                musicchain.musicchain_balance_mccc = (musicchain.musicchain_balance_mccc or 0.0) + chain_reward_mccc
                musicchain.musicchain_balance_fuel = (musicchain.musicchain_balance_fuel or 0.0) + chain_reward_fuel
                musicchain.musicchain_balance_gas = (musicchain.musicchain_balance_gas or 0.0) + chain_reward_gas
                flash(f'💥 MusicChain received +{chain_reward_mccc:.10f} McCC & +{chain_reward_fuel:.10f} FUEL & +{chain_reward_gas:.10f} GAS burned into MusicChainI3 as active amount because thats iThree.')
                    
                # 🔥 Log only the burned amounts into MusicChain
                musicchain_log = MusicChainLog(
                    user_id=current_user.id,
                    track_id=track.id,
                    fuel_delta=chain_reward_fuel,
                    gas_delta=chain_reward_gas,
                    mccc_delta=chain_reward_mccc,
                    reason='burned_listening_passive_resource',
                    timestamp=datetime.now(timezone.utc)
                )
                db.session.add(musicchain_log)

            # 1. Prevent duplicate notifications (every 10 min)
            if track.user_id != current_user.id:
                recent_notification = Notification.query.filter_by(
                    user_id=track.user_id,
                    track_id=track.id,
                    notif_type='listened'
                ).order_by(Notification.timestamp.desc()).first()

                playtime_str = format_time(current_user.user_total_given_playtime or 0)

                if not recent_notification or (datetime.utcnow() - recent_notification.timestamp).total_seconds() > 600:
                    create_notification(
                        user_id=track.user_id,
                        track_id=track.id,
                        notif_type='listened',
                        playtime_formatted = format_playtime(track.playtime),                        
                        message=f"🎵 {current_user.username} listened to your track '{track.title}' for now a Total of {track.playtime}! 🎵",
                        message2=f"🔥 You, {track.user.username} received +{creator_reward_mccc:.13f} McCC 🤑💎 & +{creator_reward_fuel:.13f} FUEL ⛽ but lost {creator_reward_gas:.13f} GAS 🛢️ because your Track was listened to. 🔥"
                    )
            user = track.user

            # Use ISO string for timestamp to avoid JSON serialization issues
            timestamp_now = datetime.utcnow().isoformat()

            # Step 1: Create blockchain transactions (in-memory)
            listener_tx = BlockchainTransaction(
                from_user=track.user.id,               # ✅ Integer
                to_user=user.id or 0, 
                track_id=track.id,
                amount=round(listener_reward_mccc, 10),
                tx_type='listening_reward',
                user_id=current_user.id,
                data={
                    'source': 'playtime',
                    'fuel_delta': round(listener_reward_fuel, 10),
                    'gas_delta': round(listener_reward_gas, 10),
                    'playtime': current_playtime
                },
                timestamp=timestamp_now
            )

            creator_tx = BlockchainTransaction(
                from_user="0",
                to_user=track.user.id,
                track_id=track.id,
                amount=round(creator_reward_mccc, 10),
                tx_type='listening_creator_reward',
                user_id=track.user.id,
                data={
                    'source': 'playtime',
                    'fuel_delta': round(creator_reward_fuel, 10),
                    'gas_delta': round(creator_reward_gas, 10),
                    'listener_id': current_user.id
                },
                timestamp=timestamp_now
            )

            chain_tx = BlockchainTransaction(
                from_user=current_user.id,
                to_user="0",
                track_id=track.id,
                amount=round(chain_reward_mccc, 10),
                tx_type='chain_burned_fee',
                user_id=current_user.id,
                data={
                    'reason': 'passive_listening_fee',
                    'fuel_delta': round(chain_reward_fuel, 10),
                    'gas_delta': round(chain_reward_gas, 10),
                },
                timestamp=timestamp_now
            )

            summary_tx = BlockchainTransaction(
                from_user=user.id,
                to_user=track.id if track.id else 'unknown',
                track_id=track.id,
                amount=round(listener_reward_mccc, 10),
                tx_type='listen',
                user_id=user.id,
                data={
                    'FUEL': round(listener_reward_fuel + creator_reward_fuel + chain_reward_fuel, 10),
                    'GAS': round(listener_reward_gas + creator_reward_gas + chain_reward_gas, 10),
                    'McCC': round(listener_reward_mccc + creator_reward_mccc + chain_reward_mccc, 10),
                    'track_title': track.title,
                    'playtime_contributed': current_playtime,
                },
                timestamp=timestamp_now
            )

            # Step 2: Create in-memory block
            new_block = BlockchainBlock(
                index=blockchain.get_last_block().index + 1,
                timestamp=timestamp_now,
                transactions=[tx.to_dict() for tx in [listener_tx, creator_tx, chain_tx, summary_tx]],
                previous_hash=BlockchainBlock.compute_hash(blockchain.get_last_block()),
                proof=blockchain.proof_of_work(blockchain.get_last_block().proof),
                block_type="listenings",
                creator_id=current_user.id
            )
            new_block.hash = BlockchainBlock.compute_hash(new_block)

            # Step 3: Persist block in DB
            latest_block = db.session.query(BlockModel).order_by(BlockModel.index.desc()).first()
            new_index = latest_block.index + 1 if latest_block else 1

            block_model = BlockModel(
                index=new_index,
                timestamp=new_block.timestamp,
                previous_hash=new_block.previous_hash,
                proof=new_block.proof,
                block_type=new_block.block_type,
                creator_id=new_block.creator_id,
                hash=new_block.hash,
                data=json.dumps(new_block.to_dict())
            )
            db.session.add(block_model)
            db.session.commit()

            # ✅ Step 4: Convert and persist each BlockchainTransaction as a TransactionModel
            for tx in [listener_tx, creator_tx, chain_tx, summary_tx]:
                model_tx = TransactionModel(
                    from_user=tx.from_user,
                    to_user=tx.to_user,
                    track_id=tx.track_id,
                    amount=tx.amount,
                    tx_type=tx.tx_type,
                    user_id=tx.user_id,
                    data=json.dumps(tx.data) if isinstance(tx.data, dict) else tx.data,
                    timestamp=datetime.fromisoformat(tx.timestamp),
                    tx_id=tx.tx_id,
                    block_id=block_model.id
                )
                db.session.add(model_tx)

            db.session.commit()

            # Step 5: Add to pentapool
            if not hasattr(blockchain, "pentapool") or not isinstance(blockchain.pentapool, dict):
                blockchain.pentapool = {
                    "listenings": [],
                    "interactions": [],
                    "generations": [],
                    "trades": [],
                    "shop": []
                }

            blockchain.pentapool["listenings"].extend([
                listener_tx.to_dict(),
                creator_tx.to_dict(),
                chain_tx.to_dict(),
                summary_tx.to_dict()
            ])

            # Step 6: Try auto-mine
            mined_block = None
            if hasattr(current_app.blockchain, 'try_auto_mine'):
                mined_block = current_app.blockchain.try_auto_mine()

            # Step 7: Process mined PentaBlock into ITC blockchain
            if mined_block:
                try:
                    process_mined_pentablock(mined_block)
                    app.logger.info(f"✅ Processed Pentablock {mined_block.id} into ITC blockchain.")
                except Exception as e:
                    app.logger.exception(f"Failed to process Pentablock {mined_block.id} into ITC blockchain: {e}")

            app.logger.info(f"🧱 Listening transactions for track {track.id} added to blockchain + Pentapool.")
            app.logger.info(f"[Listening] Pentapool size: {len(blockchain.pentapool['listenings'])}")

            try:
                # --- Compute total resources for this listening session ---
                total_mccc = listener_reward_mccc + creator_reward_mccc + chain_reward_mccc
                total_fuel = listener_reward_fuel + creator_reward_fuel + chain_reward_fuel
                total_gas = listener_reward_gas + creator_reward_gas + chain_reward_gas

                if total_mccc > 0 or total_fuel > 0 or total_gas > 0:
                    subblock_id = str(uuid4())  # unique SubBlock ID

                    # --- Create I3SubBlock instance ---
                    i3_subblock = I3SubBlock(
                        pentablock_id=block_model.id,  # use DB block ID as reference
                        mc_used=total_mccc,
                        fuel_used=total_fuel,
                        gas_used=total_gas,
                        meta={
                            "interaction_type": "listening",
                            "user_id": current_user.id,
                            "PIA": 0,
                            "TIA": 0,
                            "timestamp": datetime.utcnow().isoformat(),
                            "emoji": '🎵',
                            "source": "listening",
                            'user_playtime': current_playtime,
                        }
                    )

                    # --- Feed into iThree blockchain ---
                    if hasattr(current_app.blockchain, "add_subblock"):
                        current_app.blockchain.add_subblock(i3_subblock)
                        app.logger.info(
                            f"✅ Playtime subblock added to iThree blockchain: "
                            f"SubBlockID={subblock_id}, PentablockID={block_model.id}, "
                            f"McCC={total_mccc}, FUEL={total_fuel}, GAS={total_gas}"
                        )
                    else:
                        # Fallback: persist in DB
                        db.session.add(i3_subblock)
                        db.session.commit()
                        app.logger.info(
                            f"⚠️ Fallback: Subblock saved to DB only, blockchain method missing."
                        )

            except Exception as e:
                app.logger.exception(f"Failed to feed Playtime into iThree blockchain: {e}")

            return jsonify({
                'message': 'Playtime and rewards updated successfully',
                'track_id': track_id,
                'current_playtime': current_playtime,
                'total_playtime': track.playtime,
                'track_time_difference': track.time_difference,
                'user_playtime': user_listening.playtime,
                'user_time_difference': user_listening.time_difference,
                'user_given_playtime_specific_track': user_listening.user_given_playtime_specific_track,
                'listened_at': user_listening.listened_at,
                'listener_mccc_earned': listener_reward_mccc,
                'listener_fuel_earned': listener_reward_fuel,
                'listener_gas_earned': listener_reward_gas,
                'creator_mccc_earned': creator_reward_mccc,
                'creator_fuel_earned': creator_reward_fuel,
                'creator_gas_earned': creator_reward_gas,
                'musicchain_mccc_earned': chain_reward_mccc,
                'musicchain_fuel_earned': chain_reward_fuel,
                'musicchain_gas_earned': chain_reward_gas,
            }), 200

    except Exception as e:
        logging.error(f"Error updating playtime for track {track_id}: {str(e)}")
        return jsonify({'error': 'Failed to update playtime'}), 500

@app.route('/track/<int:track_id>/increment_listening', methods=['POST'])
def increment_listening(track_id):
    # Check if user is authenticated
    if not current_user.is_authenticated:
        return jsonify({'error': 'User not authenticated'}), 401

    # Fetch the track from the database
    track = Track.query.get(track_id)
    if not track:
        return jsonify({'error': 'Track not found'}), 404

    # Fetch or create UserListening entry
    user_listening = UserListening.query.filter_by(track_id=track_id, user_id=current_user.id).first()

    if user_listening:
        user_listening.listenings += 1  # Increment user listening count for the track
    else:
        user_listening = UserListening(
            track_id=track_id,
            user_id=current_user.id,
            listenings=1  # First listening for this user
        )
        db.session.add(user_listening)

    # Increment listenings for track only when it's actually listened to
    track.listenings += 1  # This happens when a user actually listens to the track
    track.total_received_listenings += 1  # Increment track's total received listenings

    # Update artist’s total received listenings
    user = track.user  # Artist is the user who owns the track
    user.user_total_received_listenings = sum(t.listenings for t in user.tracks)

    # Update artist’s total given listenings (fixing calculation logic)
    user.user_total_given_listenings = sum(
        user_listening.listenings for t in user.tracks for user_listening in t.user_listenings
        if user_listening.user_id != user.id  # Ensure we don't count artist's own listens
    )

    # Save changes to the database
    try:
        db.session.commit()
        print("Database commit successful")
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Failed to increment listenings: {str(e)}'}), 500

    return jsonify({
        'message': f'Listenings count for track {track.trackname} has been incremented.',
        'new_listenings_count': track.listenings,
        'user_current_listening_count': user_listening.listenings,
        'artist_total_received_listenings': user.user_total_received_listenings,
        'artist_total_given_listenings': user.user_total_given_listenings
    }), 200

@app.route('/track/<int:track_id>/get_listenings', methods=['GET'])
def get_listenings(track_id):
    try:
        track = Track.query.get(track_id)
        if not track:
            return jsonify({'error': 'Track not found'}), 404
        
        # Fetch the listenings count from the Track model
        listenings = track.listenings  # Assuming 'listenings' is a field in the Track model

        return jsonify({'listenings': listenings})

    except Exception as e:
        return jsonify({'error': f'Error fetching listenings: {str(e)}'}), 500

@app.route('/start_listening/<track_id>', methods=['POST'])
def start_listening(track_id):
    track = Track.query.get_or_404(track_id)
    user = current_user  # Assuming the user is already authenticated

    # Create a new UserListening entry
    listening_session = UserListening(user_id=user.id, track_id=track.id)
    listening_session.start_listening(track, user)

    # Initialize playtime in the UserListening
    listening_session.playtime = 0  # Set initial playtime to 0 when a user starts listening

    db.session.add(listening_session)
    db.session.commit()

    return jsonify({"message": "Started listening to track", "track": track.to_dict()})


@app.route('/stop_listening/<track_id>', methods=['POST'])
def stop_listening(track_id):
    track = Track.query.get_or_404(track_id)
    user = current_user  # Assuming the user is already authenticated

    # Find the listening session and stop it
    listening_session = UserListening.query.filter_by(user_id=user.id, track_id=track.id).first()
    if listening_session:
        listening_session.stop_listening(track, user)

        # Update the playtime when stopping the track
        now = datetime.utcnow().replace(tzinfo=timezone.utc)
        if track.start_time:
            playtime = (now - track.start_time).total_seconds()
            listening_session.playtime += playtime  # Add playtime to UserListening
            track.playtime += playtime  # Add playtime to Track

        # Commit changes
        db.session.commit()

    return jsonify({"message": "Stopped listening to track", "track": track.to_dict()})


from slugify import slugify

# Function to generate the slug
def generate_artist_slug(artist_name):
    return slugify(artist_name)

@app.route('/follow_user/<int:followed_id>', methods=['POST'])
@login_required
def follow_user(followed_id):
    current_user_id = current_user.id
    action = request.form.get('action')

    followed_user = User.query.get(followed_id)
    current_user = User.query.get(current_user_id)

    if action == 'follow':
        if not UserFollower.query.filter_by(profile_follower_id=current_user_id, profile_followed_id=followed_user.id).first():
            # Create and add a new UserFollower instance
            new_follower = UserFollower(profile_follower_id=current_user_id, profile_followed_id=followed_user.id)
            db.session.add(new_follower)
            db.session.commit()

            return {'success': True, 'message': 'Followed successfully.'}
        return {'success': False, 'message': 'Already following.'}

    elif action == 'unfollow':
        follower_relationship = UserFollower.query.filter_by(profile_follower_id=current_user_id, profile_followed_id=followed_user.id)
        if follower_relationship.first():
            follower_relationship.delete()
            db.session.commit()
            return {'success': True, 'message': 'Unfollowed successfully.'}
        return {'success': False, 'message': 'Not following.'}

    return {'success': False, 'message': 'Invalid action.'}

@app.errorhandler(404)
def not_found(error):
    return jsonify({"error": "Not found"}), 4

@app.route('/user_stats/<int:user_id>', methods=['GET'])
@login_required
def get_user_stats(user_id):
    user = User.query.get_or_404(user_id)

    stats = {
        'user_follower': user.user_follower,
        'user_following': user.user_following,
        'user_total_playtime': user.user_total_playtime,
        'user_total_received_playtime': user.user_total_received_playtime,
        'user_total_listenings': user.user_total_listenings,
        'user_total_received_listenings': user.user_total_received_listenings,
    }

    return jsonify(stats)

@app.route('/profilefollowings/<int:user_id>', methods=['GET'])
@login_required
def get_user_followings(user_id):
    title = "ProfileFollowings"
    """
    Route to retrieve the list of users a specific user is following.
    """
    # Get the user for the specified user_id
    user = User.query.get_or_404(user_id)

    # Get the list of users this user is following (followings)
    followings = [following.followed_user for following in user.profile_following_users]

    # Filter out the user themselves from the followings list (in case they follow themselves)
    followings = [following for following in followings if following.id != user.id]

    # Render the followings template with the user and their followings
    return render_template(
        'profilefollowings.html',
        user=user,
        followings=followings,
        title=title
    )

@app.route('/profilefollowers/<int:user_id>', methods=['GET'])
@login_required
def get_user_followers(user_id):
    title = "ProfileFollowers"
    """
    Route to retrieve the list of followers for a specific user.
    """
    # Get the user for the specified user_id
    user = User.query.get_or_404(user_id)

    # Get the list of users following this user (followers)
    followers = [follower.follower_user for follower in user.profile_followed_users]

    # Filter out the user themselves from the followers list
    followers = [follower for follower in followers if follower.id != user.id]

    # Render the followers template with the user and their followers
    return render_template(
        'profilefollowers.html',
        user=user,
        followers=followers,
        title=title
    )

@app.template_filter('format_time')
def format_time_filter(seconds):
    if seconds is None:
        seconds = 0 
    return format_time(seconds)

def format_time(seconds):
    if seconds is None:
        return "0s"
    total_seconds = int(seconds)
    years, remainder = divmod(total_seconds, 31536000)
    days, remainder = divmod(remainder, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, seconds = divmod(remainder, 60)

    result = []
    if years > 0:
        result.append(f"{years}y")
    if days > 0:
        result.append(f"{days}d")
    if hours > 0:
        result.append(f"{hours}h")
    if minutes > 0:
        result.append(f"{minutes}m")
    if seconds > 0 or not result:
        result.append(f"{seconds}s")

    return ' '.join(result) or "0s"

# Define the custom filter to convert newlines to <br>
def nl2br(value):
    return Markup(escape(value).replace('\n', '<br>\n'))

# Register the filter with Jinja2 environment
app.jinja_env.filters['nl2br'] = nl2br

@app.route('/search', methods=['GET'])
@login_required
def search():
    query = request.args.get('q', '').strip()  # Get the search query and trim whitespace
    title = "MusicChain - Search"
    user_status = session.get('user_status')

    if query:
        try:
            # Search for tracks by title, genre or username in joined tables
            search_results = (
                db.session.query(Track, User.username)
                .join(User, Track.user_id == User.id)  # Join Track and User tables
                .filter(
                    db.or_(
                        Track.title.ilike(f'%{query}%'),  # Search for track titles
                        User.username.ilike(f'%{query}%'),  # Search for usernames
                        Track.genre.ilike(f'%{query}%')  # Search for track genres
                    )
                )
                .limit(100)  # Limit results for performance
                .all()
            )

            # Process search results into a list of dictionaries
            processed_results = []
            for track, username in search_results:
                processed_results.append({
                    'id': track.id,
                    'title': track.title,
                    'artistname': track.artistname,
                    'username': username,  # Original poster's username
                    'genre': track.genre,
                    'uploaded_at': track.uploaded_at,
                    'audio_filename': track.audio_filename,
                    'track_image_filename': track.track_image_filename,
                    'listenings': track.listenings,
                    'like_count': track.like_count,
                    'repost_count': track.repost_count,
                    'downloads_count': track.downloads_count,
                })
        except Exception as e:
            logger.error(f"Error during search query execution: {e}")
            processed_results = []

        return render_template(
            'search.html', 
            title=title, 
            query=query, 
            results=processed_results, 
            user_status=user_status
        )

    # Render an empty search page if no query is provided
    return render_template(
        'search.html', 
        title=title, 
        query='', 
        results=[], 
        user_status=user_status
    )

@app.route('/discord')
@login_required
def discord():
    title = "MusicChain - Discord"

    return render_template('discord.html', title=title) 

@app.route('/radio', methods=['GET'])
@login_required
def radio():
    title = "MusicChain - Radio"
    user = current_user if current_user.is_authenticated else None
    user_status = session.get('user_status', 'guest')  # Default to 'guest'
    user_id = current_user.id if current_user.is_authenticated else None

    track = Track.query.first()
    if not track:
        return "No tracks found", 404  # Handle missing tracks properly

    # Fetch user's preferred genres and liked tracks
    user_likes = UserLike.query.filter_by(user_id=user_id).join(Track).all()
    liked_genres = {like.track.genre for like in user_likes}

    # Fetch personalized recommendations
    recommendations = (
        Track.query
        .filter(Track.genre.in_(liked_genres))  # Match genres
        .order_by(desc(Track.playtime))  # Sort by playtime
        .limit(1003)
        .all()
    )

    # Fetch top-rated tracks globally
    top_tracks = (
        Track.query
        .order_by(desc(Track.like_count), desc(Track.playtime))
        .limit(1003)
        .all()
    )

    # Retrieve track data and join with User to get the uploader's username
    try:
        tracks_data = (
            db.session.query(Track, User.username)
            .join(User, Track.user_id == User.id)  # Join Track with User based on user_id
            .all()
        )
    except Exception as e:
        logger.error(f"Error retrieving track data: {e}")
        tracks_data = []

    # Process the tracks
    processed_tracks_data = []
    for track, username in tracks_data:
        track_info = {
            'id': track.id,
            'title': track.title,
            'artistname': track.artistname,
            'username': username,  # This is the original poster's username
            'encoded_title': quote_plus(track.title),
            'genre': track.genre,
            'uploaded_at': track.uploaded_at,
            'audio_filename': track.audio_filename,
            'track_image_filename': track.track_image_filename,
            'listenings': track.listenings,  # Include listenings
            'like_count': track.like_count,  # Include like_count
            'repost_count': track.repost_count,  # Include repost_count
            'track_followers_count': track.track_followers_count,  # Include track followers
            'downloads_count': track.downloads_count,  # Include downloads
            'description': track.description,
        }
        processed_tracks_data.append(track_info)

    # Retrieve comment counts
    try:
        comment_counts = (
            db.session.query(UserComments.track_id, db.func.count().label('comment_count'))
            .group_by(UserComments.track_id)
            .all()
        )
        comment_count_dict = {track_id: count for track_id, count in comment_counts}
        logger.debug(f'Comment Count Dictionary: {comment_count_dict}')
    except Exception as e:
        logger.error(f"Error retrieving comment counts: {e}")
        comment_count_dict = {}

    # Retrieve followed users
    try:
        followed_users = {follow.follower_id for follow in TrackFollower.query.filter_by(followed_id=user.id).all()}
    except Exception as e:
        logger.error(f"Error retrieving followed users: {e}")
        followed_users = set()

    # Enrich track data
    enriched_tracks_data = enrich_track_data(processed_tracks_data, followed_users)

    # Add comment count to each track
    for track in enriched_tracks_data:
        track_id = track.get('id')
        track['comment_count'] = comment_count_dict.get(track_id, 0)
        logger.debug(f"Track ID: {track_id}, Comment Count: {track['comment_count']}")

    # Select the first track (or None if no tracks exist)
    track = enriched_tracks_data[0] if enriched_tracks_data else None

    return render_template(
        'radio.html',
        recommendations=recommendations,  # Pass full track objects
        top_tracks=top_tracks,  # Pass full track objects
        liked_genres=liked_genres,
        title=title,
        track=track,
        tracks_data=enriched_tracks_data,
        user=user,
        user_status=user_status
    )

@app.route('/radio/next', methods=['GET'])
@login_required
def next_track():
    user_id = current_user.id  # Get the current user's ID

    # Retrieve all tracks for the current playlist
    liked_genres = {like.track.genre for like in UserLike.query.filter_by(user_id=user_id).join(Track).all()}
    playlist = (
        Track.query
        .filter(Track.genre.in_(liked_genres))  # Match genres
        .order_by(desc(Track.playtime))  # Ordered playlist
        .all()
    )

    # Get the current track ID from the request
    current_track_id = request.args.get('current_track_id', type=int)
    if not current_track_id:
        return jsonify({'error': 'No current track specified'}), 400

    # Find the current track's index in the playlist
    track_ids = [track.id for track in playlist]
    try:
        current_index = track_ids.index(current_track_id)
    except ValueError:
        return jsonify({'error': 'Current track not found in playlist'}), 404

    # Get the next track (loop back to the start if at the end)
    next_index = (current_index + 1) % len(playlist)
    next_track = playlist[next_index]

    # Return next track data as JSON
    return jsonify({
        'id': next_track.id,
        'title': next_track.title,
        'artistname': next_track.artistname,
        'genre': next_track.genre,
        'audio_filename': next_track.audio_filename,
        'track_image_filename': next_track.track_image_filename,
        'like_count': next_track.like_count,
        'repost_count': next_track.repost_count,
        'description': next_track.description,
        'uploaded_at': next_track.uploaded_at.isoformat(),
    })

# 505 Error Handler
@app.errorhandler(505)
def http_version_not_supported(e):
    return render_template('505.html'), 505

@app.route('/feature_request', methods=['GET', 'POST'])
@login_required
def feature_request():
    if request.method == 'GET':
        # Render the Feature Request form
        return render_template('feature_request.html', title="MusicChain-FeautureRequest")

    if request.method == 'POST':
        # Handle form submission
        data = request.json
        title = data.get('title')
        description = data.get('description')
        submitted_by = data.get('submitted_by')  # Optional field

        if not title or not description:
            return jsonify({"message": "Title and description are required."}), 400

        # Save feature request to the database
        new_request = FeatureRequest(
            title=title,
            description=description,
            submitted_by=submitted_by
        )
        db.session.add(new_request)

        try:
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            return jsonify({"message": "Failed to submit the feature request."}), 500

        return jsonify({"message": "Feature request submitted successfully!"}), 201

# Maintenance mode toggle
# MAINTENANCE_MODE = os.getenv("MAINTENANCE_MODE", "ON") == "ON"

# @app.before_request
# def check_maintenance_mode():
#     title = "MusicChain-Maintenance (Alpha Version [iThree!])"
#     if MAINTENANCE_MODE and request.endpoint != "maintenance":
#         if not request.path.startswith('/static/'):
#             return render_template("maintenance.html", title=title), 503

@app.before_request
def update_last_seen():
    if current_user.is_authenticated:
        current_user.last_seen = datetime.utcnow()
        db.session.commit()

@app.route('/static/js/<path:filename>')
def static_files(filename):
    return send_from_directory('static/js', filename)

def get_user_badge_icon(user):
    if user and user.badge and user.badge in TIER_ICONS:
        icon = TIER_ICONS[user.badge]
        return f"<span class='badge {user.badge}'>{user.badge.capitalize()} {icon}</span>"
    return ""  # Return an empty string if no badge is found

# Register the function with Jinja2 environment
app.jinja_env.globals['get_user_badge_icon'] = get_user_badge_icon

@app.route('/membership', methods=['GET', 'POST'])
@login_required
def membership():
    title = "MusicChain - Membership"

    # Ensure user's totals are up-to-date
    tracks = list(current_user.tracks)  # Force evaluation
    total_profile_interactions = db.session.query(PInteraction).filter_by(user_id=current_user.id).count()
    total_track_interactions = db.session.query(TInteraction).filter_by(user_id=current_user.id).count()
    current_user.total_sent_interactions = total_profile_interactions + total_track_interactions

    if request.method == 'POST':
        action = request.form.get('action')

        if action == 'deliver_resource':
            mccc_str = request.form.get('mccc', '').strip()
            fuel_str = request.form.get('fuel', '').strip()
            gas_str = request.form.get('gas', '').strip()
            money_str = request.form.get('money', '').strip()
            current_user.pinteraction_balance -= 3
            current_user.tinteraction_balance -= 3

            if not mccc_str or not fuel_str or not gas_str:
                flash("❌ Please enter values for all resources before submitting.", "error")
                return redirect(url_for('membership'))

            try:
                mccc = float(mccc_str)
                fuel = float(fuel_str)
                gas = float(gas_str)
                money = float(money_str)
            except ValueError:
                flash("❌ Invalid input. Please enter numeric values only.", "error")
                return redirect(url_for('membership'))

            if (
                current_user.mccc_balance >= mccc and
                current_user.fuel_balance >= fuel and
                current_user.gas_balance >= gas and
                current_user.money_balance >= money
            ):
                current_user.mccc_balance -= mccc
                current_user.fuel_balance -= fuel
                current_user.gas_balance -= gas
                current_user.money_balance -= Decimal(str(money))

                deliver_resources(current_user, mccc, fuel, gas, money)
                flash("✅ Resources delivered to MusicChain! PIA's & TIA's each -3 reduced!", "success")
            else:
                flash("❌ Not enough balance to deliver the resources!", "error")

        elif action == 'attempt_upgrade':
            message = attempt_membership_upgrade(current_user)
            flash(message)

        return redirect(url_for('membership'))

    # Constants
    UPLOAD_LIMITS = {
        "iron": 5,
        "bronze": 9,
        "silver": 18,
        "gold": 35,
        "platin": 71,
        "emerald": 109,
        "Diamond": 159,
        "Saphir": 231,
    }

    remaining_uploads = get_remaining_uploads(current_user)

    return render_template(
        'membership.html',
        title=title,
        current_user=current_user,
        TIER_ORDER=TIER_ORDER,
        TIER_REQUIREMENTS=TIER_REQUIREMENTS,
        TIER_ICONS=TIER_ICONS,
        remaining_uploads=remaining_uploads,
        UPLOAD_LIMITS=UPLOAD_LIMITS
    )

# Example conversion rates
CONVERSION_RATES = {
    ('mccc', 'fuel'): 3,
    ('mccc', 'gas'): 12,
    ('fuel', 'mccc'): 0.33,
    ('gas', 'mccc'): 0.0825,
    ('fuel', 'gas'): 4.0,
    ('gas', 'fuel'): 0.25
}

@app.route("/cash/", methods=['GET', 'POST'])
@login_required
def cash():
    title = "MusicChain - Cash"
    user = current_user
    
    messages = []
    now = datetime.utcnow()
    seconds_left = ((user.last_daily_claim + CLAIM_COOLDOWN) - now).total_seconds()
    messages.append(f"⏳ Daily Claim available in {int(seconds_left // 60)} minutes.")
    app.logger.info(f"[CashClaim] Daily claim NOT eligible, cooldown {int(seconds_left)} seconds left for user {user.id}")

    seconds_left = ((user.last_generation_time + GENERATION_INTERVAL) - now).total_seconds()
    messages.append(f"⏳ 3-Day Generation available in {int(seconds_left // 3600)} hours.")
    app.logger.info(f"[CashClaim] 3-Day generation NOT eligible, cooldown {int(seconds_left)} seconds left for user {user.id}")

    VALID_TIERS = {'Iron', 'Bronze', 'Silver', 'Gold', 'Platinum', 'Emerald', 'Diamond', 'Saphir'}
    tier_name = user.badge.replace("-User", "")
    if tier_name not in VALID_TIERS:
        tier_name = "Iron"

    TIER_MULTIPLIERS = {
        "Iron":     (1.0, 1.0, 1.0, 1.0, 1.0),
        "Bronze":   (1.3, 1.5, 1.5, 1.3, 2.5),
        "Silver":   (1.7, 2.0, 2.0, 1.7, 3.75),
        "Gold":     (2.5, 3.0, 3.0, 2.5, 5.1),
        "Platinum": (3.1, 3.5, 3.5, 3.1, 7.3),
        "Emerald":  (3.9, 4.0, 4.0, 3.9, 10.3),
        "Diamond":  (4.5, 5.0, 5.0, 4.5, 14.3),
        "Saphir":   (5.2, 5.5, 5.5, 5.2, 19.3),
    }
    mccc_mult, pia_mult, tia_mult, fuel_mult, gas_mult = TIER_MULTIPLIERS.get(tier_name, TIER_MULTIPLIERS["Iron"])

    # Daily base values
    DAILY_McCC_AMOUNT = 0.01
    DAILY_PIA_AMOUNT = 2
    DAILY_TIA_AMOUNT = 2
    DAILY_FUEL_AMOUNT = 0.02
    DAILY_GAS_AMOUNT = 0.0333

    # Generation base values
    McCC_PER_GEN = 0.0431
    PINTERACTIONS_PER_GEN = 4
    TINTERACTIONS_PER_GEN = 6
    FUEL_PER_GEN = 0.03
    GAS_PER_GEN = 0.06

    # Apply multipliers
    mccc = DAILY_McCC_AMOUNT * mccc_mult
    pia = DAILY_PIA_AMOUNT * pia_mult
    tia = DAILY_TIA_AMOUNT * tia_mult
    fuel = DAILY_FUEL_AMOUNT * fuel_mult
    gas = DAILY_GAS_AMOUNT * gas_mult

    mccc_gen = user.apply_holding_stacks() * mccc_mult
    pia_gen = PINTERACTIONS_PER_GEN * pia_mult
    tia_gen = TINTERACTIONS_PER_GEN * tia_mult
    fuel_gen = FUEL_PER_GEN * fuel_mult
    gas_gen = GAS_PER_GEN * gas_mult

    # Prepare UI values
    daily_mccc = mccc
    daily_pia = pia
    daily_tia = tia
    daily_fuel = fuel
    daily_gas = gas
    three_day_mccc = mccc_gen
    three_day_pia = pia_gen
    three_day_tia = tia_gen
    three_day_fuel = fuel_gen
    three_day_gas = gas_gen

    # Handle transfer of freebies (PInteractions, TInteractions, Fuel, Gas, McCC)
    if request.method == 'POST' and 'transfer_freebies' in request.form:
        if user.transfer_freebies():
            flash("🎉 Freebies successfully transferred!", "success")
        else:
            return redirect(url_for("cash"))

    def can_claim_daily(user):
        if user.last_daily_claim is None:
            return True
        return datetime.utcnow() - user.last_daily_claim >= CLAIM_COOLDOWN

    def can_claim_3day(user):
        if user.last_3day_generation is None:
            return True
        return datetime.utcnow() - user.last_3day_generation >= GENERATION_INTERVAL

    def calculate_claimed_and_generated(user):
        totals = (
            db.session.query(
                TransactionModel.data,
                func.sum(TransactionModel.amount)
            )
            .filter(TransactionModel.user_id == user.id)
            .filter(TransactionModel.tx_type == "reward")
            .group_by(TransactionModel.data)
            .all()
        )

        claimed_totals = {}
        generated_totals = {}

        for data, amount in totals:
            if data == "claimed":
                claimed_totals[data] = amount
            elif data == "generated":
                generated_totals[data] = amount

        return claimed_totals, generated_totals


    claimed_total, generated_total = calculate_claimed_and_generated(user)
    eligible_daily = can_claim_daily(user)
    eligible_3day = can_claim_3day(user)

    now = datetime.utcnow()
    changes_made = False

    given_playtime = db.session.query(db.func.sum(UserListening.playtime))\
        .join(Track).filter(Track.user_id != user.id).scalar() or 0
    received_playtime = db.session.query(func.sum(Track.playtime)).filter_by(user_id=user.id).scalar() or 0

    listening_mccc = round(received_playtime * 0.00000000361, 10)
    listening_fuel = round(received_playtime * 0.0000000045313, 10)
    listening_gas = round(received_playtime * -0.0000000131, 10)
    listened_mccc = round(given_playtime * 0.0000003521316, 10)
    listened_fuel = round(given_playtime * -0.0000007, 10)
    listened_gas = round(given_playtime * 0.0000003, 10)

    user_data = {
        'mccc_balance': user.mccc_balance,
        'itc_balance': user.itc_balance,
        'balance': user.money_balance,
        'pinteraction_balance': user.pinteraction_balance,
        'tinteraction_balance': user.tinteraction_balance,
        'fuel_balance': user.fuel_balance,
        'gas_balance': user.gas_balance
    }

    reward_txs = []

    eligible_daily = can_claim_daily(user)
    eligible_3day = can_claim_3day(user)

    if changes_made and reward_txs:
        try:
            previous_hash = blockchain.last_block.hash if blockchain.last_block else "0"
            new_index = blockchain.last_block.index + 1 if blockchain.last_block else 0
            timestamp = datetime.utcnow().isoformat()

            block_model = BlockModel(
                index=new_index,
                timestamp=timestamp,
                proof=blockchain.proof_of_work(blockchain.last_block.proof if blockchain.last_block else 0),
                previous_hash=previous_hash,
                block_type="generations",
                creator_id=user.id
            )
            db.session.add(block_model)
            db.session.flush()

            for tx in reward_txs:
                tx.block_id = block_model.id
                db.session.add(tx)

            app.logger.info(f"[CashClaim] Block model committed to DB with index {new_index}")
            app.logger.debug(f"[CashClaim] Reward transactions linked to block ID {block_model.id}")

            if not hasattr(blockchain, "pentapool") or not isinstance(blockchain.pentapool, dict):
                blockchain.pentapool = {
                    "listenings": [],
                    "interactions": [],
                    "generations": [],
                    "trades": [],
                    "shop": []
                }
            blockchain.pentapool["generations"].extend([tx.to_dict() for tx in reward_txs])
            app.logger.info(f"[CashClaim] Pentapool updated")

            db.session.commit()
            app.logger.info(f"[CashClaim] DB commit done")

            if hasattr(blockchain, "try_auto_mine"):
                blockchain.try_auto_mine()
                app.logger.info(f"[CashClaim] Auto-mine triggered")

        except Exception as e:
            db.session.rollback()
            app.logger.error(f"[CashClaim][ERROR] Blockchain commit failed: {e}", exc_info=True)
            flash("⚠️ Failed to commit blockchain rewards.", "danger")
            return redirect(url_for("cash"))

    try:
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        app.logger.error(f"DB commit failed: {e}", exc_info=True)
        raise

    for msg in messages:
        flash(msg, "success" if "🎉" in msg or "🎉" in msg else "info")

    # Claim counters
    user.count_total = user.count_one_day + user.count_three_days

    three_day_pia_total_amount = (daily_pia + daily_pia + daily_pia) + three_day_pia
    three_day_tia_total_amount = (daily_tia + daily_tia + daily_tia) + three_day_tia

    app.logger.info(f"[CashClaim] Claim process finished for user {user.id}")
    return render_template('cash.html', title=title, user=user, user_data=user_data, listening_mccc=listening_mccc,
                                        listening_fuel=listening_fuel, listening_gas=listening_gas,
                                        listened_mccc=listened_mccc, listened_fuel=listened_fuel,
                                        listened_gas=listened_gas,
                                        mccc=mccc,
                                        pia=pia,
                                        tia=tia,
                                        fuel=fuel,
                                        gas=gas,
                                        mccc_gen=mccc_gen,
                                        pia_gen=pia_gen,
                                        tia_gen=tia_gen,
                                        fuel_gen=fuel_gen,
                                        gas_gen=gas_gen,
                                        tier=tier_name,
                                        three_day_pia_total_amount=three_day_pia_total_amount,
                                        three_day_tia_total_amount=three_day_tia_total_amount,
                                        daily_mccc=daily_mccc,
                                        three_day_mccc=three_day_mccc,
                                        daily_pia=daily_pia,
                                        daily_tia=daily_tia,
                                        three_day_pia=three_day_pia,
                                        three_day_tia=three_day_tia,
                                        daily_fuel=daily_fuel,
                                        daily_gas=daily_gas,
                                        three_day_fuel=three_day_fuel,
                                        three_day_gas=three_day_gas,
                                        eligible_daily=eligible_daily, eligible_3day=eligible_3day )


@app.route("/cash/claim", methods=["POST"])
@login_required
def cash_claim():
    from decimal import Decimal
    from datetime import datetime, timedelta

    user = current_user
    now = datetime.utcnow()
    messages = []
    reward_txs = []

    # --- TIER & MULTIPLIERS ---
    VALID_TIERS = {'Iron', 'Bronze', 'Silver', 'Gold', 'Platinum', 'Emerald', 'Diamond', 'Saphir'}
    tier_name = (user.badge or "").replace("-User", "")
    if tier_name not in VALID_TIERS:
        tier_name = "Iron"

    TIER_MULTIPLIERS = {
        "Iron":     (1.0, 1.0, 1.0, 1.0, 1.0),
        "Bronze":   (1.3, 1.5, 1.5, 1.3, 2.5),
        "Silver":   (1.7, 2.0, 2.0, 1.7, 3.75),
        "Gold":     (2.5, 3.0, 3.0, 2.5, 5.1),
        "Platinum": (3.1, 3.5, 3.5, 3.1, 7.3),
        "Emerald":  (3.9, 4.0, 4.0, 3.9, 10.3),
        "Diamond":  (4.5, 5.0, 5.0, 4.5, 14.3),
        "Saphir":   (5.2, 5.5, 5.5, 5.2, 19.3),
    }
    mccc_mult, pia_mult, tia_mult, fuel_mult, gas_mult = TIER_MULTIPLIERS[tier_name]

    # --- BASE REWARDS ---
    DAILY_REWARDS_BASE = {
        "mccc_balance": Decimal("0.01"),
        "pinteraction_balance": Decimal("2"),
        "tinteraction_balance": Decimal("2"),
        "fuel_balance": Decimal("0.02"),
        "gas_balance": Decimal("0.0333")
    }
    GEN_REWARDS_BASE = {
        "mccc_balance": Decimal("0.0431"),
        "pinteraction_balance": Decimal("4"),
        "tinteraction_balance": Decimal("6"),
        "fuel_balance": Decimal("0.03"),
        "gas_balance": Decimal("0.06")
    }

    RESOURCE_FIELDS = {
        "McCC": "mccc_balance",
        "PIA": "pinteraction_balance",
        "TIA": "tinteraction_balance",
        "FUEL": "fuel_balance",
        "GAS": "gas_balance"
    }

    daily_rewards_calc = {
        "McCC": DAILY_REWARDS_BASE["mccc_balance"] * Decimal(str(mccc_mult)),
        "PIA": DAILY_REWARDS_BASE["pinteraction_balance"] * Decimal(str(pia_mult)),
        "TIA": DAILY_REWARDS_BASE["tinteraction_balance"] * Decimal(str(tia_mult)),
        "FUEL": DAILY_REWARDS_BASE["fuel_balance"] * Decimal(str(fuel_mult)),
        "GAS": DAILY_REWARDS_BASE["gas_balance"] * Decimal(str(gas_mult))
    }
    gen_rewards_calc = {
        "McCC": Decimal(str(user.apply_holding_stacks())) * Decimal(str(mccc_mult)),
        "PIA": GEN_REWARDS_BASE["pinteraction_balance"] * Decimal(str(pia_mult)),
        "TIA": GEN_REWARDS_BASE["tinteraction_balance"] * Decimal(str(tia_mult)),
        "FUEL": GEN_REWARDS_BASE["fuel_balance"] * Decimal(str(fuel_mult)),
        "GAS": GEN_REWARDS_BASE["gas_balance"] * Decimal(str(gas_mult))
    }

    CLAIM_COOLDOWN = timedelta(hours=24)
    GENERATION_INTERVAL = timedelta(days=3)

    daily_claimed = now - (user.last_daily_claim or datetime.min) >= CLAIM_COOLDOWN
    gen_claimed = now - (user.last_generation_time or datetime.min) >= GENERATION_INTERVAL

    # --- Compute totals for block ---
    totals = {
        res: float((daily_rewards_calc[res] if daily_claimed else 0) +
                   (gen_rewards_calc[res] if gen_claimed else 0))
        for res in RESOURCE_FIELDS.keys()
    }

    if daily_claimed or gen_claimed:
        try:
            blockchain = current_app.blockchain
            last_block = blockchain.get_last_block()

            block_data = {
                "user_id": user.id,
                "block_type": (
                    "daily_and_generation" if daily_claimed and gen_claimed
                    else "daily" if daily_claimed else "generation"
                ),
                "timestamp": now.isoformat(),
                "tier": tier_name,
                "rewards": {
                    "daily": {k: float(v) for k, v in daily_rewards_calc.items()} if daily_claimed else {},
                    "generation": {k: float(v) for k, v in gen_rewards_calc.items()} if gen_claimed else {},
                    "total": totals
                }
            }

            # Create blockchain block
            new_block = BlockchainBlock(
                index=last_block.index + 1,
                timestamp=now,
                transactions=[],
                previous_hash=BlockchainBlock.compute_hash(last_block),
                proof=blockchain.proof_of_work(last_block.proof),
                block_type=block_data["block_type"],
                creator_id=user.id,
            )
            new_block.hash = BlockchainBlock.compute_hash(new_block)
            blockchain.add_block(new_block)

            # Persist block to DB FIRST
            latest_db_block = db.session.query(BlockModel).order_by(BlockModel.index.desc()).first()
            new_index = (latest_db_block.index + 1) if latest_db_block else 1

            block_model = BlockModel(
                index=new_index,
                timestamp=new_block.timestamp,
                previous_hash=new_block.previous_hash,
                proof=new_block.proof,
                block_type=new_block.block_type,
                creator_id=new_block.creator_id,
                hash=new_block.hash,
                data=json.dumps(block_data)
            )
            db.session.add(block_model)
            db.session.flush()  # ✅ Now block_model.id exists but not yet committed

            # Apply rewards and create txs
            if daily_claimed:
                user.last_daily_claim = now
                for res, amt in daily_rewards_calc.items():
                    field_name = RESOURCE_FIELDS[res]
                    old_val = Decimal(str(getattr(user, field_name) or 0))
                    setattr(user, field_name, old_val + amt)
                    reward_txs.append(TransactionModel(
                        from_user=0,
                        to_user=user.id,
                        track_id=None,
                        amount=amt,
                        tx_type=f"reward_daily_{res.lower()}",
                        user_id=user.id,
                        block_id=block_model.id,
                        data=json.dumps({"source": "daily", "resource": res, "tier": tier_name}),
                        timestamp=now
                    ))
                messages.append("🎉 Daily Claim successful!")
            else:
                remaining = max((user.last_daily_claim + CLAIM_COOLDOWN - now).total_seconds(), 0)
                messages.append(f"⏳ Daily Claim available in {int(remaining // 60)} minutes.")

            if gen_claimed:
                user.last_generation_time = now
                for res, amt in gen_rewards_calc.items():
                    field_name = RESOURCE_FIELDS[res]
                    old_val = Decimal(str(getattr(user, field_name) or 0))
                    setattr(user, field_name, old_val + amt)
                    reward_txs.append(TransactionModel(
                        from_user=0,
                        to_user=user.id,
                        track_id=None,
                        amount=amt,
                        tx_type=f"reward_generation_{res.lower()}",
                        user_id=user.id,
                        block_id=block_model.id,
                        data=json.dumps({"source": "generation", "resource": res, "tier": tier_name}),
                        timestamp=now
                    ))
                messages.append("🎉 3-Day Generation successful!")
            else:
                remaining = max((user.last_generation_time + GENERATION_INTERVAL - now).total_seconds(), 0)
                messages.append(f"⏳ 3-Day Generation available in {int(remaining // 3600)} hours.")

            # Save transactions & user update
            db.session.add_all(reward_txs)
            db.session.add(user)
            db.session.commit()

        except Exception as e:
            db.session.rollback()
            app.logger.error(f"Cash claim blockchain error: {e}")
            flash("⚠️ Failed to commit blockchain rewards.", "danger")
            return redirect(url_for("cash"))

        try:
            # --- Compute total resources for pseudo Pentablock ---
            total_mccc = float(
                (daily_rewards_calc.get("McCC", 0) if daily_claimed else 0) +
                (gen_rewards_calc.get("McCC", 0) if gen_claimed else 0)
            )
            total_fuel = (
                (daily_rewards_calc.get("FUEL", Decimal(0)) if daily_claimed else Decimal(0)) +
                (gen_rewards_calc.get("FUEL", Decimal(0)) if gen_claimed else Decimal(0))
            )
            total_gas = (
                (daily_rewards_calc.get("GAS", Decimal(0)) if daily_claimed else Decimal(0)) +
                (gen_rewards_calc.get("GAS", Decimal(0)) if gen_claimed else Decimal(0))
            )

            if total_mccc > 0 or total_fuel > 0 or total_gas > 0:
                pentablock_id = str(uuid4())
                subblock_id = str(uuid4())

                i3_subblock = I3SubBlock(
                    pentablock_id=block_model.id,   # FK to the blockchain block
                    mc_used=total_mccc,
                    fuel_used=total_fuel,
                    gas_used=total_gas,
                    meta={
                        "interaction_type": "cash_claim",
                        "user_id": user.id,
                        "tier": tier_name,
                        "daily_claimed": daily_claimed,
                        "generation_claimed": gen_claimed,
                        "timestamp": now.isoformat(),
                        "source": "cash/claim"
                    }
                )

                db.session.add(i3_subblock)
                db.session.commit()

                # Push into pipeline
                process_mined_pentablock(pentablock_id)

                app.logger.info(
                    f"✅ CashClaim subblock saved: "
                    f"SubBlockID={subblock_id}, PentablockID={pentablock_id}, "
                    f"McCC={total_mccc}, FUEL={total_fuel}, GAS={total_gas}"
                )

        except Exception as e:
            app.logger.exception(f"Failed to feed cash/claim rewards into i3 pipeline: {e}")

    for msg in messages:
        flash(msg, "success" if "🎉" in msg else "info")

    return redirect(url_for("cash"))


@app.route("/cash/exchange", methods=["POST"])
@login_required
def cash_exchange():
    user = current_user
    try:
        # Get data from JSON or form
        data = request.get_json() or request.form
        from_token = data.get("from_currency")
        to_token = data.get("to_currency")
        try:
            amount = Decimal(data.get("amount", "0"))
        except InvalidOperation:
            return jsonify({'success': False, 'error': "Invalid amount format."}), 400

        # Validate token input
        if not from_token or not to_token or from_token == to_token:
            return jsonify({'success': False, 'error': "❌ Invalid token selection."}), 400

        # Load user balances as Decimals
        balances = {
            "mccc": Decimal(user.mccc_balance),
            "tia": Decimal(user.tinteraction_balance),
            "pia": Decimal(user.pinteraction_balance),
            "fuel": Decimal(user.fuel_balance),
            "gas": Decimal(user.gas_balance)
        }

        # Validate amount
        if amount <= 0 or amount > balances.get(from_token, Decimal("0")):
            return jsonify({'success': False, 'error': "❌ Invalid amount for conversion."}), 400

        # Lookup conversion rate
        rate_key = (from_token, to_token)
        rate = CONVERSION_RATES.get(rate_key)
        if not rate:
            return jsonify({'success': False, 'error': "❌ No valid conversion rate available."}), 400

        rate_decimal = Decimal(str(rate))  # ensure Decimal
        fee_percent = Decimal("0.18")

        # Perform conversion
        converted_raw = amount * rate_decimal
        fee = converted_raw * fee_percent
        final_amount = converted_raw - fee

        # Update balances
        setattr(user, f"{from_token}_balance", balances[from_token] - amount)
        setattr(user, f"{to_token}_balance", balances[to_token] + final_amount)

        # Optionally deduct interaction points (if required for exchange)
        user.pinteraction_balance = balances["pia"] - Decimal("2")
        user.tinteraction_balance = balances["tia"] - Decimal("2")           

        # Commit all changes
        db.session.commit()

        musicchain = MusicChain.query.first()  # <-- THIS LINE IS REQUIRED

        fee_float = float(fee)

        if to_token == 'mccc':
            musicchain.musicchain_balance_mccc = (musicchain.musicchain_balance_mccc or 0.0) + fee_float
            musicchain.burned_mccc = (musicchain.burned_mccc or 0.0) + fee_float
            fee_mccc = fee_float
            fee_fuel = 0.0
            fee_gas = 0.0
        elif to_token == 'fuel':
            musicchain.musicchain_balance_fuel = (musicchain.musicchain_balance_fuel or 0.0) + fee_float
            musicchain.burned_fuel = (musicchain.burned_fuel or 0.0) + fee_float
            fee_mccc = 0.0
            fee_fuel = fee_float
            fee_gas = 0.0
        elif to_token == 'gas':
            musicchain.musicchain_balance_gas = (musicchain.musicchain_balance_gas or 0.0) + fee_float
            musicchain.burned_gas = (musicchain.burned_gas or 0.0) + fee_float
            fee_mccc = 0.0
            fee_fuel = 0.0
            fee_gas = fee_float
        else:
            fee_mccc = 0.0
            fee_fuel = 0.0
            fee_gas = 0.0

        # Log exchange to MusicChainLog
        log = MusicChainLog(
            user_id=user.id,
            track_id=None,
            fuel_delta=fee_fuel,
            gas_delta=fee_gas,
            mccc_delta=fee_mccc,
            reason=f"Exchange {amount:.4f} {from_token.upper()} ➡️ {final_amount:.4f} {to_token.upper()} (fee {fee:.4f})"
        )
        db.session.add(log)
        db.session.commit()

        flash(f'💥 MusicChain received fee burn: +{fee_mccc:.10f} McCC, +{fee_fuel:.10f} FUEL, +{fee_gas:.10f} GAS')

        musicchain_log = MusicChainLog(
            user_id=user.id,
            track_id=None,
            mccc_delta=fee_mccc,
            fuel_delta=fee_fuel,
            gas_delta=fee_gas,
            reason='burned_exchange_fee',
            timestamp=datetime.utcnow()
        )
        db.session.add(musicchain_log)

        # Return success response
        return jsonify({
            'success': True,
            'from_currency': from_token,
            'to_currency': to_token,
            'amount_exchanged': float(amount),
            'converted_final': float(final_amount),
            'fee': float(fee),
            'new_balances': {
                'from': float(getattr(user, f"{from_token}_balance")),
                'to': float(getattr(user, f"{to_token}_balance"))
            }
        }), 200

    except Exception as e:
        return jsonify({'success': False, 'error': f"💥 {str(e)}"}), 500


from sqlalchemy import func, desc
@app.route('/top_tracks', methods=['GET'])
def get_top_tracks():
    try:
        # Fetch the track data along with the original poster's username and calculated score
        tracks_data = (
            db.session.query(
                Track.id,
                Track.title,
                Track.artistname,
                User.username,
                Track.genre,
                Track.uploaded_at,
                Track.audio_filename,
                Track.track_image_filename,
                Track.listenings,
                Track.like_count,
                Track.repost_count,
                Track.track_followers_count,
                Track.downloads_count,
                Track.comment_count,
                # Calculate score for the track
                (
                    (Track.playtime * 0.2) + 
                    (Track.listenings * 0.2) + 
                    (Track.like_count * 0.2) + 
                    (Track.repost_count * 0.2) +
                    (Track.track_followers_count * 0.3) +
                    (Track.downloads_count * 0.25) +
                    (Track.comment_count * 0.25)
                ).label('score')
            )
            .join(User, Track.user_id == User.id)  # Join Track with User based on user_id
            .order_by(desc('score'))
            .limit(103)
            .all()
        )
    except Exception as e:
        logger.error(f"Error retrieving track data: {e}")
        tracks_data = []

    # Process the tracks data into a list of dictionaries
    processed_tracks_data = [
        {
            'id': track.id,
            'title': track.title,
            'artistname': track.artistname,
            'username': track.username,  # This is the original poster's username
            'encoded_title': quote_plus(track.title),
            'genre': track.genre,
            'uploaded_at': track.uploaded_at,
            'audio_filename': track.audio_filename,
            'track_image_filename': track.track_image_filename,
            'listenings': track.listenings,
            'like_count': track.like_count,
            'repost_count': track.repost_count,
            'track_followers_count': track.track_followers_count,
            'downloads_count': track.downloads_count,
            'score': track.score  # Include the score
        }
        for track in tracks_data
    ]

    return jsonify(processed_tracks_data)

@app.route('/top_tracks_playtime', methods=['GET'])
def get_top_tracks_by_playtime():
    try:
        tracks_data = (
            db.session.query(
                Track.title,
                Track.artistname,
                Track.playtime
            )
            .order_by(desc(Track.playtime))
            .limit(50)
            .all()
        )
    except Exception as e:
        logger.error(f"Error retrieving playtime data: {e}")
        tracks_data = []

    return jsonify([
        {
            'title': track.title,
            'artistname': track.artistname,
            'playtime': track.playtime
        }
        for track in tracks_data
    ])

@app.route('/top_tracks_engagement', methods=['GET'])
def get_top_tracks_by_engagement():
    try:
        tracks_data = (
            db.session.query(
                Track.title,
                Track.artistname,
                (Track.like_count + Track.repost_count + Track.comment_count +
                 Track.downloads_count + Track.track_followers_count).label('engagement_score')
            )
            .order_by(desc('engagement_score'))
            .limit(50)
            .all()
        )
    except Exception as e:
        logger.error(f"Error retrieving engagement data: {e}")
        tracks_data = []

    return jsonify([
        {
            'title': track.title,
            'artistname': track.artistname,
            'engagement_score': track.engagement_score
        }
        for track in tracks_data
    ])


@app.route('/highest_valuable')
def highest_valuable_tracks():
    # Constants for MCCC calculations
    MCCC_PER_SEC_LISTENER = 0.0000003521316
    MCCC_PER_SEC_CREATOR = 0.00000000361
    MCCC_PER_SEC_CHAIN = 0.00000000301

    # Get tracks with owners
    tracks_data = db.session.query(Track, User).join(User, Track.user_id == User.id).options(
        joinedload(Track.user)).all()

    processed_tracks_data = []

    for track, owner in tracks_data:
        playtime = track.playtime or 0
        listener_mccc = round(playtime * MCCC_PER_SEC_LISTENER, 10)
        creator_mccc = round(playtime * MCCC_PER_SEC_CREATOR, 10)
        chain_mccc = round(playtime * MCCC_PER_SEC_CHAIN, 10)
        likes_mccc = (track.like_count or 0) * 0.000466
        boosts_mccc = (track.repost_count or 0) * 0.000466
        followers_mccc = (track.track_followers_count or 0) * 0.02477
        downloads_mccc = (track.downloads_count or 0) * 0.33277
        comments_mccc = (track.comment_count or 0) * 0.000466   
        total_mccc = round(listener_mccc + creator_mccc + chain_mccc + likes_mccc + boosts_mccc + followers_mccc + downloads_mccc + comments_mccc, 10)

        processed_tracks_data.append({
            'id': track.id,
            'title': track.title,
            'trackname': track.trackname,
            'artistname': track.artistname,
            'username': owner.username,
            'encoded_title': quote_plus(track.title),
            'genre': track.genre,
            'uploaded_at': track.uploaded_at,
            'audio_filename': track.audio_filename,
            'track_image_filename': track.track_image_filename,
            'listenings': track.listenings,
            'playtime': playtime,
            'track_followers_count': track.track_followers_count,
            'downloads_count': track.downloads_count,
            'description': track.description,
            'total_mccc': total_mccc,
            'owner_gas_balance': owner.gas_balance or 0
        })

    # Sort by total_mccc descending
    top_valuable_tracks = sorted(processed_tracks_data, key=lambda x: x['total_mccc'], reverse=True)

    return render_template(
        'highest_valuable.html',
        title='Most Valuable Tracks',
        top_tracks=top_valuable_tracks[:103]  # show top 103
    )

@app.route('/top_tracks_mccc_value', methods=['GET'])
def top_tracks_mccc_value():
    # Constants for McCC calculations
    MCCC_PER_SEC_LISTENER = 0.0000003521316
    MCCC_PER_SEC_CREATOR = 0.00000000361
    MCCC_PER_SEC_CHAIN = 0.00000000301

    try:
        # Query tracks with user data
        tracks_data = (
            db.session.query(Track, User)
            .join(User, Track.user_id == User.id)
            .options(joinedload(Track.user))
            .all()
        )

        track_chart_data = []

        for track, owner in tracks_data:
            playtime = track.playtime or 0
            listener_mccc = round(playtime * MCCC_PER_SEC_LISTENER, 10)
            creator_mccc = round(playtime * MCCC_PER_SEC_CREATOR, 10)
            chain_mccc = round(playtime * MCCC_PER_SEC_CHAIN, 10)
            likes_mccc = (track.like_count or 0) * 0.000466
            boosts_mccc = (track.repost_count or 0) * 0.000466
            followers_mccc = (track.track_followers_count or 0) * 0.02477
            downloads_mccc = (track.downloads_count or 0) * 0.33277
            comments_mccc = (track.comment_count or 0) * 0.000466   
            total_mccc = round(listener_mccc + creator_mccc + chain_mccc + likes_mccc + boosts_mccc + followers_mccc + downloads_mccc + comments_mccc, 10)

            track_chart_data.append({
                'title': track.title,
                'artistname': track.artistname,
                'mccc_value': total_mccc
            })

        # Sort by McCC value descending
        sorted_tracks = sorted(track_chart_data, key=lambda x: x['mccc_value'], reverse=True)

        return jsonify(sorted_tracks[:50])  # return top 50 for charting
    except Exception as e:
        logger.error(f"Error generating McCC chart data: {e}")
        return jsonify([]), 500


from sqlalchemy.orm import joinedload

@app.route('/most_wanted')
def most_wanted():
    likes_subq = db.session.query(
        UserLike.track_id, func.count().label('like_count')
    ).group_by(UserLike.track_id).subquery()

    reposts_subq = db.session.query(
        UserRepost.track_id, func.count().label('repost_count')
    ).group_by(UserRepost.track_id).subquery()

    follows_subq = db.session.query(
        TrackFollower.track_id, func.count().label('follow_count')
    ).group_by(TrackFollower.track_id).subquery()

    downloads_subq = db.session.query(
        Downloadings.track_id, func.count().label('download_count')
    ).group_by(Downloadings.track_id).subquery()

    comments_subq = db.session.query(
        Commentings.track_id, func.count().label('comment_count')
    ).group_by(Commentings.track_id).subquery()

    # Query tracks, join subqueries and User
    query = db.session.query(
        Track,
        User,
        func.coalesce(likes_subq.c.like_count, 0).label("likes"),
        func.coalesce(reposts_subq.c.repost_count, 0).label("reposts"),
        func.coalesce(follows_subq.c.follow_count, 0).label("follows"),
        func.coalesce(downloads_subq.c.download_count, 0).label("downloads"),
        func.coalesce(comments_subq.c.comment_count, 0).label("comments")
    ).join(User, Track.user_id == User.id)\
     .outerjoin(likes_subq, likes_subq.c.track_id == Track.id)\
     .outerjoin(reposts_subq, reposts_subq.c.track_id == Track.id)\
     .outerjoin(follows_subq, follows_subq.c.track_id == Track.id)\
     .outerjoin(downloads_subq, downloads_subq.c.track_id == Track.id)\
     .outerjoin(comments_subq, comments_subq.c.track_id == Track.id)\
     .order_by(Track.playtime.desc())\
     .limit(103)

    tracks_data = query.all()

    # Constants for MCCC calculations
    MCCC_PER_SEC_LISTENER = 0.0000003521316
    MCCC_PER_SEC_CREATOR = 0.00000000361
    MCCC_PER_SEC_CHAIN = 0.00000000301

    processed_tracks_data = []

    for track, owner, likes, reposts, follows, downloads, comments in tracks_data:
        playtime = track.playtime or 0
        listener_mccc = round(playtime * MCCC_PER_SEC_LISTENER, 10)
        creator_mccc = round(playtime * MCCC_PER_SEC_CREATOR, 10)
        chain_mccc = round(playtime * MCCC_PER_SEC_CHAIN, 10)
        likes_mccc = (track.like_count or 0) * 0.000466
        boosts_mccc = (track.repost_count or 0) * 0.000466
        followers_mccc = (track.track_followers_count or 0) * 0.02477
        downloads_mccc = (track.downloads_count or 0) * 0.33277
        comments_mccc = (track.comment_count or 0) * 0.000466   
        total_mccc = round(listener_mccc + creator_mccc + chain_mccc + likes_mccc + boosts_mccc + followers_mccc + downloads_mccc + comments_mccc, 10)

        processed_tracks_data.append({
            'id': track.id,
            'title': track.title,
            'trackname': track.trackname,
            'artistname': track.artistname,
            'username': owner.username,
            'encoded_title': quote_plus(track.title),
            'genre': track.genre,
            'uploaded_at': track.uploaded_at,
            'audio_filename': track.audio_filename,
            'track_image_filename': track.track_image_filename,
            'listenings': track.listenings,
            'playtime': playtime,
            'track_followers_count': follows,
            'downloads_count': downloads,
            'description': track.description,
            'total_mccc': total_mccc,
            'owner_gas_balance': owner.gas_balance or 0
        })

    return render_template('most_wanted.html', tracks=processed_tracks_data, TIER_ORDER=TIER_ORDER,
                                               TIER_REQUIREMENTS=TIER_REQUIREMENTS, TIER_ICONS=TIER_ICONS)

@app.route('/top_chainers')
def top_chainers():
    # Subquery: Total listening time per user
    listening_subq = db.session.query(
        UserListening.user_id,
        func.coalesce(func.sum(UserListening.playtime), 0).label('total_listening_time')
    ).group_by(UserListening.user_id).subquery()

    # Subquery: Total playtime RECEIVED by each user's tracks
    received_subq = db.session.query(
        Track.user_id.label('user_id'),
        func.coalesce(func.sum(Track.playtime), 0).label('total_received_playtime')
    ).group_by(Track.user_id).subquery()

    # Subquery: Number of tracks uploaded per user
    tracks_count_subq = db.session.query(
        Track.user_id,
        func.count(Track.id).label('tracks_uploaded')
    ).group_by(Track.user_id).subquery()

    # Subquery: Personal interactions received per user
    personal_interactions_subq = db.session.query(
        PInteraction.user_id.label('user_id'),
        func.count(PInteraction.id).label('personal_interactions')
    ).group_by(PInteraction.user_id).subquery()

    # Subquery: Track interactions received per track uploader
    track_interactions_subq = db.session.query(
        Track.user_id.label('user_id'),
        func.count(TInteraction.id).label('track_interactions')
    ).join(Track, TInteraction.track_id == Track.id) \
     .group_by(Track.user_id).subquery()

    # Subquery: Personal interactions sent per user
    pinter_sent_subq = db.session.query(
        PInteraction.user_id.label('user_id'),
        func.count(PInteraction.id).label('pinter')
    ).group_by(PInteraction.user_id).subquery()

    # Subquery: Track interactions sent per user
    tinter_sent_subq = db.session.query(
        TInteraction.user_id.label('user_id'),
        func.count(TInteraction.id).label('tinter_sent')
    ).group_by(TInteraction.user_id).subquery()

    # Query all relevant user data
    users = db.session.query(
        User.id,
        User.username,
        User.badge,
        User.mccc_balance,
        User.fuel_balance,
        User.gas_balance,
        func.coalesce(listening_subq.c.total_listening_time, 0).label('total_listening_time'),
        func.coalesce(received_subq.c.total_received_playtime, 0).label('total_received_playtime'),
        func.coalesce(tracks_count_subq.c.tracks_uploaded, 0).label('tracks_uploaded'),
        func.coalesce(personal_interactions_subq.c.personal_interactions, 0).label('personal_interactions'),
        func.coalesce(track_interactions_subq.c.track_interactions, 0).label('track_interactions'),
        func.coalesce(pinter_sent_subq.c.pinter, 0).label('pinter'),
        func.coalesce(tinter_sent_subq.c.tinter_sent, 0).label('tinter_sent')
    ) \
    .outerjoin(listening_subq, listening_subq.c.user_id == User.id) \
    .outerjoin(received_subq, received_subq.c.user_id == User.id) \
    .outerjoin(tracks_count_subq, tracks_count_subq.c.user_id == User.id) \
    .outerjoin(personal_interactions_subq, personal_interactions_subq.c.user_id == User.id) \
    .outerjoin(track_interactions_subq, track_interactions_subq.c.user_id == User.id) \
    .outerjoin(pinter_sent_subq, pinter_sent_subq.c.user_id == User.id) \
    .outerjoin(tinter_sent_subq, tinter_sent_subq.c.user_id == User.id) \
    .all()

    # Calculate max values for normalization (avoid division by zero)
    max_values = {
        'mccc': max([u.mccc_balance or 0 for u in users] or [1]),
        'playtime': max([u.total_listening_time or 0 for u in users] or [1]),
        'playtime2': max([u.total_received_playtime or 0 for u in users] or [1]),
        'fuel': max([u.fuel_balance or 0 for u in users] or [1]),
        'gas': max([u.gas_balance or 0 for u in users] or [1]),
        'pinter': max([u.pinter or 0 for u in users] or [1]),
        'tinter': max([u.track_interactions or 0 for u in users] or [1]),
        'sent': max([(u.pinter or 0) + (u.tinter_sent or 0) for u in users] or [1])
    }

    # Prepare user data with weighted scores
    weighted_users = []
    for u in users:
        total_sent = (u.pinter or 0) + (u.tinter_sent or 0)
        score = (
            (u.mccc_balance or 0) / max_values['mccc'] * 0.20 +
            (u.total_listening_time or 0) / max_values['playtime'] * 0.20 +
            (u.total_received_playtime or 0) / max_values['playtime'] * 0.15 +
            (u.fuel_balance or 0) / max_values['fuel'] * 0.075 +
            (u.gas_balance or 0) / max_values['gas'] * 0.075 +
            (u.pinter or 0) / (max_values['pinter'] or 1) * 0.15 +
            (u.track_interactions or 0) / (max_values['tinter'] or 1) * 0.15
        )

        weighted_users.append({
            'id': u.id,
            'username': u.username,
            'badge': u.badge,
            'mccc_balance': round(u.mccc_balance or 0, 6),
            'fuel_balance': round(u.fuel_balance or 0, 6),
            'gas_balance': round(u.gas_balance or 0, 6),
            'total_listening_time': u.total_listening_time or 0,
            'total_received_playtime': u.total_received_playtime or 0,
            'tracks_uploaded': u.tracks_uploaded or 0,
            'personal_interactions': u.personal_interactions or 0,
            'track_interactions': u.track_interactions or 0,
            'total_sent_interactions': total_sent,
            'score': round(score, 6)
        })

    # Sort by score descending
    weighted_users.sort(key=lambda x: x['score'], reverse=True)

    return render_template('top_chainers.html', users=weighted_users, TIER_ICONS=TIER_ICONS)


@app.route('/feed')
def feed():
    limit = 9

    # Subqueries for counts (same as you have)
    like_subq = db.session.query(
        UserLike.track_id,
        func.count(UserLike.id).label('like_count')
    ).group_by(UserLike.track_id).subquery()

    repost_subq = db.session.query(
        UserRepost.track_id,
        func.count(UserRepost.id).label('repost_count')
    ).group_by(UserRepost.track_id).subquery()

    follow_subq = db.session.query(
        TrackFollower.track_id,
        func.count(TrackFollower.id).label('follow_count')
    ).group_by(TrackFollower.track_id).subquery()

    download_subq = db.session.query(
        Downloadings.track_id,
        func.count(Downloadings.id).label('download_count')
    ).group_by(Downloadings.track_id).subquery()

    comment_subq = db.session.query(
        Commentings.track_id,
        func.count(Commentings.id).label('comment_count')
    ).group_by(Commentings.track_id).subquery()

    # Constants for MCCC calculation (from your /most_wanted)
    MCCC_PER_SEC_LISTENER = 0.0000003521316
    MCCC_PER_SEC_CREATOR = 0.00000000361
    MCCC_PER_SEC_CHAIN = 0.00000000301

    def get_top_tracks(metric_label):
        results = db.session.query(
            Track,
            User.username,
            func.coalesce(like_subq.c.like_count, 0).label('like_count'),
            func.coalesce(repost_subq.c.repost_count, 0).label('repost_count'),
            func.coalesce(follow_subq.c.follow_count, 0).label('follow_count'),
            func.coalesce(download_subq.c.download_count, 0).label('download_count'),
            func.coalesce(comment_subq.c.comment_count, 0).label('comment_count')
        ).join(User, Track.user_id == User.id)\
         .outerjoin(like_subq, like_subq.c.track_id == Track.id)\
         .outerjoin(repost_subq, repost_subq.c.track_id == Track.id)\
         .outerjoin(follow_subq, follow_subq.c.track_id == Track.id)\
         .outerjoin(download_subq, download_subq.c.track_id == Track.id)\
         .outerjoin(comment_subq, comment_subq.c.track_id == Track.id)\
         .order_by(db.desc(text(metric_label)))\
         .limit(limit).all()

        processed = []
        for track, username, like_count, repost_count, follow_count, download_count, comment_count in results:
            playtime = track.playtime or 0
            listener_mccc = round(playtime * MCCC_PER_SEC_LISTENER, 10)
            creator_mccc = round(playtime * MCCC_PER_SEC_CREATOR, 10)
            chain_mccc = round(playtime * MCCC_PER_SEC_CHAIN, 10)
            likes_mccc = (track.like_count or 0) * 0.000466
            boosts_mccc = (track.repost_count or 0) * 0.000466
            followers_mccc = (track.track_followers_count or 0) * 0.02477
            downloads_mccc = (track.downloads_count or 0) * 0.33277
            comments_mccc = (track.comment_count or 0) * 0.000466   
            total_mccc = round(listener_mccc + creator_mccc + chain_mccc + likes_mccc + boosts_mccc + followers_mccc + downloads_mccc + comments_mccc, 10)

            processed.append({
                'id': track.id,
                'title': track.title,
                'trackname': track.trackname,
                'artistname': track.artistname,
                'username': username,
                'encoded_title': quote_plus(track.title),
                'genre': track.genre,
                'uploaded_at': track.uploaded_at,
                'audio_filename': track.audio_filename,
                'track_image_filename': track.track_image_filename,
                'listenings': track.listenings,
                'playtime': playtime,
                'download_count': download_count,
                'follow_count': follow_count,
                'like_count': like_count,
                'repost_count': repost_count,
                'comment_count': comment_count,
                'total_mccc': total_mccc,
            })

        return processed

    feed_data = {
        "❤️ Most Liked ❤️": get_top_tracks('like_count'),
        "🚀 Most Boosted 🚀": get_top_tracks('repost_count'),
        "🕵️‍♀️ Most Followed 🕵️‍♀️": get_top_tracks('follow_count'),
        "💾 Most Downloaded 💾": get_top_tracks('download_count'),
        "💬 Most Commented 💬": get_top_tracks('comment_count'),
    }

    return render_template('feed.html', feed_data=feed_data)

@app.route('/recommendation')
@login_required
def recommendation():
    # Constants
    MCCC_PER_SEC_LISTENER = 0.0000003521316
    MCCC_PER_SEC_CREATOR = 0.00000000361
    MCCC_PER_SEC_CHAIN = 0.00000000301

    # Get genres listened to by current user
    listened_genres = (
        db.session.query(Track.genre)
        .join(UserListening, UserListening.track_id == Track.id)
        .filter(UserListening.user_id == current_user.id)
        .distinct()
        .all()
    )
    listened_genres = [g[0] for g in listened_genres if g[0]]

    if not listened_genres:
        flash("You haven't listened to enough tracks yet to get recommendations 💡", 'info')
        return render_template('recommendation.html', recommendations=[])

    # Subqueries for counts
    like_subq = db.session.query(UserLike.track_id, func.count(UserLike.id).label('like_count')).group_by(UserLike.track_id).subquery()
    repost_subq = db.session.query(UserRepost.track_id, func.count(UserRepost.id).label('repost_count')).group_by(UserRepost.track_id).subquery()
    follow_subq = db.session.query(TrackFollower.track_id, func.count(TrackFollower.id).label('follow_count')).group_by(TrackFollower.track_id).subquery()
    download_subq = db.session.query(Downloadings.track_id, func.count(Downloadings.id).label('download_count')).group_by(Downloadings.track_id).subquery()
    comment_subq = db.session.query(Commentings.track_id, func.count(Commentings.id).label('comment_count')).group_by(Commentings.track_id).subquery()

    # Fetch recommended tracks
    raw_tracks = db.session.query(
        Track,
        User,
        User.gas_balance,
        func.coalesce(like_subq.c.like_count, 0),
        func.coalesce(repost_subq.c.repost_count, 0),
        func.coalesce(follow_subq.c.follow_count, 0),
        func.coalesce(download_subq.c.download_count, 0),
        func.coalesce(comment_subq.c.comment_count, 0)
    ).join(User, Track.user_id == User.id)\
     .outerjoin(like_subq, like_subq.c.track_id == Track.id)\
     .outerjoin(repost_subq, repost_subq.c.track_id == Track.id)\
     .outerjoin(follow_subq, follow_subq.c.track_id == Track.id)\
     .outerjoin(download_subq, download_subq.c.track_id == Track.id)\
     .outerjoin(comment_subq, comment_subq.c.track_id == Track.id)\
     .filter(Track.genre.in_(listened_genres), Track.user_id != current_user.id)\
     .all()

    # Process and calculate MCCC
    track_data = []
    for track, owner, gas_balance, like_count, repost_count, follow_count, download_count, comment_count in raw_tracks:
        playtime = track.playtime or 0
        listener_mccc = round(playtime * MCCC_PER_SEC_LISTENER, 10)
        creator_mccc = round(playtime * MCCC_PER_SEC_CREATOR, 10)
        chain_mccc = round(playtime * MCCC_PER_SEC_CHAIN, 10)
        likes_mccc = (track.like_count or 0) * 0.000466
        boosts_mccc = (track.repost_count or 0) * 0.000466
        followers_mccc = (track.track_followers_count or 0) * 0.02477
        downloads_mccc = (track.downloads_count or 0) * 0.33277
        comments_mccc = (track.comment_count or 0) * 0.000466   
        total_mccc = round(listener_mccc + creator_mccc + chain_mccc + likes_mccc + boosts_mccc + followers_mccc + downloads_mccc + comments_mccc, 10)

        track_data.append({
            'track': track,
            'trackname': track.trackname,
            'encoded_title': track.title.replace(' ', '+'),  # <-- Add this
            'owner': owner,
            'total_mccc': total_mccc,
            'gas_balance': gas_balance,
            'like_count': like_count,
            'repost_count': repost_count,
            'follow_count': follow_count,
            'download_count': download_count,
            'comment_count': comment_count
        })

    sorted_tracks = sorted(track_data, key=lambda x: x['total_mccc'], reverse=True)[:30]
    return render_template('recommendation.html', recommendations=sorted_tracks)

@app.route("/effectificienty/")
@login_required
def effectificienty():
    return render_template("metrics.html", title=f"MusicChain -  Effectificienty Progression For {current_user.username} 🎯📈")

@app.route("/effectificienty/data")
@login_required
def effectificienty_data():
    user = current_user
    history = (
        UserEffectificienty.query
        .filter_by(user_id=user.id)
        .order_by(UserEffectificienty.timestamp.asc())
        .all()
    )
    data = [
        {
            "timestamp": e.timestamp.strftime("%Y-%m-%d") if e.timestamp else None,
            "score": e.score
        } for e in history
    ]
    return jsonify(data)

from flask import render_template, request, session, url_for
from flask_login import login_required, current_user
from sqlalchemy.orm import joinedload
from sqlalchemy import func
from math import ceil
from urllib.parse import quote_plus
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

@app.route('/favourite-recordings', methods=['GET', 'POST'])
@login_required
def favourite_recordings():
    title = "MusicChain - Your 🌟 Favourite-Recordings 🌟"
    user = current_user
    user_status = session.get('user_status', 'guest')

    # Query parameters
    track_type = request.args.get('track_type')
    has_video = request.args.get('has_video')
    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')

    page = request.args.get('page', 1, type=int)
    per_page = 13

    # Base query
    favourite_track_ids = [
        tid for (tid,) in db.session.query(UserFavourite.track_id)
        .filter_by(user_id=user.id).all()
    ]
    query = Track.query.options(joinedload(Track.user))
    if favourite_track_ids:
        query = query.filter(Track.id.in_(favourite_track_ids))
    else:
        query = query.filter(False)  # Empty list fallback

    # Apply filters
    if track_type == 'song':
        query = query.filter(Track.type == 'song')
    elif track_type == 'mix':
        query = query.filter(Track.type == 'mix')

    if has_video == 'video':
        query = query.filter(Track.video_filename.isnot(None))
    elif has_video == 'novideo':
        query = query.filter(Track.video_filename.is_(None))

    if search_query:
        try:
            if filter_by == 'username':
                query = query.join(User).filter(User.username.ilike(f"%{search_query}%"))
            elif filter_by == 'genre':
                query = query.filter(Track.genre.ilike(f"%{search_query}%"))
            elif filter_by == 'trackname':
                query = query.filter(Track.trackname.ilike(f"%{search_query}%"))
            elif filter_by == 'created_at':
                search_date = datetime.strptime(search_query, '%Y-%m-%d')
                query = query.filter(Track.uploaded_at >= search_date)
            elif filter_by == 'user_id' and search_query.isdigit():
                query = query.filter(Track.user_id == int(search_query))
        except ValueError as e:
            logger.error(f"Filtering error: {e}")

    total_tracks = query.count()
    total_pages = ceil(total_tracks / per_page)
    tracks_data = query.order_by(Track.uploaded_at.desc()) \
        .offset((page - 1) * per_page).limit(per_page).all()

    # Preload user actions
    user_id = user.id
    liked_track_ids = {tid for (tid,) in db.session.query(UserLike.track_id).filter_by(user_id=user_id)}
    reposted_track_ids = {tid for (tid,) in db.session.query(UserRepost.track_id).filter_by(user_id=user_id)}
    followed_track_ids = {tid for (tid,) in db.session.query(TrackFollower.track_id).filter_by(follower_id=user_id)}
    downloaded_track_ids = {tid for (tid,) in db.session.query(Downloadings.track_id).filter_by(user_id=user_id)}
    commented_track_ids = {tid for (tid,) in db.session.query(Commentings.track_id).filter_by(user_id=user_id)}
    favourited_track_ids = {tid for (tid,) in db.session.query(UserFavourite.track_id).filter_by(user_id=user_id)}

    # MCCC Constants
    MCCC_PER_SEC_LISTENER = 0.0000003521316
    MCCC_PER_SEC_CREATOR = 0.00000000361
    MCCC_PER_SEC_CHAIN = 0.00000000301

    processed_tracks_data = []
    total_mccc_listener = total_mccc_creator = total_mccc_chain = total_mccc_combined = 0.0

    for track in tracks_data:
        owner = track.user
        playtime = track.playtime or 0

        listener_mccc = round(playtime * MCCC_PER_SEC_LISTENER, 10)
        creator_mccc = round(playtime * MCCC_PER_SEC_CREATOR, 10)
        chain_mccc = round(playtime * MCCC_PER_SEC_CHAIN, 10)
        likes_mccc = (track.like_count or 0) * 0.00039
        boosts_mccc = (track.repost_count or 0) * 0.00039
        followers_mccc = (track.track_followers_count or 0) * 0.02477
        downloads_mccc = (track.downloads_count or 0) * 0.33277
        comments_mccc = (track.comment_count or 0) * 0.00039
        total_mccc = round(
            listener_mccc + creator_mccc + chain_mccc +
            likes_mccc + boosts_mccc + followers_mccc +
            downloads_mccc + comments_mccc, 10
        )

        processed_tracks_data.append({
            'id': track.id,
            'title': track.title,
            'trackname': track.trackname,
            'artistname': track.artistname,
            'username': owner.username,
            'encoded_title': quote_plus(track.title),
            'genre': track.genre,
            'uploaded_at': track.uploaded_at,
            'audio_filename': track.audio_filename,
            'audio_url': url_for('serve_file', filename=track.audio_filename) \
             if track.audio_filename and isinstance(track.audio_filename, str) else None,
            'track_image_filename': track.track_image_filename,
            'background_image_filename': track.background_image_filename,
            'video_filename': track.video_filename,
            'listenings': track.listenings,
            'playtime': playtime,
            'like_count': track.like_count,
            'repost_count': track.repost_count,
            'track_followers_count': track.track_followers_count,
            'downloads_count': track.downloads_count,
            'description': track.description,
            'type': track.type,
            'listener_mccc': listener_mccc,
            'creator_mccc': creator_mccc,
            'chain_mccc': chain_mccc,
            'total_mccc': total_mccc,
            'available_owner_gas': owner.gas_balance or 0,
            'liked': track.id in liked_track_ids,
            'reposted': track.id in reposted_track_ids,
            'followed': track.id in followed_track_ids,
            'downloaded': track.id in downloaded_track_ids,
            'commented': track.id in commented_track_ids,
            'is_favourited': track.id in favourited_track_ids,
        })

        total_mccc_listener += listener_mccc
        total_mccc_creator += creator_mccc
        total_mccc_chain += chain_mccc
        total_mccc_combined += total_mccc

    # Comment counts
    try:
        comment_counts = dict(
            db.session.query(UserComments.track_id, func.count()).group_by(UserComments.track_id).all()
        )
    except Exception as e:
        logger.error(f"Error retrieving comment counts: {e}")
        comment_counts = {}

    # Followed users
    try:
        followed_users = {
            follow.followed_id for follow in TrackFollower.query.filter_by(follower_id=user.id).all()
        }
    except Exception as e:
        logger.error(f"Error retrieving followed users: {e}")
        followed_users = set()

    # Enrich track data
    enriched_tracks_data = enrich_track_data(processed_tracks_data, followed_users)

    for track in enriched_tracks_data:
        track['comment_count'] = comment_counts.get(track['id'], 0)

    # Track for initial preview
    focus_track = request.args.get('focus_track')
    track = enriched_tracks_data[0] if enriched_tracks_data else None

    return render_template(
        'favourite_recordings.html',
        title=title,
        user=user,
        user_status=user_status,
        track=track,
        tracks_data=enriched_tracks_data,
        search_query=search_query,
        filter_by=filter_by,
        track_type=track_type,
        has_video=has_video,
        page=page,
        total_pages=total_pages,
        library_tracks=tracks_data,
        total_mccc_listener=round(total_mccc_listener, 10),
        total_mccc_creator=round(total_mccc_creator, 10),
        total_mccc_chain=round(total_mccc_chain, 10),
        total_mccc_combined=round(total_mccc_combined, 10),
        focus_track=focus_track,
    )

from datetime import datetime

from decimal import Decimal

@app.route('/trading-market', methods=['GET', 'POST'])
@login_required
def trading_market():
    title = "MusicChain - ⚖️🏦 Trading-Market 🏦⚖️"
    resource_from = request.form.get('resource_from')
    resource_to = request.form.get('resource_to')
    amount_from_dec = request.form.get('amount_from')
    amount_to_dec = request.form.get('amount_to')

    # Show all open trade offers except user's own
    open_offers = TradeOffer.query.filter(
        TradeOffer.status == 'open',
        TradeOffer.user_from_id != current_user.id
    ).order_by(TradeOffer.created_at.desc()).all()

    # Show user's own open offers
    own_offers = TradeOffer.query.filter(
        TradeOffer.user_from_id == current_user.id,
        TradeOffer.status == 'open'
    ).order_by(TradeOffer.created_at.desc()).all()

    # Show recent trade history (limit 50)
    trade_history = TradeHistory.query.order_by(TradeHistory.traded_at.desc()).limit(313).all()

    if request.method == 'POST':
        action = request.form.get('action')

        if action == 'create_offer':
            resource_from = request.form.get('resource_from')
            amount_from = request.form.get('amount_from', '0')
            resource_to = request.form.get('resource_to')
            amount_to = request.form.get('amount_to', '0')

            try:
                amount_from_dec = Decimal(amount_from)
                amount_to_dec = Decimal(amount_to)
            except:
                flash('Invalid amount entered.', 'error')
                return redirect(url_for('trading_market'))

            valid_resources = {'mccc', 'fuel', 'gas', 'money', 'pinteraction', 'tinteraction'}

            if amount_from_dec <= 0 or amount_to_dec <= 0:
                flash('Amounts must be positive.', 'error')
                return redirect(url_for('trading_market'))

            if resource_from == resource_to:
                flash('Resources must be different for trading.', 'error')
                return redirect(url_for('trading_market'))

            if resource_from not in valid_resources or resource_to not in valid_resources:
                flash('Invalid resource selected.', 'error')
                return redirect(url_for('trading_market'))

            sender_balance = getattr(current_user, f'{resource_from}_balance', None)
            if sender_balance is None:
                flash('Invalid resource to give.', 'error')
                return redirect(url_for('trading_market'))

            if not isinstance(sender_balance, Decimal):
                sender_balance = Decimal(str(sender_balance))

            if sender_balance < amount_from_dec:
                flash(f'Insufficient {resource_from} balance to create this offer.', 'error')
                return redirect(url_for('trading_market'))

            offer = TradeOffer(
                user_from=current_user,
                resource_from=resource_from,
                amount_from=float(amount_from_dec),
                resource_to=resource_to,
                amount_to=float(amount_to_dec)
            )

            current_user.pinteraction_balance -= 5
            current_user.tinteraction_balance -= 3  

            db.session.add(offer)
            db.session.commit()

            flash('Trade offer created successfully, PIAs -5 & TIAs -3 reduced!', 'success')
            return redirect(url_for('trading_market'))

        elif action == 'accept_offer':
            offer_id = request.form.get('offer_id')
            offer = TradeOffer.query.get(offer_id)
            if not offer or offer.status != 'open':
                flash('Offer not available.', 'error')
                return redirect(url_for('trading_market'))

            valid_resources = {'mccc', 'fuel', 'gas', 'money', 'pinteraction', 'tinteraction'}
            if offer.resource_from not in valid_resources or offer.resource_to not in valid_resources:
                flash('Invalid resource in trade offer.', 'error')
                return redirect(url_for('trading_market'))

            amount_from_dec = Decimal(str(offer.amount_from))
            amount_to_dec = Decimal(str(offer.amount_to))

            # === Calculate transaction fees ===
            fee_creator = (amount_to_dec * Decimal('0.065')).quantize(Decimal('0.0001'))
            fee_accepter = (amount_from_dec * Decimal('0.065')).quantize(Decimal('0.0001'))

            net_to_creator = amount_to_dec - fee_creator
            net_to_accepter = amount_from_dec - fee_accepter

            # === Get balances ===
            your_balance_to = Decimal(getattr(current_user, f'{offer.resource_to}_balance', 0) or 0)
            your_balance_from = Decimal(getattr(current_user, f'{offer.resource_from}_balance', 0) or 0)
            creator_balance_to = Decimal(getattr(offer.user_from, f'{offer.resource_to}_balance', 0) or 0)
            creator_balance_from = Decimal(getattr(offer.user_from, f'{offer.resource_from}_balance', 0) or 0)

            # === Check if they have enough ===
            if your_balance_to < amount_to_dec:
                flash(f'Insufficient {offer.resource_to} balance to accept this offer.', 'error')
                return redirect(url_for('trading_market'))

            if creator_balance_from < amount_from_dec:
                flash(f'Offer creator no longer has enough {offer.resource_from}.', 'error')
                offer.status = 'cancelled'
                db.session.commit()
                return redirect(url_for('trading_market'))

            # === Transfer resources (minus fees) ===
            # Accepter (you) give `amount_to_dec` of resource_to, receive `net_to_accepter` of resource_from
            setattr(current_user, f'{offer.resource_to}_balance', your_balance_to - amount_to_dec)
            setattr(current_user, f'{offer.resource_from}_balance', your_balance_from + net_to_accepter)

            # Creator gives `amount_from_dec` of resource_from, receives `net_to_creator` of resource_to
            setattr(offer.user_from, f'{offer.resource_from}_balance', creator_balance_from - amount_from_dec)
            setattr(offer.user_from, f'{offer.resource_to}_balance', creator_balance_to + net_to_creator)

            # === Add fees to MusicChain balances ===
            # Fetch the single MusicChain instance (assuming one row)
            musicchain = MusicChain.query.first()

            # Fee from creator → always in resource_to
            if offer.resource_to in ('mccc', 'fuel', 'gas', 'money'):
                field_name = f"musicchain_balance_{offer.resource_to}"
                current_val = getattr(musicchain, field_name, Decimal('0'))
                setattr(musicchain, field_name, Decimal(str(current_val)) + fee_creator)

            # Fee from accepter → always in resource_from
            if offer.resource_from in ('mccc', 'fuel', 'gas', 'money'):
                field_name = f"musicchain_balance_{offer.resource_from}"
                current_val = getattr(musicchain, field_name, Decimal('0'))
                setattr(musicchain, field_name, Decimal(str(current_val)) + fee_accepter)


            # === Apply PIA/TIA fees ===
            current_user.pinteraction_balance -= 5
            current_user.tinteraction_balance -= 3    

            # === Notification ===
            if offer.user_from and offer.user_from.id != current_user.id:
                recent_notification = Notification.query.filter_by(
                    user_id=offer.user_from.id,
                    track_id=None,
                    notif_type='trade_accept'
                ).order_by(Notification.timestamp.desc()).first()

                if not recent_notification or (datetime.utcnow() - recent_notification.timestamp).total_seconds() > 600:
                    create_notification(
                        user_id=offer.user_from.id,
                        track_id=None,
                        notif_type='trade_accept',
                        message=f"⚖️ {current_user.username} accepted your Trade-Offer! ⚖️",
                        message2=f"🏦 You received {net_to_creator} {offer.resource_to} after fees 🏦"
                    )
            db.session.commit()

            # === Mark offer as accepted ===
            offer.status = 'accepted'

            # === Trade history ===
            trade = TradeHistory(
                user_from_id=offer.user_from_id,
                user_to_id=current_user.id,
                resource_from=offer.resource_from,
                amount_from=float(amount_from_dec),
                resource_to=offer.resource_to,
                amount_to=float(amount_to_dec),
                traded_at=datetime.utcnow()
            )
            db.session.add(trade)

            # === Blockchain transaction with fees info ===
            tx = TransactionModel(
                from_user=current_user.id,
                to_user=offer.user_from_id,
                track_id=None,
                amount=float(amount_to_dec),
                tx_type='trade_accept',
                user_id=current_user.id,
                data=json.dumps({
                    'resource_from': offer.resource_from,
                    'amount_from': float(amount_from_dec),
                    'net_amount_from': float(net_to_accepter),
                    'fee_on_from': float(fee_accepter),
                    'resource_to': offer.resource_to,
                    'amount_to': float(amount_to_dec),
                    'net_amount_to': float(net_to_creator),
                    'fee_on_to': float(fee_creator),
                    'offer_id': offer.id,
                    'action': 'accept',
                    'FUEL': 0,
                    'GAS': 0,
                    'McCC': 0,
                    'TIA': -10,
                    'PIA': -6,
                    'emoji': '💱'
                }),
                timestamp=datetime.utcnow()
            )

            # 5. Wrap in blockchain block
            last_block = blockchain.get_last_block()
            new_block = BlockchainBlock(
                index=last_block.index + 1,
                timestamp=datetime.utcnow(),
                transactions=[tx.to_dict()],
                previous_hash=BlockchainBlock.compute_hash(last_block),
                proof=blockchain.proof_of_work(last_block.proof),
                block_type="trades",
                creator_id=current_user.id
            )

            # 6. Assign hash
            new_block.hash = BlockchainBlock.compute_hash(new_block)

            # 7. Add to in-memory chain
            blockchain.add_block(new_block)

            # 8. Create DB model for block
            latest_block_db = db.session.query(BlockModel).order_by(BlockModel.index.desc()).first()
            new_index = latest_block_db.index + 1 if latest_block_db else 1

            block_model = BlockModel(
                index=new_index,
                timestamp=new_block.timestamp,
                previous_hash=new_block.previous_hash,
                proof=new_block.proof,
                block_type=new_block.block_type,
                creator_id=new_block.creator_id,
                hash=new_block.hash,
                data=json.dumps(new_block.to_dict())
            )
            db.session.add(block_model)
            db.session.commit()  # Commit to get block_model.id

            # 9. Link tx to DB block
            tx.block_id = block_model.id
            db.session.add(tx)

            # 10. Pentapool + auto-mine
            if not hasattr(blockchain, "pentapool") or not isinstance(blockchain.pentapool, dict):
                blockchain.pentapool = {
                    "listenings": [],
                    "interactions": [],
                    "generations": [],
                    "trades": [],
                    "shop": []
                }

            blockchain.pentapool['trades'].append(tx)

            if hasattr(current_app.blockchain, 'try_auto_mine'):
                current_app.blockchain.try_auto_mine()

            db.session.commit()
            app.logger.info(f"[Trade] Trade accepted, tx added to pentapool")

            try:
                # Compute total resources for the trade
                total_mccc = 0
                total_fuel = 0
                total_gas = 0
                tia_delta = -10  # from trade JSON
                pia_delta = -6   # from trade JSON

                # Create subblock
                i3_subblock = I3SubBlock(
                    pentablock_id=block_model.id,  # link to DB block
                    mc_used=total_mccc,
                    fuel_used=total_fuel,
                    gas_used=total_gas,
                    meta={
                        "interaction_type": "trade",
                        "user_id": current_user.id,
                        "PIA": -6,
                        "TIA": -10,
                        "timestamp": datetime.utcnow().isoformat(),
                        "emoji": '💱',
                        "source": "trade",
                        "offer_id": offer.id,
                        "amount_from": float(amount_from_dec),
                        "amount_to": float(amount_to_dec),
                        "resource_from": offer.resource_from,
                        "resource_to": offer.resource_to
                    }
                )

                # Append to iThree blockchain in memory
                if hasattr(current_app.blockchain, "add_subblock"):
                    current_app.blockchain.add_subblock(i3_subblock)
                    app.logger.info(
                        f"✅ Trade subblock added to iThree blockchain: "
                        f"PentablockID={block_model.id}, PIA={pia_delta}, TIA={tia_delta}"
                    )
                else:
                    # fallback: persist to DB only
                    db.session.add(i3_subblock)
                    app.logger.warning(
                        "⚠️ Fallback: Trade subblock saved to DB only, blockchain method missing."
                    )

            except Exception as e:
                app.logger.exception(f"Failed to feed trade into iThree blockchain: {e}")


            flash(f'Successfully accepted trade offer from {offer.user_from.username}, -5 PIAs & -3 TIAs!', 'success')
            return redirect(url_for('trading_market'))

        elif action == 'cancel_offer':
            offer_id = request.form.get('offer_id')
            offer = TradeOffer.query.get(offer_id)
            if not offer or offer.user_from_id != current_user.id or offer.status != 'open':
                flash('Invalid or already processed offer.', 'error')
                return redirect(url_for('trading_market'))

            offer.status = 'cancelled'
            db.session.commit()
            flash('Trade offer cancelled.', 'info')
            return redirect(url_for('trading_market'))

    # GET request
    return render_template('trading_market.html',
                           title=title,
                           current_user=current_user,
                           open_offers=open_offers,
                           own_offers=own_offers,
                           trade_history=trade_history,
                           resource_emoji=resource_emoji)

@app.template_filter('resource_emoji')
def resource_emoji(resource):
    emojis = {
        'mccc': '🤑',
        'fuel': '⛽',
        'gas': '🛢️',
        'money': '💶',
        'pinteraction': '💥⚡',
        'tinteraction': '💥📼',
    }
    return emojis.get(resource.lower(), '')

@app.route("/live-session/sia", methods=["POST"])
@login_required
def live_session_sia():
    # Find the active live session for the current user or global active session
    session = LiveSession.query.filter_by(is_active=True).filter(
        LiveSession.host_id == current_user.id  # for example, user is host
        # OR add your own logic to select a session if needed
    ).order_by(LiveSession.start_time.desc()).first()

    if not session:
        flash("No active live session found.", "warning")
        return redirect(url_for("live_session"))

    action = request.form.get("action")
    if not action:
        flash("No interaction action provided.", "warning")
        return redirect(url_for("live_session"))

    # Throttle: max 5 actions per minute per user per session
    one_min_ago = datetime.utcnow() - timedelta(minutes=1)
    recent_count = StreamInteraction.query.filter(
        StreamInteraction.session_id == session.id,
        StreamInteraction.user_id == current_user.id,
        StreamInteraction.timestamp > one_min_ago
    ).count()

    if recent_count >= 5:
        flash("Too many interactions. Please wait a moment.", "warning")
        return redirect(url_for("live_session"))

    # Save interaction
    sia = StreamInteraction(
        session_id=session.id,
        user_id=current_user.id,
        action=action
    )
    db.session.add(sia)
    db.session.commit()

    flash("Thanks for your interaction!", "success")
    return redirect(url_for("live_session"))


@app.route("/live-session/")
@login_required
def live_session():
    now = datetime.utcnow()

    # Currently live sessions (active and started)
    live_sessions = LiveSession.query.filter(
        LiveSession.is_active == True,
        LiveSession.start_time <= now
    ).order_by(LiveSession.start_time.asc()).all()

    # Upcoming sessions (active but start time in the future)
    upcoming_sessions = LiveSession.query.filter(
        LiveSession.is_active == True,
        LiveSession.start_time > now
    ).order_by(LiveSession.start_time.asc()).all()

    title = "MusicChain - 🎥🟢 Live-Session 🟢🎥"

    return render_template(
        "live_session.html",
        live_sessions=live_sessions,
        upcoming_sessions=upcoming_sessions,
        title=title
    )

@app.route("/api/werbespot", methods=["POST"])
@login_required
def api_werbespot():
    # Find active live session for the current user (host)
    session = LiveSession.query.filter_by(
        is_active=True,
        host_id=current_user.id
    ).order_by(LiveSession.start_time.desc()).first()

    if not session:
        return jsonify({"error": "No active live session found"}), 404

    data = request.get_json()
    message = data.get("message", "").strip()

    if not message:
        return jsonify({"error": "No message provided"}), 400

    # Cost to send Werbespot: e.g. 10 MCCC tokens
    cost = 10

    if current_user.mccc_balance < cost:
        return jsonify({"error": "Insufficient balance"}), 400

    # Deduct tokens
    current_user.mccc_balance -= cost
    db.session.commit()

    # TODO: Broadcast announcement via websocket or other mechanism here

    return jsonify({"success": True, "message": message})

# Optional: global 404 error for other unknown routes
@app.errorhandler(404)
def page_not_found(e):
    if request.accept_mimetypes['application/json'] >= request.accept_mimetypes['text/html']:
        return jsonify({"error": "Oops! That page does not exist!"}), 404
    return render_template('404.html'), 404

@app.template_filter('datetimeformat')
def datetimeformat(value):
    return datetime.fromtimestamp(value).strftime('%Y-%m-%d %H:%M:%S')

@app.after_request
def update_last_seen(response):
    if current_user.is_authenticated:
        try:
            db.session.query(User).filter_by(id=current_user.id).update({
                'last_seen': datetime.utcnow(),
                'updated_at': datetime.utcnow()
            })
            db.session.flush()  # NOT commit
        except Exception as e:
            db.session.rollback()
            print("Deadlock in after_request:", e)
    return response

#@app.errorhandler(TemplateNotFound)
#@app.errorhandler(UndefinedError)
#def handle_template_errors(error):
#    return render_template('404.html'), 404

@app.route('/debug/chain')
def view_chain():
    return jsonify([block.to_dict() for block in blockchain.chain])

@app.route('/debug/db/transactions')
def view_transactions():
    from your_model_module import TransactionModel
    txs = TransactionModel.query.order_by(TransactionModel.timestamp.desc()).limit(100).all()
    return jsonify([tx.to_dict() for tx in txs])

def compute_hash(self):
    tx_data = {
        "from_user": self.from_user,
        "to_user": self.to_user,
        "track_id": self.track_id,
        "amount": self.amount,
        "tx_type": self.tx_type,
        "user_id": self.user_id,
        "data": self.data,
        "timestamp": self.timestamp.isoformat() if isinstance(self.timestamp, datetime) else self.timestamp
    }
    tx_string = json.dumps(tx_data, sort_keys=True)
    return hashlib.sha256(tx_string.encode()).hexdigest()

def create_block(db_session, transactions):
    last_block = db_session.query(BlockModel).order_by(BlockModel.index.desc()).first()
    index = (last_block.index + 1) if last_block else 0
    previous_hash = last_block.hash if last_block else "0"

    txs_data = [tx.__dict__ for tx in transactions]
    block_hash, timestamp = compute_hash(index, txs_data, previous_hash)

    block = BlockModel(
        index=index,
        previous_hash=previous_hash,
        hash=block_hash,
        nonce=0,
        timestamp=timestamp,
        transactions_json=json.dumps(txs_data),
    )
    db_session.add(block)
    db_session.commit()

    # Reload block with eager-loaded relationships
    block = db_session.query(BlockModel).options(joinedload(BlockModel.transactions_rel)).get(block.id)

    return block

@app.template_filter('from_json')
def from_json_filter(s):
    try:
        return json.loads(s)
    except Exception:
        return {}

from flask import render_template
from flask_login import login_required, current_user
from sqlalchemy.orm import joinedload
import json

from flask import render_template
from flask_login import login_required
from sqlalchemy.orm import joinedload
from datetime import datetime
import json
from dateutil.parser import parse as parse_dt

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

@app.route('/I3lockchain')
@login_required
def I3lockchain_view():
    title = "MusicChain - 🧱📎 I3lockchain 📎🧱"

    # ----- Step 0: Consolidate hidden I3SubBlocks into ITCSubBlocks -----
    hidden_subblocks = (
        I3SubBlock.query
        .outerjoin(ITCSubBlock, ITCSubBlock.pentablock_id == I3SubBlock.id)
        .filter(ITCSubBlock.id.is_(None))
        .order_by(I3SubBlock.id.asc())
        .all()
    )
    hidden_subblock_ids = [s.id for s in hidden_subblocks]
    if hidden_subblock_ids:
        consolidate_min_hidden_subblocks(hidden_subblock_ids)

    # ----- Step 1: Fetch all blocks -----
    with db.session.no_autoflush:
        blocks = BlockModel.query.options(joinedload(BlockModel.transactions_rel))\
                                 .order_by(BlockModel.index.asc()).all()
        itc_subblocks = ITCSubBlock.query.order_by(ITCSubBlock.created_at.asc()).all()
        i3_blocks = I3Block.query.order_by(I3Block.created_at.asc()).all()
        main_i3_blocks = I3MainBlock.query.order_by(I3MainBlock.created_at.asc()).all()

    # ----- Step 1b: Determine which ITCSubBlocks are not yet part of an I3Block -----
    used_ids = set()
    for b in i3_blocks:
        subblock_ids = normalize_subblock_ids(getattr(b, "subblock_ids", []))
        if isinstance(subblock_ids, str):
            try:
                subblock_ids = json.loads(subblock_ids)
            except Exception:
                subblock_ids = []
        if not isinstance(subblock_ids, list):
            subblock_ids = []
        used_ids.update(int(x) for x in subblock_ids if str(x).isdigit())

    # Pending subblocks are those not yet in any I3Block
    pending_subblocks = [sb for sb in itc_subblocks if sb.id not in used_ids]

    # ----- Step 2: Helper functions -----
    def safe_timestamp(ts):
        if isinstance(ts, datetime):
            return ts
        try:
            return parse_dt(ts)
        except Exception:
            return datetime.utcnow()

    def wrap_block(b, block_type="standard", txs=None, extra=None):
        d = {
            "index": getattr(b, "index", getattr(b, "block_index", getattr(b, "main_index", getattr(b, "id", "-")))),
            "block_type": block_type,
            "hash": getattr(b, "hash", f"{block_type}_{getattr(b, 'id', '-')}" ),
            "timestamp": getattr(b, "timestamp", getattr(b, "created_at", datetime.utcnow())),
            "nonce": getattr(b, "nonce", "-"),
            "previous_hash": getattr(b, "previous_hash", "-"),
            "transactions_rel": txs or getattr(b, "transactions_rel", [])
        }
        d.update(extra or {})
        d.setdefault("subblocks", [])
        d.setdefault("source_i3_block_ids", [])
        return d

    unified_blocks = []

    # ----- Step 3: Wrap regular BlockModel blocks -----
    for b in blocks:
        unified_blocks.append(wrap_block(b, block_type=b.block_type))

    # ----- Step 4: Wrap ITCSubBlocks -----
    for sb in itc_subblocks:
        try:
            meta_dict = sb.meta if isinstance(sb.meta, dict) else json.loads(sb.meta)
        except Exception:
            meta_dict = {}
        txs = [{
            "tx_type": "i3-subblock",
            "from_user": meta_dict.get("user_id", "system"),
            "to_user": "i3-chain",
            "amount": float(sb.mc_used or 0),
            "data": meta_dict
        }]
        unified_blocks.append(wrap_block(sb, block_type="itc-subblock", txs=txs))

    # ----- Step 4b: Render the single I3Block that wraps the 30 ITCSubBlocks -----
    i3_block = I3Block.query.order_by(I3Block.created_at.asc()).first()
    if i3_block:
        # Normalize subblock_ids
        subblock_ids = i3_block.subblock_ids
        if isinstance(subblock_ids, str):
            try:
                subblock_ids = json.loads(subblock_ids)
            except Exception:
                subblock_ids = []
        if not isinstance(subblock_ids, list):
            subblock_ids = []

        # Fetch ITCSubBlocks belonging to this I3Block
        subblocks = ITCSubBlock.query.filter(ITCSubBlock.id.in_(subblock_ids)).all()
        subblocks_data = [{
            "id": sb.id,
            "mc_used": float(sb.mc_used or 0),
            "fuel_used": float(sb.fuel_used or 0),
            "gas_used": float(sb.gas_used or 0)
        } for sb in subblocks]

        # Wrap the I3Block
        i3_block_data = wrap_block(
            i3_block,
            block_type="i3-block",
            extra={
                "mc_used": sum(sb.mc_used for sb in subblocks),
                "fuel_used": sum(sb.fuel_used for sb in subblocks),
                "gas_used": sum(sb.gas_used for sb in subblocks),
                "subblocks": subblocks_data
            }
        )

        # Add this I3Block after the 30 ITCSubBlocks in the unified_blocks list
        unified_blocks.append(i3_block_data)

    # Refresh i3_blocks after creation
    i3_blocks = I3Block.query.order_by(I3Block.created_at.asc()).all()

    # ----- Step 5: Query I3Blocks directly -----
    for b in i3_blocks:
        ts = getattr(b, "created_at", None) or getattr(b, "timestamp", None) or datetime.utcnow()
        
        # Normalize subblock_ids and fetch corresponding ITCSubBlocks
        subblock_ids = getattr(b, "subblock_ids", [])
        if isinstance(subblock_ids, str):
            try:
                subblock_ids = json.loads(subblock_ids)
            except Exception:
                subblock_ids = []
        if not isinstance(subblock_ids, list):
            subblock_ids = []

        subblocks = ITCSubBlock.query.filter(ITCSubBlock.id.in_(subblock_ids)).all()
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

        unified_blocks.append(
            wrap_block(
                b, 
                block_type="i3-block", 
                extra=extra
            )
        )

    # ----- Step 6: Wrap I3MainBlocks -----
    for b in main_i3_blocks:
        try:
            i3_block_ids = [int(x) for x in b.i3_block_ids] if b.i3_block_ids else []
        except Exception:
            i3_block_ids = []
        extra = {
            "mc_used": float(b.mc_used or 0),
            "fuel_used": float(b.fuel_used or 0),
            "gas_used": float(b.gas_used or 0),
            "source_i3_block_ids": i3_block_ids
        }
        unified_blocks.append(wrap_block(b, block_type="i3-main-block", extra=extra))

    # ----- Step 7: Sort all blocks by timestamp ascending -----
    def safe_timestamp(ts):
        if isinstance(ts, datetime):
            return ts
        try:
            return parse_dt(ts)
        except Exception:
            return datetime.utcnow()

    # Ensure every block has a timestamp for sorting
    for b in unified_blocks:
        if "timestamp" not in b or not b["timestamp"]:
            b["timestamp"] = getattr(b, "created_at", datetime.utcnow())

    # Sort in ascending order
    unified_blocks.sort(key=lambda b: safe_timestamp(b["timestamp"]))

    # ----- Step 8: Identify genesis blocks -----
    genesis_block = next((b for b in unified_blocks if b["index"] == 0), None)
    genesis_pentablock = next((b for b in unified_blocks if b["index"] == 1), None)
    genesis_itcblock = next((b for b in unified_blocks if b["index"] == 2), None)

    
    # Keep *all* I3Blocks / ITCSubBlocks / I3MainBlocks even if their id/index is 1,2,3
    remaining_blocks = [
        b for b in unified_blocks
        if not (
            (genesis_block and b["hash"] == genesis_block["hash"]) or
            (genesis_pentablock and b["hash"] == genesis_pentablock["hash"]) or
            (genesis_itcblock and b["hash"] == genesis_itcblock["hash"])
        )
    ]

    musicchain = MusicChain.query.get(1)

    musicchain_balance_itc = musicchain.musicchain_balance_itc if musicchain else 0

    # Fetch total ITCs from I3MainBlocks
    total_itcs = db.session.query(func.coalesce(func.sum(I3MainBlock.itc_minted), 0)).scalar()
    total_itcs = Decimal(total_itcs) if total_itcs else Decimal("0.0")

    # If you want to shorten it like "31 + ..."
    total_itcs_display = f"{int(total_itcs + 31)} ITC [With 31-GenesisITC's]" if total_itcs > 31 else str(total_itcs)

    # ----- Step 9: Render -----
    return render_template(
        "I3lockchain_view.html",
        title=title,
        genesis_block=genesis_block,
        genesis_pentablock=genesis_pentablock,
        genesis_itcblock=genesis_itcblock,
        unified_blocks=remaining_blocks,
        musicchain_balance_itc=musicchain_balance_itc,
        total_itcs=total_itcs,
        total_itcs_display=total_itcs_display,

    )



@app.route('/debug/pentapool')
def view_pentapool():
    from flask import jsonify
    return jsonify({
        k: [tx.to_dict() for tx in v]
        for k, v in blockchain.pentapool.items()
    })

@app.route("/add-transaction", methods=["POST"])
@login_required
def add_transaction():
    data = request.get_json()
    required_fields = ["to_user", "track_id", "amount", "type"]
    missing = [f for f in required_fields if f not in data]
    if missing:
        return jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400

    blockchain = current_app.blockchain
    tx = BlockchainTransaction(
        from_user=current_user.id,
        to_user=data["to_user"],
        track_id=data["track_id"],
        amount=data["amount"],
        tx_type=data["type"]
    )
    blockchain.add_transaction(tx)

    return jsonify({"message": "Transaction added", "tx_id": tx.tx_id}), 200


@app.route('/mine', methods=['POST'])
@login_required
def mine_block():
    blockchain = current_app.blockchain
    if not hasattr(blockchain, "pentapool"):
        return jsonify({"error": "Pentapool not initialized in blockchain."}), 500

    valid_blocks = {k: v for k, v in blockchain.pentapool.items() if v}
    if not valid_blocks:
        return jsonify({"message": "No activity found in any category."}), 400

    from pentablock_module import Pentablock  # Replace with actual import
    pentablock = Pentablock(
        listenings=valid_blocks.get("listenings", []),
        interactions=valid_blocks.get("interactions", []),
        generations=valid_blocks.get("generations", []),
        traded=valid_blocks.get("trades", []),
        shop=valid_blocks.get("shop", [])
    )

    pentablock.build_itcs()
    user_counts = pentablock.calculate_user_contributions()
    pentablock.distribute_itcs(user_counts)

    last_block = blockchain.get_last_block()
    new_block = blockchain.create_block_from_pentablock(
        pentablock=pentablock,
        index=last_block.index + 1,
        previous_hash=last_block.compute_hash(),
        miner_id=current_user.id
    )

    blockchain.reward_miner(current_user.id)

    for category in valid_blocks:
        blockchain.reset_pentapool_category(category)

    return jsonify({
        'message': 'New pentablock mined successfully!',
        'block': new_block.to_dict()
    }), 200


@app.route('/mine/txchain', methods=['POST'])
def mine_txchain():
    from mining import mine_tx_block_from_pentapool  # Ensure correct import
    block_data, status = mine_tx_block_from_pentapool()
    return jsonify({'status': status, 'block': block_data}), 200 if block_data else 500

@app.route("/pentapool/status")
@login_required
def pentapool_status():
    activity = get_pentapool_activity_status()
    return render_template("pentapool_status.html", activity=activity)

from sqlalchemy.orm import joinedload
from sqlalchemy.orm import selectinload

@app.route("/blockchain_overview")
@login_required
def blockchain_overview():
    if not current_user.is_admin:
        flash("You are not authorized to view this page.", "danger")
        return redirect(url_for("index"))

    # Trigger creation if itc_genesis_block doesn't exist
    if not BlockModel.query.filter_by(block_type='itc_genesis').first():
        blockchain.create_genesis_itcblock(db.session)

    # Optional: re-load full chain including ITC blocks
    blockchain.load_chain_from_db()

    pentapool_progress = get_pentapool_activity_progress() or {}
    activity = get_pentapool_activity_status() or {}
    blocks = db.session.query(BlockModel).options(selectinload(BlockModel.transactions_rel)).order_by(BlockModel.index.asc()).all()

    return render_template(
        "blockchain_overview.html",
        chain_length=len(blockchain.chain),
        total_itc=blockchain.get_total_itc_generated(),
        pentapool_progress=pentapool_progress,
        activity=activity,
        title="🧱 Blockchain-Overview 🧱",
        blocks=blocks,
    )

@app.route("/mine/pentablock", methods=["GET", "POST"])
@login_required
def manual_mine_pentablock():
    user = current_user

    if not (getattr(user, "admin", False) or getattr(user, "is_admin", False)):
        flash("❌ Unauthorized access. Admins only.", "danger")
        return redirect(url_for("index"))

    miner_address = getattr(user, "wallet_address", None) or "0"

    # ✅ Pass the correct miner address
    mined_block, mined_details = create_and_mine_pentablock()

    if mined_block:
        blockchain.print_blockchain_summary()
        flash(f"✅ Pentablock mined! Block #{mined_block.index} with {len(mined_block.transactions)} txs.", "success")
    else:
        flash("⚠️ Not enough activity in pentapool to mine.", "warning")

    return redirect(url_for("blockchain_overview"))

@app.route("/sync-nodes")
@login_required
def sync_nodes():
    if not current_user.is_admin:
        flash("Only admins can sync nodes!", "danger")
        return redirect(url_for("blockchain_overview"))

    # Call your blockchain's consensus sync function
    consensus_result = blockchain.resolve_conflicts()  # assuming this exists

    if consensus_result:
        flash("✅ Consensus updated from network!", "success")
    else:
        flash("ℹ️ This node is authoritative. No changes made.", "info")

    return redirect(url_for("blockchain_overview"))

@app.route("/pentapool-status")
def show_pentapool_status():
    status = blockchain.get_pentapool_status()
    return jsonify(status)

@app.route('/pentapool', methods=['GET'])
def get_pentapool():
    return jsonify({
        k: [tx.to_dict() for tx in v] for k, v in current_app.blockchain.pentapool.items()
    }), 200

@app.route('/smart_contracts', methods=['GET'])
def get_smart_contracts():
    return jsonify(current_app.blockchain.smart_contracts), 200

@app.route('/chain', methods=['GET'])
def full_chain():
    chain_data = [block.to_dict() for block in current_app.blockchain.chain]
    return jsonify({'chain': chain_data, 'length': len(chain_data)}), 200

@app.route('/nodes/resolve', methods=['GET'])
def consensus():
    replaced = current_app.blockchain.resolve_conflicts()
    message = 'Our chain was replaced.' if replaced else 'Our chain is authoritative.'
    return jsonify({'message': message, 'chain': [b.to_dict() for b in current_app.blockchain.chain]}), 200

@app.route('/contracts/deploy', methods=['POST'])
def deploy_contract():
    contract_code = request.json.get('code')
    contract_id = str(uuid4())
    current_app.blockchain.smart_contracts[contract_id] = contract_code
    return jsonify({'message': 'Contract deployed', 'contract_id': contract_id}), 201

@app.route('/contracts/execute/<contract_id>', methods=['POST'])
def execute_contract(contract_id):
    contract = current_app.blockchain.smart_contracts.get(contract_id)
    if not contract:
        return jsonify({'error': 'Contract not found'}), 404

    context = request.json.get('context', {})
    result = current_app.blockchain.execute_contract(contract, context)
    return jsonify({'result': result}), 200

@app.route('/musicchainiThree')
@login_required
def musicchainiThree():
    user = current_user
    musicchain = MusicChain.query.get(1)

    musicchain_balance_itc = musicchain.musicchain_balance_itc if musicchain else 0
    musicchain_balance_mccc = musicchain.musicchain_balance_mccc if musicchain else 0
    musicchain_balance_fuel = musicchain.musicchain_balance_fuel if musicchain else 0
    musicchain_balance_gas = musicchain.musicchain_balance_gas if musicchain else 0

    return render_template(
        "musicchainiThree.html",
        title="MusicChain - Total Resources",
        user=user,
        musicchain_balance_itc=musicchain_balance_itc,
        musicchain_balance_mccc=musicchain_balance_mccc,
        musicchain_balance_fuel=musicchain_balance_fuel,
        musicchain_balance_gas=musicchain_balance_gas
    )

    # TIER REQUIREMENTS
TIER_REQUIREMENTS = {
    "Iron": [
        {"uploads": 0, "interactions": 0, "mccc": 0, "fuel": 0, "gas": 0, "money": 0}
    ],
    "Bronze": [
        {"uploads": 3, "interactions": 301, "mccc": 0.0, "fuel": 1, "gas": 1, "money": 0},
        {"uploads": 5, "interactions": 103, "mccc": 0.0, "fuel": 0, "gas": 0, "money": 0},
        {"uploads": 0, "interactions": 413, "mccc": 0.0, "fuel": 0, "gas": 0, "money": 0}
    ],
    "Silver": [
        {"uploads": 7, "interactions": 800, "mccc": 2.03, "fuel": 2, "gas": 2, "money": 0},
        {"uploads": 9, "interactions": 600, "mccc": 2.03, "fuel": 2, "gas": 2, "money": 0},
        {"uploads": 0, "interactions": 913, "mccc": 2.03, "fuel": 2, "gas": 2, "money": 0}
    ],
    "Gold": [
        {"uploads": 15, "interactions": 1800, "mccc": 5.13, "fuel": 3, "gas": 3, "money": 0},
        {"uploads": 18, "interactions": 1500, "mccc": 5.13, "fuel": 3, "gas": 3, "money": 0},
        {"uploads": 0, "interactions": 2013, "mccc": 5.13, "fuel": 3, "gas": 3, "money": 0}
    ],
    "Platinum": [
        {"uploads": 31, "interactions": 3700, "mccc": 8.31, "fuel": 5, "gas": 5, "money": 5},
        {"uploads": 35, "interactions": 3300, "mccc": 8.31, "fuel": 5, "gas": 5, "money": 5},
        {"uploads": 0, "interactions": 4031, "mccc": 8.31, "fuel": 5, "gas": 5, "money": 5}
    ],
    "Emerald": [
        {"uploads": 66, "interactions": 7800, "mccc": 13.00, "fuel": 8, "gas": 8, "money": 7},
        {"uploads": 71, "interactions": 7300, "mccc": 13.00, "fuel": 8, "gas": 8, "money": 7},
        {"uploads": 0, "interactions": 8113, "mccc": 13.00, "fuel": 8, "gas": 8, "money": 7}
    ],
    "Diamond": [
        {"uploads": 103, "interactions": 16000, "mccc": 19.31, "fuel": 11, "gas": 11, "money": 10},
        {"uploads": 109, "interactions": 15300, "mccc": 19.31, "fuel": 11, "gas": 11, "money": 10},
        {"uploads": 0, "interactions": 16431, "mccc": 19.31, "fuel": 11, "gas": 11, "money": 10}
    ],
    "Saphir": [
        {"uploads": 152, "interactions": 33100, "mccc": 26.13, "fuel": 13, "gas": 13, "money": 13},
        {"uploads": 159, "interactions": 32400, "mccc": 26.13, "fuel": 13, "gas": 13, "money": 13},
        {"uploads": 0, "interactions": 33531, "mccc": 26.13, "fuel": 13, "gas": 13, "money": 13}
    ]
}

# Example tier upload limits
UPLOAD_LIMITS = {
    "iron": 5,
    "bronze": 9,
    "silver": 18,
    "gold": 35,
    "platin": 71,
    "emerald": 109,
    "Diamond": 159,
    "Saphir": 231,
}

TIER_UPLOAD_RULES = {
    "Iron": {"fuel_cost": 0.50, "gas_gain": 2.25, "pinteraction_balance": -3, "tinteraction_balance": -3},
    "Bronze": {"fuel_cost": 0.75, "gas_gain": 3.375, "pinteraction_balance": -4, "tinteraction_balance": -4},
    "Silver": {"fuel_cost": 1.05, "gas_gain": 4.725, "pinteraction_balance": -5, "tinteraction_balance": -5},
    "Gold": {"fuel_cost": 1.40, "gas_gain": 6.30, "pinteraction_balance": -6, "tinteraction_balance": -6},
    "Platinum": {"fuel_cost": 1.80, "gas_gain": 8.10, "pinteraction_balance": -7, "tinteraction_balance": -7},
    "Emerald": {"fuel_cost": 2.25, "gas_gain": 10.125, "pinteraction_balance": -8, "tinteraction_balance": -8},
    "Diamond": {"fuel_cost": 2.75, "gas_gain": 12.375, "pinteraction_balance": -9, "tinteraction_balance": -9},
    "Saphir": {"fuel_cost": 3.30, "gas_gain": 14.85, "pinteraction_balance": -10, "tinteraction_balance": -10}
}

# ORDER OF TIERS
TIER_ORDER = ["Iron", "Bronze", "Silver", "Gold", "Platinum", "Emerald", "Diamond", "Saphir"]

TIER_ICONS = {
    "Iron": "🛠️",
    "Bronze": "🥉",
    "Silver": "🥈",
    "Gold": "🥇",
    "Platinum": "🔹",
    "Emerald": "💚",
    "Diamond": "💎",
    "Saphir": "♦️"
}

def update_user_tier(user):
    current_index = TIER_ORDER.index(user.badge)
    if current_index + 1 < len(TIER_ORDER):
        user.badge = TIER_ORDER[current_index + 1]

def attempt_membership_upgrade(user):
    current_tier_index = TIER_ORDER.index(user.badge)
    if current_tier_index + 1 >= len(TIER_ORDER):
        return "You already have the highest tier."

    next_tier = TIER_ORDER[current_tier_index + 1]

    if next_tier not in TIER_REQUIREMENTS:
        return f"Tier requirements for {next_tier} not defined."

    for path in TIER_REQUIREMENTS[next_tier]:
        meets_conditions = (
            user.total_uploads >= path["uploads"] and
            user.total_sent_interactions >= path["interactions"] and
            user.mccc_delivered >= path["mccc"] and
            user.fuel_delivered >= path["fuel"] and
            user.gas_delivered >= path["gas"] and
            user.money_delivered >= path["money"]
        )
        if meets_conditions:
            if (
                user.mccc_balance >= path["mccc"] and
                user.fuel_balance >= path["fuel"] and
                user.gas_balance >= path["gas"] and
                user.money_balance >= path["money"]
            ):
                # Deduct and deliver
                user.mccc_balance -= path["mccc"]
                user.fuel_balance -= path["fuel"]
                user.gas_balance -= path["gas"]
                user.money_balance -= path["money"]

                deliver_resources(user, path["mccc"], path["fuel"], path["gas"], path["money"])
                update_user_tier(user)
                db.session.commit()
                return f"🎉 Upgrade successful! You are now in the {user.badge} Membership."
            else:
                return f"Not enough MusicChain resources (MCCC, Fuel, Gas or Money) to upgrade to {next_tier}."

    return f"You haven't yet met the requirements to upgrade to {next_tier}."

def deliver_resources(user, mccc, fuel, gas, money):
    user.mccc_delivered = (user.mccc_delivered or 0) + mccc
    user.fuel_delivered = (user.fuel_delivered or 0) + fuel
    user.gas_delivered = (user.gas_delivered or 0) + gas
    user.money_delivered = (user.money_delivered or 0) + money
    db.session.commit()

def get_remaining_uploads(user):
    badge = user.badge.lower() if user.badge else 'iron'
    max_uploads = UPLOAD_LIMITS.get(badge, 5)
    current_uploads = len(list(user.tracks))
    return max_uploads - current_uploads


print(db.metadata.tables.keys())
def start_effectificienty_scheduler(app, interval_seconds=86400):
    """
    Starts a background thread to run record_daily_effectificienty periodically.
    """
    def run_scheduler():
        with app.app_context():
            while True:
                now = datetime.utcnow()

                try:
                    UserEffectificienty.record_daily_effectificienty()

                except Exception as e:
                    logging.error(f"[Scheduler Error] {e}")
                time.sleep(interval_seconds)

    thread = threading.Thread(target=run_scheduler, daemon=True)
    thread.start()

def create_notification(user_id, track_id, notif_type, message, message2=None):
    notification = Notification(
        user_id=user_id,
        track_id=track_id,
        notif_type=notif_type,
        message=message
    )
    if message2:
        notification.message2 = message2  # or set as JSON in `.data`
    db.session.add(notification)
    db.session.commit()
    return notification

@app.route("/claim/genesis", methods=["POST"])
@login_required
def claim_genesis_itc():
    success, message = blockchain.claim_itc_genesis_reward(current_user)
    if success:
        flash(message, "success")
    else:
        flash(message, "error")
    return redirect(url_for("cash"))

@app.route("/iThree")
@login_required
def iThree():
    title = "iThree"

    return render_template("iThree.html", title=title)

import click
from flask import current_app
from flask.cli import with_appcontext

from datetime import datetime

def generate_block_hash(data):
    base_string = json.dumps(data, sort_keys=True) + str(time.time())
    return hashlib.sha256(base_string.encode()).hexdigest()

def update_track_chain_for_day(session, day):
    """Creates TrackChain entries for each track for the given day."""
    start = datetime.combine(day, datetime.min.time())
    end = start + timedelta(days=1)

    tracks = session.query(Track).all()
    for track in tracks:
        chain = TrackChain(
            track_id=track.id,
            data=day,
            reason="Daily update",
            mccc=track.mccc or 0.0,
            fuel=track.fuel or 0.0,
            gas=track.gas or 0.0,
            mccc_creator=track.mccc or 0.0,
            fuel_creator=track.fuel or 0.0,
            gas_creator=track.gas or 0.0,
            listenings=track.listenings,
            playtime=track.playtime,
            likes=track.like_count,
            boosts=track.repost_count,
            track_follows=track.track_followers_count,
            downloads=track.downloads_count,
            comments=track.comment_count,
            track_metadata_snapshot=track.to_dict() if hasattr(track, 'to_dict') else {},
        )
        session.add(chain)

    session.commit()
    print("✅ TrackChain entries updated successfully.")

@click.command("build-track-block")
@with_appcontext
def build_track_block():
    latest_block = TrackBlock.query.order_by(TrackBlock.end_date.desc()).first()
    if not latest_block:
        print("❌ No genesis block found. Run `flask build-genesis-block` first.")
        return

    start = latest_block.end_date
    end = start + timedelta(days=13)
    now = datetime.utcnow()

    if end > now:
        print("⏳ Too early to create a new block.")
        return

    top_tracks = get_top_tracks_between(start, end)  # You must implement this

    new_block_data = {"note": f"Block from {start.date()} to {end.date()}"}
    new_block_hash = generate_block_hash(json.dumps(new_block_data), latest_block.block_hash)

    new_block = TrackBlock(
        is_genesis=False,
        start_date=start,
        end_date=end,
        timestamp=now,
        previous_hash=latest_block.block_hash,
        block_hash=new_block_hash,
        data=json.dumps(new_block_data),
        nonce=track.id,
    )
    db.session.add(new_block)
    db.session.flush()

    for track, metrics in top_tracks:
        subblock = TrackSubBlock(
            track_id=track.id,
            block_id=new_block.id,
            listenings=metrics['listenings'],
            comments=metrics['comments'],
            likes=metrics['likes'],
            boosts=metrics['boosts'],
            follows=metrics['follows'],
            downloads=metrics['downloads'],
            mccc_total=metrics['mccc'],
            fuel_total=metrics['fuel'],
            gas_total=metrics['gas'],
            roi_total=metrics['roi'],
            progression_json=json.dumps(metrics['progression']),
        )
        db.session.add(subblock)

    db.session.commit()
    print(f"✅ Block created: {start.date()} to {end.date()}")


@click.command("rebuild-blockchain")
@with_appcontext
def rebuild_blockchain():
    build_fresh_track_blockchain(db.session)
    db.session.expire_all()
    print("✅ Blockchain fully rebuilt.")


@click.command("generate-new-block")
@with_appcontext
def generate_new_block_cmd():
    block = TrackBlock.generate_new_block(db.session, days=13)
    print("✅ New block generated:", block)


def register_commands(app):
    app.cli.add_command(build_genesis_block)
    app.cli.add_command(build_track_block)
    app.cli.add_command(rebuild_blockchain)
    app.cli.add_command(generate_new_block_cmd)

MCCC_PER_SEC = {'listener': 0.0000003521316, 'creator': 0.00000000361, 'chain': 0.00000000301}
FUEL_PER_SEC = {'listener': -0.0000007, 'creator': 0.0000000045313, 'chain': 0.0000000274}
GAS_PER_SEC = {'listener': 0.0000003, 'creator': -0.0000000131, 'chain': 0.0000000381}

MCCC_PER_Like = {'listener': 0.00023, 'creator': 0.00016, 'chain': 0.0000466}
FUEL_PER_Like = {'listener': -0.00850, 'creator': 0.00620, 'chain': 0.0012}
GAS_PER_Like = {'listener': -0.00380, 'creator': 0.00220, 'chain': 0.0012}

MCCC_PER_Boost = {'listener': 0.00023, 'creator': 0.00016, 'chain': 0.000046}
FUEL_PER_Boost = {'listener': -0.00350, 'creator': 0.00120, 'chain': 0.0012}
GAS_PER_Boost = {'listener': -0.00380, 'creator': 0.00220, 'chain': 0.0012}

MCCC_PER_TrackFollow = {'listener': -0.02477, 'creator': 0.02516, 'chain': 0.000466}
FUEL_PER_TrackFollow = {'listener': -0.00350, 'creator': 0.00120, 'chain': 0.0012}
GAS_PER_TrackFollow = {'listener': 0.00120, 'creator': -0.00280, 'chain': 0.0012}

MCCC_PER_Download = {'listener': -0.33277, 'creator': 0.33316, 'chain': 0.076}
FUEL_PER_Download = {'listener': -0.00350, 'creator': 0.00120, 'chain': 0.0166}
GAS_PER_Download = {'listener': 0.00120, 'creator': -0.00280, 'chain': 0.0166}

MCCC_PER_Comment = {'listener': 0.00023, 'creator': 0.00016, 'chain': 0.000466}
FUEL_PER_Comment = {'listener': -0.00100, 'creator': 0.00370, 'chain': 0.0012}
GAS_PER_Comment = {'listener': -0.00130, 'creator': -0.00030, 'chain': 0.0012}

# List of resource types
resource_types = ['mccc', 'fuel', 'gas']
interaction_types = ['SEC', 'Like', 'Boost', 'TrackFollow', 'Download', 'Comment']
roles = ['listener', 'creator', 'chain']

# Hold all RESOURCE_PER_* dicts dynamically
RESOURCE_PER_SEC = {}
RESOURCE_PER_Like = {}
RESOURCE_PER_Boost = {}
RESOURCE_PER_TrackFollow = {}
RESOURCE_PER_Download = {}
RESOURCE_PER_Comment = {}


def get_stats(track):
    return {
        'sec': float(track.playtime or 0),
        'like': float(track.like_count or 0),
        'boost': float(track.repost_count or 0),
        'follow': float(track.track_followers_count or 0),
        'download': float(track.downloads_count or 0),
        'comment': float(track.comment_count or 0),
    }

# Assume MCCC_PER_SEC, FUEL_PER_SEC, GAS_PER_SEC etc are already defined

for interaction in interaction_types:
    agg_dict = {}
    for role in roles:
        agg_dict[role] = {}
        for resource in resource_types:
            # Compose the variable name like MCCC_PER_SEC, FUEL_PER_Like ...
            var_name = f"{resource.upper()}_PER_{interaction}"
            # Get the dict by name from globals() or locals()
            source_dict = globals().get(var_name)
            if not source_dict:
                raise ValueError(f"Dict {var_name} is missing")
            agg_dict[role][resource] = source_dict[role]
    # Assign to RESOURCE_PER_<interaction> global dict
    globals()[f"RESOURCE_PER_{interaction}"] = agg_dict

def replace_undefined(obj):
    if isinstance(obj, jinja2.Undefined):
        return None
    if isinstance(obj, dict):
        return {k: replace_undefined(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [replace_undefined(i) for i in obj]
    return obj

def calc_resources(value, rates_dict):
    return {k: value * v for k, v in rates_dict.items()}


@app.template_filter('divide_by_86400')
def divide_by_86400(data):
    try:
        return [round(float(x) / 86400, 4) for x in data]
    except Exception as e:
        return []
    
# --- Constants ---
MCCC_PER_SEC = {'listener': 0.0000003521316, 'creator': 0.00000000361, 'chain': 0.00000000301}
FUEL_PER_SEC = {'listener': -0.0000007, 'creator': 0.0000000045313, 'chain': 0.0000000274}
GAS_PER_SEC = {'listener': 0.0000003, 'creator': -0.0000000131, 'chain': 0.0000000381}

MCCC_PER_Like = {'listener': 0.00023, 'creator': 0.00016, 'chain': 0.0000466}
FUEL_PER_Like = {'listener': -0.00850, 'creator': 0.00620, 'chain': 0.0012}
GAS_PER_Like = {'listener': -0.00380, 'creator': 0.00220, 'chain': 0.0012}

MCCC_PER_Boost = {'listener': 0.00023, 'creator': 0.00016, 'chain': 0.000046}
FUEL_PER_Boost = {'listener': -0.00350, 'creator': 0.00120, 'chain': 0.0012}
GAS_PER_Boost = {'listener': -0.00380, 'creator': 0.00220, 'chain': 0.0012}

MCCC_PER_TrackFollow = {'listener': -0.02477, 'creator': 0.02516, 'chain': 0.000466}
FUEL_PER_TrackFollow = {'listener': -0.00350, 'creator': 0.00120, 'chain': 0.0012}
GAS_PER_TrackFollow = {'listener': 0.00120, 'creator': -0.00280, 'chain': 0.0012}

MCCC_PER_Download = {'listener': -0.33277, 'creator': 0.33316, 'chain': 0.076}
FUEL_PER_Download = {'listener': -0.00350, 'creator': 0.00120, 'chain': 0.0166}
GAS_PER_Download = {'listener': 0.00120, 'creator': -0.00280, 'chain': 0.0166}

MCCC_PER_Comment = {'listener': 0.00023, 'creator': 0.00016, 'chain': 0.000466}
FUEL_PER_Comment = {'listener': -0.00100, 'creator': 0.00370, 'chain': 0.0012}
GAS_PER_Comment = {'listener': -0.00130, 'creator': -0.00030, 'chain': 0.0012}

from datetime import date

target_date = date.today()

from sqlalchemy import desc, func
from flask import jsonify
from collections import defaultdict
from datetime import date, timedelta
from sqlalchemy import cast, Date, func

def get_chart_data():
    from datetime import date, timedelta
    from collections import defaultdict
    from sqlalchemy import cast, Date, func

    MCCC_PER_SEC = {'listener': 0.0000003521316, 'creator': 0.00000000361, 'chain': 0.00000000301}
    FUEL_PER_SEC = {'listener': -0.0000007, 'creator': 0.0000000045313, 'chain': 0.0000000274}
    GAS_PER_SEC = {'listener': 0.0000003, 'creator': -0.0000000131, 'chain': 0.0000000381}

    MCCC_PER_Like = {'listener': 0.00023, 'creator': 0.00016, 'chain': 0.0000466}
    FUEL_PER_Like = {'listener': -0.00850, 'creator': 0.00620, 'chain': 0.0012}
    GAS_PER_Like = {'listener': -0.00380, 'creator': 0.00220, 'chain': 0.0012}

    MCCC_PER_Boost = {'listener': 0.00023, 'creator': 0.00016, 'chain': 0.000046}
    FUEL_PER_Boost = {'listener': -0.00350, 'creator': 0.00120, 'chain': 0.0012}
    GAS_PER_Boost = {'listener': -0.00380, 'creator': 0.00220, 'chain': 0.0012}

    MCCC_PER_TrackFollow = {'listener': -0.02477, 'creator': 0.02516, 'chain': 0.000466}
    FUEL_PER_TrackFollow = {'listener': -0.00350, 'creator': 0.00120, 'chain': 0.0012}
    GAS_PER_TrackFollow = {'listener': 0.00120, 'creator': -0.00280, 'chain': 0.0012}

    MCCC_PER_Download = {'listener': -0.33277, 'creator': 0.33316, 'chain': 0.076}
    FUEL_PER_Download = {'listener': -0.00350, 'creator': 0.00120, 'chain': 0.0166}
    GAS_PER_Download = {'listener': 0.00120, 'creator': -0.00280, 'chain': 0.0166}

    MCCC_PER_Comment = {'listener': 0.00023, 'creator': 0.00016, 'chain': 0.000466}
    FUEL_PER_Comment = {'listener': -0.00100, 'creator': 0.00370, 'chain': 0.0012}
    GAS_PER_Comment = {'listener': -0.00130, 'creator': -0.00030, 'chain': 0.0012}

    NUM_DAYS = 39
    days = [date.today() - timedelta(days=i) for i in range(NUM_DAYS)]
    days.reverse()

    # Initialize chart JSONs
    global_chart_json = defaultdict(list)
    chain_chart_json = defaultdict(list)

    def append_group(base_key, data):
        for role in ['listener', 'creator', 'chain']:
            key = f"{base_key}_{role}"
            global_chart_json[key].append(data.get(role, 0))

    for d in days:
        d_str = d.strftime('%Y-%m-%d')
        global_chart_json['labels'].append(d_str)
        chain_chart_json['labels'].append(d_str)

        # Interaction counts
        listenings = db.session.query(func.count()).filter(cast(UserListening.timestamp, Date) == d).scalar() or 0
        likes = db.session.query(func.count()).filter(cast(TInteraction.timestamp, Date) == d, TInteraction.interaction_type == 'like').scalar() or 0
        boosts = db.session.query(func.count()).filter(cast(TInteraction.timestamp, Date) == d, TInteraction.interaction_type == 'boost').scalar() or 0
        follows = db.session.query(func.count()).filter(cast(TInteraction.timestamp, Date) == d, TInteraction.interaction_type == 'follow').scalar() or 0
        downloads = db.session.query(func.count()).filter(cast(TInteraction.timestamp, Date) == d, TInteraction.interaction_type == 'download').scalar() or 0
        comments = db.session.query(func.count()).filter(cast(TInteraction.timestamp, Date) == d, TInteraction.interaction_type == 'comment').scalar() or 0

        # Playtime
        playtime = db.session.query(func.sum(Track.playtime)).filter(cast(Track.uploaded_at, Date) == d).scalar() or 0

        # Store global values
        global_chart_json['listenings'].append(listenings)
        global_chart_json['likes'].append(likes)
        global_chart_json['boosts'].append(boosts)
        global_chart_json['track_follows'].append(follows)
        global_chart_json['downloads'].append(downloads)
        global_chart_json['comments'].append(comments)
        global_chart_json['playtime'].append(round(playtime, 6))

        # --- Calculate per-resource per-role ---
        mccc = sum_dicts([
            calc_resources(playtime, MCCC_PER_SEC),
            calc_resources(likes, MCCC_PER_Like),
            calc_resources(boosts, MCCC_PER_Boost),
            calc_resources(follows, MCCC_PER_TrackFollow),
            calc_resources(downloads, MCCC_PER_Download),
            calc_resources(comments, MCCC_PER_Comment)
        ])
        fuel = sum_dicts([
            calc_resources(playtime, FUEL_PER_SEC),
            calc_resources(likes, FUEL_PER_Like),
            calc_resources(boosts, FUEL_PER_Boost),
            calc_resources(follows, FUEL_PER_TrackFollow),
            calc_resources(downloads, FUEL_PER_Download),
            calc_resources(comments, FUEL_PER_Comment)
        ])
        gas = sum_dicts([
            calc_resources(playtime, GAS_PER_SEC),
            calc_resources(likes, GAS_PER_Like),
            calc_resources(boosts, GAS_PER_Boost),
            calc_resources(follows, GAS_PER_TrackFollow),
            calc_resources(downloads, GAS_PER_Download),
            calc_resources(comments, GAS_PER_Comment)
        ])

        mccc_total = round(sum(mccc.values()), 6)
        fuel_total = round(sum(fuel.values()), 6)
        gas_total = round(sum(gas.values()), 6)

        global_chart_json['mccc_all'].append(mccc_total)
        global_chart_json['fuel_all'].append(fuel_total)
        global_chart_json['gas_all'].append(gas_total)

        # Append per-role breakdowns to both charts
        for name, val in [('mccc', mccc), ('fuel', fuel), ('gas', gas)]:
            for role in ['listener', 'creator', 'chain']:
                global_chart_json[f"{name}_{role}"].append(round(val.get(role, 0), 6))
                chain_chart_json[f"{name}_{role}"].append(round(val.get(role, 0), 6))

        # Attraction Score
        attraction = 0.0000003 * likes + 0.0000005 * follows + 0.000000003 * boosts + 0.0000002 * comments + 0.0000007 * downloads + 0.0000001 * playtime + 0.0000001 * listenings
        global_chart_json['attraction_score'].append(round(attraction, 6))

        # ROI
        roi = round((mccc_total / fuel_total), 6) if fuel_total else 0
        global_chart_json['roi'].append(roi)
        chain_chart_json['roi_all'].append(roi)

    return dict(global_chart_json), dict(chain_chart_json)


def sum_dicts(dicts):
    """Helper to sum multiple role-value dicts into one"""
    result = defaultdict(float)
    for d in dicts:
        for k, v in d.items():
            result[k] += v
    return result

@app.route('/track-blockchain-data')
def track_blockchain_data():
    global_chart_json, chain_chart_json = get_chart_data()
    return jsonify({
        "global_chart_json": global_chart_json,
        "chain_chart_json": chain_chart_json
    })

def get_totals_for_track(track_id):
    result = (
        db.session.query(
            func.sum(TrackChain.mccc),
            func.sum(TrackChain.fuel),
            func.sum(TrackChain.gas)
        )
        .filter(TrackChain.track_id == track_id)
        .first()
    )
    return result or (0.0, 0.0, 0.0)

# --- Constants ---
MCCC_PER_SEC = {'listener': 0.0000003521316, 'creator': 0.00000000361, 'chain': 0.00000000301}
FUEL_PER_SEC = {'listener': -0.0000007, 'creator': 0.0000000045313, 'chain': 0.0000000274}
GAS_PER_SEC = {'listener': 0.0000003, 'creator': -0.0000000131, 'chain': 0.0000000381}

MCCC_PER_Like = {'listener': 0.00023, 'creator': 0.00016, 'chain': 0.0000466}
FUEL_PER_Like = {'listener': -0.00850, 'creator': 0.00620, 'chain': 0.0012}
GAS_PER_Like = {'listener': -0.00380, 'creator': 0.00220, 'chain': 0.0012}

MCCC_PER_Boost = {'listener': 0.00023, 'creator': 0.00016, 'chain': 0.000046}
FUEL_PER_Boost = {'listener': -0.00350, 'creator': 0.00120, 'chain': 0.0012}
GAS_PER_Boost = {'listener': -0.00380, 'creator': 0.00220, 'chain': 0.0012}

MCCC_PER_TrackFollow = {'listener': -0.02477, 'creator': 0.02516, 'chain': 0.000466}
FUEL_PER_TrackFollow = {'listener': -0.00350, 'creator': 0.00120, 'chain': 0.0012}
GAS_PER_TrackFollow = {'listener': 0.00120, 'creator': -0.00280, 'chain': 0.0012}

MCCC_PER_Download = {'listener': -0.33277, 'creator': 0.33316, 'chain': 0.076}
FUEL_PER_Download = {'listener': -0.00350, 'creator': 0.00120, 'chain': 0.0166}
GAS_PER_Download = {'listener': 0.00120, 'creator': -0.00280, 'chain': 0.0166}

MCCC_PER_Comment = {'listener': 0.00023, 'creator': 0.00016, 'chain': 0.000466}
FUEL_PER_Comment = {'listener': -0.00100, 'creator': 0.00370, 'chain': 0.0012}
GAS_PER_Comment = {'listener': -0.00130, 'creator': -0.00030, 'chain': 0.0012}

def get_totals_for_track(track_id):
    result = (
        db.session.query(
            func.coalesce(func.sum(TrackChain.mccc), 0.0),
            func.coalesce(func.sum(TrackChain.fuel), 0.0),
            func.coalesce(func.sum(TrackChain.gas), 0.0)
        )
        .filter(TrackChain.track_id == track_id)
        .first()
    )
    return result or (0.0, 0.0, 0.0)

with app.app_context():
    def insert_daily_trackchain_entries():
        try:
            today = datetime.utcnow().date()
            yesterday = today - timedelta(days=1)

            tracks = db.session.query(Track).all()

            for track in tracks:
                # Fetch daily stats
                stats = db.session.query(
                    func.count(UserListening.id),
                    func.coalesce(func.sum(UserListening.duration), 0),
                    func.count(func.nullif(TInteraction.liked, False)),
                    func.count(func.nullif(TInteraction.boosted, False)),
                    func.count(func.nullif(TInteraction.downloaded, False)),
                    func.count(func.nullif(TInteraction.commented, False)),
                    func.count(func.nullif(TInteraction.track_followed, False))
                ).outerjoin(TInteraction, TInteraction.track_id == track.id)\
                .filter(UserListening.track_id == track.id)\
                .filter(cast(UserListening.timestamp, Date) == yesterday)\
                .first()

                listenings, playtime, likes, boosts, downloads, comments, follows = stats or (0, 0, 0, 0, 0, 0, 0)

                # --- Calculate rewards ---
                def reward_sum(metric_dict):
                    return sum([
                        playtime * metric_dict['listener'],
                        likes * metric_dict['Like']['listener'],
                        boosts * metric_dict['Boost']['listener'],
                        follows * metric_dict['TrackFollow']['listener'],
                        downloads * metric_dict['Download']['listener'],
                        comments * metric_dict['Comment']['listener'],

                        playtime * metric_dict['creator'],
                        likes * metric_dict['Like']['creator'],
                        boosts * metric_dict['Boost']['creator'],
                        follows * metric_dict['TrackFollow']['creator'],
                        downloads * metric_dict['Download']['creator'],
                        comments * metric_dict['Comment']['creator'],

                        playtime * metric_dict['chain'],
                        likes * metric_dict['Like']['chain'],
                        boosts * metric_dict['Boost']['chain'],
                        follows * metric_dict['TrackFollow']['chain'],
                        downloads * metric_dict['Download']['chain'],
                        comments * metric_dict['Comment']['chain'],
                    ])

                mccc = reward_sum(MCCC_PER_SEC)
                fuel = reward_sum(FUEL_PER_SEC)
                gas = reward_sum(GAS_PER_SEC)

                roi = (mccc - abs(fuel)) if fuel < 0 else (mccc + fuel)
                attraction_score = likes + boosts + follows + downloads + comments + playtime + listenings

                # --- Get running totals ---
                total_mccc, total_fuel, total_gas = get_totals_for_track(track.id)

                # --- Insert TrackChain entry ---
                entry = TrackChain(
                    track_id=track.id,
                    listenings=listenings,
                    playtime=playtime,
                    likes=likes,
                    boosts=boosts,
                    track_follows=follows,
                    downloads=downloads,
                    comments=comments,
                    mccc=mccc,
                    fuel=fuel,
                    gas=gas,
                    roi=roi,
                    attraction_score=attraction_score,
                    total_mccc=(total_mccc or 0) + mccc,
                    total_fuel=(total_fuel or 0) + fuel,
                    total_gas=(total_gas or 0) + gas,
                    timestamp=datetime.utcnow()
                )
                db.session.add(entry)

                # --- Insert missing TrackSubBlock if none exists ---
                latest_block = db.session.query(TrackBlock).filter_by(is_genesis=True).order_by(TrackBlock.timestamp.desc()).first()
                if latest_block:
                    sub_exists = db.session.query(TrackSubBlock).filter_by(block_id=latest_block.id, track_id=track.id).first()
                    if not sub_exists:
                        subblock = TrackSubBlock(
                            block_id=latest_block.id,
                            track_id=track.id,
                            mccc=entry.mccc,
                            fuel=entry.fuel,
                            gas=entry.gas,
                            artistname=track.artistname or (track.user.username if track.user else "Unknown Artist"),
                            genre=track.genre or "Unknown Genre",
                            title=track.title or track.trackname or "Untitled",
                            rank=0
                        )
                        db.session.add(subblock)

            db.session.commit()
            print("✅ TrackChain entries and TrackSubBlocks updated successfully.")

        except Exception as e:
            db.session.rollback()
            print("❌ Failed to insert TrackChain entries:", str(e))

from sqlalchemy import cast, Date, func
from markupsafe import Markup

def serialize_subblock(subblock):
    return {
        'id': subblock.id,
        'track_id': subblock.track_id,
        'title': subblock.title,
        'artistname': subblock.artistname,
        'mccc': float(subblock.mccc) if subblock.mccc is not None else 0,
        'fuel': float(subblock.fuel) if subblock.fuel is not None else 0,
        'gas': float(subblock.gas) if subblock.gas is not None else 0,
        'subblocks': [serialize_subblock(sb) for sb in subblock.subblocks] if hasattr(subblock, 'subblocks') else []
    }

from sqlalchemy.orm.exc import ObjectDeletedError
def serialize_trackblock(block):
    try:
        # Safely parse `block.data`
        data = block.data or {}
        if isinstance(data, str):
            try:
                data = json.loads(data)
            except json.JSONDecodeError:
                data = {}

        # Add progression_json if missing
        if 'progression_json' not in data:
            playtime = float(getattr(block, 'playtime', 0) or 0)
            listenings = float(getattr(block, 'listenings', 0) or 0)
            likes = float(getattr(block, 'likes', 0) or 0)
            follows = float(getattr(block, 'track_follows', 0) or 0)
            boosts = float(getattr(block, 'boosts', 0) or 0)
            comments = float(getattr(block, 'comments', 0) or 0)
            downloads = float(getattr(block, 'downloads', 0) or 0)

            roi = (float(block.total_mccc or 0) / float(block.total_fuel)) if block.total_fuel else 0.0
            attraction_score = (
                0.0000003 * likes +
                0.0000005 * follows +
                0.0000003 * boosts +
                0.0000002 * comments +
                0.0000007 * downloads +
                0.0000001 * playtime +
                0.0000001 * listenings
            )
            data['progression_json'] = {
                "listenings": listenings,
                "playtime": playtime,
                "likes": likes,
                "reposts": boosts,
                "comments": comments,
                "downloads": downloads,
                "mccc": float(block.total_mccc or 0),
                "fuel": float(block.total_fuel or 0),
                "gas": float(block.total_gas or 0),
                "roi": roi,
                "attraction_score": attraction_score
            }

        return {
            'id': block.id,
            'title': getattr(block, 'title', ''),
            'artistname': getattr(block, 'user', None) or getattr(block, 'artistname', 'Unknown Artist'),
            'is_genesis': getattr(block, 'is_genesis', False),
            'timestamp': block.timestamp.isoformat() if getattr(block, 'timestamp', None) else None,
            'total_mccc': float(block.total_mccc or 0),
            'total_fuel': float(block.total_fuel or 0),
            'total_gas': float(block.total_gas or 0),
            'listenings': getattr(block, 'listenings', 0),
            'playtime': getattr(block, 'playtime', 0),
            'previous_hash': getattr(block, 'previous_hash', None),
            'block_hash': getattr(block, 'block_hash', None),
            'nonce': getattr(block, 'nonce', None),
            'progression_json': data.get('progression_json', {}),
            'subblocks': [serialize_subblock(sb) for sb in getattr(block, 'subblocks', [])]
        }

    except ObjectDeletedError:
        return None  # Handle safely if block was deleted

@app.route('/track-blockchain')
def track_blockchain():
    from math import ceil
    page = int(request.args.get('page', 1))
    per_page = 31
    start = (page - 1) * per_page
    end = start + per_page
    now = datetime.utcnow()

    blocks = TrackBlock.query.order_by(TrackBlock.timestamp.desc()).all()

    # Serialize all blocks for JSON output
    blocks_serialized = [
        serialized for block in blocks
        if (serialized := serialize_trackblock(block)) is not None
    ]

    # --- Load tracks and preload user data ---
    tracks = db.session.query(Track).options(joinedload(Track.user)).order_by(Track.id).all()
    total_tracks = len(tracks)
    total_pages = ceil(total_tracks / per_page)
    start_date = datetime.utcnow().date() - timedelta(days=38)

    track_meta = {
        track.id: {
            "title": track.title,
            "username": track.user.username if track.user else None
        }
        for track in tracks
    }

    # --- Query interactions ---
    listenings = db.session.query(
        UserListening.track_id,
        cast(UserListening.timestamp, Date).label('day'),
        func.count().label('count'),
        func.sum(UserListening.playtime).label('playtime')
    ).filter(UserListening.timestamp >= start_date).group_by(UserListening.track_id, 'day').all()

    interactions = db.session.query(
        TInteraction.track_id,
        cast(TInteraction.timestamp, Date).label('day'),
        func.sum(func.if_(TInteraction.interaction_type == 'like', 1, 0)).label('likes'),
        func.sum(func.if_(TInteraction.interaction_type == 'boost', 1, 0)).label('boosts'),
        func.sum(func.if_(TInteraction.interaction_type == 'follow', 1, 0)).label('follows'),
        func.sum(func.if_(TInteraction.interaction_type == 'download', 1, 0)).label('downloads'),
        func.sum(func.if_(TInteraction.interaction_type == 'comment', 1, 0)).label('comments')
    ).filter(TInteraction.timestamp >= start_date).group_by(TInteraction.track_id, 'day').all()

    # --- Aggregate data ---
    listening_map = defaultdict(lambda: {"count": 0, "playtime": 0})
    for row in listenings:
        listening_map[row.track_id]["count"] += row.count or 0
        listening_map[row.track_id]["playtime"] += float(row.playtime or 0)

    interaction_map = defaultdict(lambda: {"likes": 0, "boosts": 0, "follows": 0, "downloads": 0, "comments": 0})
    for row in interactions:
        interaction_map[row.track_id]["likes"] += int(row.likes or 0)
        interaction_map[row.track_id]["boosts"] += int(row.boosts or 0)
        interaction_map[row.track_id]["follows"] += int(row.follows or 0)
        interaction_map[row.track_id]["downloads"] += int(row.downloads or 0)
        interaction_map[row.track_id]["comments"] += int(row.comments or 0)

    # --- Load existing blocks ---
    existing_blocks = {b.nonce: b for b in TrackBlock.query.order_by(TrackBlock.id).all()}
    blocks = []
    previous_hash = None

    for i, track in enumerate(tracks):
        if track.id in existing_blocks:
            blocks.append(existing_blocks[track.id])
            previous_hash = existing_blocks[track.id].block_hash
            continue

        # Stats
        listenings_count = listening_map[track.id]["count"]
        playtime = listening_map[track.id]["playtime"]
        likes = interaction_map[track.id]["likes"]
        boosts = interaction_map[track.id]["boosts"]
        follows = interaction_map[track.id]["follows"]
        downloads = interaction_map[track.id]["downloads"]
        comments = interaction_map[track.id]["comments"]

        total_mccc = (
            playtime * sum(MCCC_PER_SEC.values()) +
            likes * sum(MCCC_PER_Like.values()) +
            boosts * sum(MCCC_PER_Boost.values()) +
            follows * sum(MCCC_PER_TrackFollow.values()) +
            downloads * sum(MCCC_PER_Download.values()) +
            comments * sum(MCCC_PER_Comment.values())
        )
        total_fuel = (
            playtime * sum(FUEL_PER_SEC.values()) +
            likes * sum(FUEL_PER_Like.values()) +
            boosts * sum(FUEL_PER_Boost.values()) +
            follows * sum(FUEL_PER_TrackFollow.values()) +
            downloads * sum(FUEL_PER_Download.values()) +
            comments * sum(FUEL_PER_Comment.values())
        )
        total_gas = (
            playtime * sum(GAS_PER_SEC.values()) +
            likes * sum(GAS_PER_Like.values()) +
            boosts * sum(GAS_PER_Boost.values()) +
            follows * sum(GAS_PER_TrackFollow.values()) +
            downloads * sum(GAS_PER_Download.values()) +
            comments * sum(GAS_PER_Comment.values())
        )

        roi = total_mccc / total_fuel if total_fuel else 0.0
        attraction_score = 0.0000003 * likes + 0.0000005 * follows + 0.0000003 * boosts + 0.0000002 * comments + 0.0000007 * downloads + playtime * 0.0000001

        block_data = {
            "track_id": track.id,
            "title": track.title,
            "uploaded_at": track.uploaded_at,
            "nonce": track.id,
            "username": track.user.username if track.user else "Unknown Artist",
            "upload_date": track.uploaded_at.isoformat() if track.uploaded_at else None,
            "progression_json": {
                "listenings": listenings_count,
                "playtime": playtime,
                "likes": likes,
                "reposts": boosts,
                "follows": follows,
                "comments": comments,
                "downloads": downloads,
                "mccc": total_mccc,
                "fuel": total_fuel,
                "gas": total_gas,
                "roi": roi,
                "attraction_score": attraction_score
            }
        }

        def convert_datetime(obj):
            if isinstance(obj, datetime):  # NOT datetime.datetime
                return obj.isoformat()
            if isinstance(obj, dict):
                return {k: convert_datetime(v) for k, v in obj.items()}
            if isinstance(obj, list):
                return [convert_datetime(item) for item in obj]
            return obj

        block_data_serializable = convert_datetime(block_data)
        block_string = json.dumps(block_data_serializable, sort_keys=True).encode()
        from hashlib import sha256
        block_hash = sha256(json.dumps(block_data_serializable, sort_keys=True).encode()).hexdigest()

        top_tracks = get_top_tracks()

        new_block = TrackBlock(
            timestamp=now,
            title=track.title,
            artistname=track.user.username if track.user else "Unknown Artist",
            previous_hash=previous_hash,
            block_hash=block_hash,
            data=json.loads(json.dumps(block_data_serializable, default=str)),
            nonce=track.id,
            total_mccc=total_mccc,
            total_fuel=total_fuel,
            total_gas=total_gas,
            roi=roi,
            attraction_score=attraction_score,
            listenings=track.listenings,
            playtime=track.playtime,
            like_count=track.like_count,
            repost_count=track.repost_count,
            track_followers_count=track.track_followers_count,
            downloads_count=track.downloads_count,
            comment_count=track.comment_count,
            is_genesis=(i == 0),
        )

        db.session.add(new_block)
        db.session.flush()
        previous_hash = new_block.block_hash
        blocks.append(new_block)

    db.session.commit()

    cutoff_date = now - timedelta(days=13)

    subblocks = db.session.query(TrackSubBlock)\
        .filter(TrackSubBlock.timestamp >= cutoff_date)\
        .filter(TrackSubBlock.attraction_score > 0)\
        .order_by(TrackSubBlock.attraction_score.desc())\
        .limit(13)\
        .all()

        # --- Merge corresponding block resource values into subblocks ---
    track_id_to_block = {block['track_id']: block for block in blocks_serialized if 'track_id' in block}

    subblocks_merged = []
    for sub in subblocks:
        sub_dict = sub.__dict__.copy()

        block = track_id_to_block.get(sub.track_id)
        if block:
            sub_dict['mccc'] = block.get('mccc', 0.0)
            sub_dict['fuel'] = block.get('fuel', 0.0)
            sub_dict['gas'] = block.get('gas', 0.0)
            sub_dict['roi'] = block.get('roi', 0.0)

        subblocks_merged.append(sub_dict)
    # --- Chart and Stats ---
    global_chart_json, chain_chart_json = get_chart_data()

    full_stats = {
        "mccc": sum(global_chart_json.get('mccc_all', [])),
        "fuel_total": sum(global_chart_json.get('fuel_all', [])),
        "gas_total": sum(global_chart_json.get('gas_all', [])),
        "roi_all": (
            sum(global_chart_json.get('roi', [])) / len(global_chart_json.get('roi', []))
            if global_chart_json.get('roi') else 0
        ),
        "attraction_score": sum(global_chart_json.get('attraction_score', [])),
        "playtime": sum(global_chart_json.get('playtime', [])),
        "likes": sum(global_chart_json.get('likes', [])),
        "boosts": sum(global_chart_json.get('boosts', [])),
        "follows": sum(global_chart_json.get('track_follows', [])),
        "downloads": sum(global_chart_json.get('downloads', [])),
        "comments": sum(global_chart_json.get('comments', [])),
        "listenings": sum(global_chart_json.get('listenings', [])),
    }

    stats_row = db.session.query(
        func.sum(Track.listenings).label('listenings'),
        func.sum(Track.playtime).label('playtime'),
        func.sum(Track.like_count).label('likes'),
        func.sum(Track.repost_count).label('boosts'),
        func.sum(Track.track_followers_count).label('follows'),
        func.sum(Track.downloads_count).label('downloads'),
        func.sum(Track.comment_count).label('comments')
    ).first()

    total_stats = {
        "listenings": float(stats_row.listenings or 0),
        "playtime": float(stats_row.playtime or 0),
        "likes": float(stats_row.likes or 0),
        "boosts": float(stats_row.boosts or 0),
        "follows": float(stats_row.follows or 0),
        "downloads": float(stats_row.downloads or 0),
        "comments": float(stats_row.comments or 0),
    }

    blocks_serialized = [
        serialized for block in blocks
        if (serialized := serialize_trackblock(block)) is not None
    ]

    return render_template('track_blockchain.html',
                           blocks=blocks_serialized,
                           subblocks=subblocks_merged,
                           total_pages=total_pages,
                           page=page,
                           global_chart_json=global_chart_json,
                           chain_chart_json=chain_chart_json,
                           full_stats=full_stats,
                           total_stats=total_stats,
                           track_meta=track_meta,
                           track=track,
                            )

def seconds_to_days_list(playtime_list):
    return [pt / 86400 for pt in playtime_list]

app.jinja_env.filters['seconds_to_days_list'] = seconds_to_days_list

def check_if_traffic_is_busy():
    # Your logic here (e.g., database check, session count, etc.)
    return True  # or False

@app.context_processor
def inject_traffic_status():
    traffic_is_busy = check_if_traffic_is_busy()
    return dict(traffic_is_busy=traffic_is_busy)

def ensure_aware(dt):
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt

def update_hashes():
    # ---------- ITCSubBlocks ----------
    prev_hash = None
    for sb in ITCSubBlock.query.order_by(ITCSubBlock.id.asc()).all():
        sb.hash = f"itc-subblock_{sb.id}"
        sb.previous_hash = prev_hash
        prev_hash = sb.hash
        db.session.add(sb)

    db.session.commit()
    print("[i3] ITCSubBlock hashes and previous_hash updated")

    # ---------- I3Blocks ----------
    prev_hash = None
    for b in I3Block.query.order_by(I3Block.block_index.asc()).all():
        b.hash = f"i3-block_{b.block_index}"
        b.previous_hash = prev_hash
        prev_hash = b.hash
        db.session.add(b)

    db.session.commit()
    print("[i3] I3Block hashes and previous_hash updated")

    # ---------- I3MainBlocks ----------
    prev_hash = None
    for mb in I3MainBlock.query.order_by(I3MainBlock.main_index.asc()).all():
        mb.hash = f"i3-main-block_{mb.main_index}"
        mb.previous_hash = prev_hash
        prev_hash = mb.hash
        db.session.add(mb)

    db.session.commit()
    print("[i3] I3MainBlock hashes and previous_hash updated")

def generate_i3_blocks():
    with app.app_context():
        # ---------- Generate I3Blocks from ITCSubBlocks ----------
        unprocessed_sbs = ITCSubBlock.query.filter(
            ITCSubBlock.i3_block_id.is_(None)
        ).order_by(ITCSubBlock.id.asc()).all()

        if not unprocessed_sbs:
            app.logger.info("[i3] No unprocessed ITCSubBlocks found")
        else:
            last_block = I3Block.query.order_by(I3Block.block_index.desc()).first()
            prev_hash = last_block.hash if last_block else None
            new_block_index = (last_block.block_index + 1) if last_block else 1

            for i in range(0, len(unprocessed_sbs), ITC_SUBBLOCKS_PER_BLOCK):
                batch = unprocessed_sbs[i:i + ITC_SUBBLOCKS_PER_BLOCK]
                if len(batch) < ITC_SUBBLOCKS_PER_BLOCK:
                    app.logger.info(f"[i3] Not enough subblocks to form full block ({len(batch)}/{ITC_SUBBLOCKS_PER_BLOCK})")
                    break

                new_block = I3Block(
                    block_index=new_block_index,
                    created_at=datetime.utcnow(),
                    nonce=2,
                    previous_hash=prev_hash,
                    hash=f"i3-block_{new_block_index}"
                )
                db.session.add(new_block)
                db.session.flush()

                first_sb_hash = None
                for idx, sb in enumerate(batch):
                    sb.i3_block_id = new_block.id
                    sb.hash = f"itc-subblock_{sb.id}"
                    if idx == 0:
                        sb.previous_hash = prev_hash
                        first_sb_hash = sb.hash
                    else:
                        sb.previous_hash = first_sb_hash
                    db.session.add(sb)

                db.session.commit()
                app.logger.info(f"[i3] Created I3Block {new_block.hash} with subblocks {[sb.id for sb in batch]}")

                prev_hash = new_block.hash
                new_block_index += 1

        # ---------- Generate I3MainBlocks from I3Blocks ----------
        unprocessed_blocks = I3Block.query.filter(
            I3Block.i3_main_block_id.is_(None)
        ).order_by(I3Block.block_index.asc()).all()

        if not unprocessed_blocks:
            app.logger.info("[i3] No unprocessed I3Blocks for Main block creation")
        else:
            last_main = I3MainBlock.query.order_by(I3MainBlock.main_index.desc()).first()
            prev_main_hash = last_main.hash if last_main else None
            new_main_index = (last_main.main_index + 1) if last_main else 1

            for i in range(0, len(unprocessed_blocks), ITC_BLOCKS_PER_MAIN_BLOCK):
                batch = unprocessed_blocks[i:i + ITC_BLOCKS_PER_MAIN_BLOCK]
                if len(batch) < ITC_BLOCKS_PER_MAIN_BLOCK:
                    app.logger.info(f"[i3] Not enough I3Blocks to form full Main block ({len(batch)}/{ITC_BLOCKS_PER_MAIN_BLOCK})")
                    break

                new_main = I3MainBlock(
                    main_index=new_main_index,
                    created_at=datetime.utcnow(),
                    nonce=3,
                    previous_hash=prev_main_hash,
                    hash=f"i3-main-block_{new_main_index}"
                )
                db.session.add(new_main)
                db.session.flush()

                first_block_hash = None
                for idx, blk in enumerate(batch):
                    blk.i3_main_block_id = new_main.id
                    if idx == 0:
                        blk.previous_hash = prev_main_hash
                        first_block_hash = blk.hash
                    else:
                        blk.previous_hash = first_block_hash
                    db.session.add(blk)

                db.session.commit()
                app.logger.info(f"[i3] Created I3MainBlock {new_main.hash} with blocks {[b.block_index for b in batch]}")

                prev_main_hash = new_main.hash
                new_main_index += 1

with app.app_context():
    update_hashes()
    generate_i3_blocks()

if __name__ == "__main__":
    #from waitress import serve  # or comment this out if using `app.run`

    # Optional: ensure upload folder exists
    if not os.path.exists(UPLOAD_FOLDER):
        os.makedirs(UPLOAD_FOLDER)

    with app.app_context():
        print("✅ Flask app context active!")
        pentablock, status = create_and_mine_pentablock()
        # Start your scheduler
        start_effectificienty_scheduler(app, interval_seconds=86400)
        init_i3_scheduler(app)

    # Finally run the app (remove or change this if using Gunicorn/Waitress/etc.)
    app.run(debug=True, host='0.0.0.0', port=5000)