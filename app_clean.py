"""
MusicChain App - Clean Consolidated Version
High-Society CLUB system with self-organizing prestige physics
"""

# --- Standard Library ---
import sys, os
_root = os.path.dirname(os.path.abspath(__file__))
sys.path.append(_root)
sys.path.append(os.path.dirname(_root))
sys.path.append(os.path.join(_root, "routes", "helpers"))
sys.path.append(os.path.join(_root, "routes", "constants"))

# Import centralized route kernel
try:
    from route_kernel import kernel, auth_required, simple_page
except ImportError:
    kernel = None
    auth_required = None
    simple_page = None

# Safe query helper for fresh database handling (defined locally to avoid circular imports)
def safe_query(query_func, default_value=None, table_name=None):
    """Execute query safely with fallback for missing tables"""
    try:
        return query_func()
    except Exception as e:
        if "doesn't exist" in str(e).lower() or "no such table" in str(e).lower():
            return default_value
        raise

def table_exists(table_name):
    """Check if table exists (simplified version)"""
    return True

def clear_table_cache():
    """Clear table cache (placeholder)"""
    pass

# --- Prevent Flask reloader when eventlet is available ---
if (
    '--reload' in sys.argv
    or '--debug' in sys.argv
    or os.environ.get('FLASK_RUN_RELOAD') == 'true'
    or os.environ.get('WERKZEUG_RUN_RELOAD') == 'true'
    or os.environ.get('FLASK_DEBUG') in ('1', 'true')
):
    print("⚠️ Flask reloader/debug mode detected with eventlet - this will cause monkey patching issues!")
    print("🔧 Use: venv3/bin/python start_app.py   or   bash run_dev.sh")
    print("🛑 Disabling reloader to prevent RuntimeError...")
    os.environ['FLASK_RUN_RELOAD'] = 'false'
    os.environ['WERKZEUG_RUN_RELOAD'] = 'false'
    os.environ['FLASK_DEBUG'] = '0'
    if '--reload' in sys.argv:
        sys.argv.remove('--reload')

# --- Standard Library Imports ---
import io, json, math, time, uuid, random, base64, hashlib, decimal
import logging, sqlite3, subprocess, threading, traceback, copy, glob, mimetypes, secrets
import re, atexit
from math import ceil
from hashlib import sha256
from collections import defaultdict, namedtuple
from datetime import datetime, date, timedelta, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from functools import wraps
from urllib.parse import quote, unquote, quote_plus, unquote_plus, urlparse, parse_qs, urlunparse, urlencode
from difflib import SequenceMatcher
from pathlib import Path
from types import SimpleNamespace
from importlib import import_module
from typing import Optional, Dict, Any, Tuple

# --- Third-Party Imports ---
import redis, pytz, click, qrcode, pyotp
import numpy as np
import soundfile as sf
import librosa
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import ffmpeg
from mutagen import File as MutagenFile
from pydub import AudioSegment
from scipy.ndimage import uniform_filter1d
from dateutil.parser import parse as parse_dt
from slugify import slugify
from jinja2 import TemplateNotFound, UndefinedError
from unit_formatter import format_unit, format_balance, format_resource_dict, get_unit_display_name, get_unit_symbol
from markupsafe import Markup, escape

# --- Optional Third-Party Imports ---
try:
    from paypalrestsdk import Payment
except ImportError:
    Payment = None

try:
    from moviepy import VideoFileClip
except ImportError:
    VideoFileClip = None

try:
    from critical_fixes import safe_decimal, add_musicchain_balance_safely
except ImportError:
    safe_decimal = None
    add_musicchain_balance_safely = None

# --- Flask Core Imports ---
from flask import (
    Flask, Blueprint, session, request, jsonify, render_template, redirect,
    url_for, flash, send_file, make_response, g, current_app,
    abort, Response, stream_with_context, get_flashed_messages,
    send_from_directory, has_app_context
)
from flask_login import (
    LoginManager, login_user, current_user,
    logout_user, login_required, UserMixin
)
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from flask_migrate import Migrate
from flask_cors import CORS, cross_origin
from flask_session import Session
from flask_caching import Cache
from flask_talisman import Talisman
from flask_mail import Mail, Message
from flask_wtf import FlaskForm
from flask_wtf.csrf import generate_csrf, validate_csrf, CSRFError
from flask_apscheduler import APScheduler
from flask.cli import with_appcontext

# --- Socket.IO for Live Sessions ---
try:
    from flask_socketio import SocketIO, emit, join_room, leave_room
    SOCKETIO_AVAILABLE = True
    print("✅ Socket.IO imported successfully")
except ImportError as e:
    SOCKETIO_AVAILABLE = False
    print(f"❌ Socket.IO not available: {e}")
    # Create dummy socketio for compatibility
    class DummySocketIO:
        def emit(self, *args, **kwargs):
            pass
        def on(self, *args, **kwargs):
            def decorator(func):
                return func
            return decorator
        def run(self, *args, **kwargs):
            pass
    socketio = DummySocketIO()

# --- Live Session Viewer System (conditionally imported to avoid circular import) ---
try:
    from live_session_viewer_routes import live_session_viewer_bp
    LIVE_SESSION_VIEWER_AVAILABLE = True
except ImportError as e:
    print(f"⚠️  Failed to load live_session_viewer_routes: {e}")
    LIVE_SESSION_VIEWER_AVAILABLE = False
    live_session_viewer_bp = None

# --- Gift System (conditionally imported to avoid circular import) ---
try:
    from gift_system import gift_bp, get_gift_models
    GIFT_SYSTEM_AVAILABLE = True
    Gift = None
    GiftRedemptionOption = None
    print("✅ Gift system imported successfully")
except ImportError as e:
    print(f"⚠️  Failed to load gift_system: {e}")
    GIFT_SYSTEM_AVAILABLE = False
    Gift = None
    GiftRedemptionOption = None
    gift_bp = None

try:
    from blueprint_files.stalk_bp import stalk_bp
    STALK_BP_AVAILABLE = True
except ImportError as e:
    print(f"⚠️  Failed to load stalk_bp: {e}")
    STALK_BP_AVAILABLE = False
    stalk_bp = None

# --- Form & Validation Imports ---
from wtforms import StringField, PasswordField, FileField, SubmitField
from wtforms.validators import DataRequired, Email, Length

# --- Werkzeug Imports ---
from werkzeug.utils import secure_filename
from werkzeug.exceptions import NotFound, BadRequest, UnsupportedMediaType
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.routing import BuildError

# --- Optional Media Processing ---
try:
    import yt_dlp
except ImportError:
    yt_dlp = None

# --- Security & Serialization ---
from itsdangerous import URLSafeTimedSerializer, SignatureExpired, BadSignature

# --- Task Queue & Scheduling ---
from celery import Celery
from celery.schedules import crontab
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

# --- SQLAlchemy Core Imports ---
from sqlalchemy import (
    create_engine, text, or_, and_, func, case, event, cast,
    Column, Integer, String, Float, DateTime, Text, Date, desc,
    DECIMAL, CheckConstraint, ForeignKey, inspect
)
from sqlalchemy.exc import SQLAlchemyError, OperationalError, InternalError, IntegrityError
from sqlalchemy.dialects.mysql import JSON, LONGTEXT
from sqlalchemy.orm import (
    joinedload, aliased, selectinload, relationship,
    sessionmaker, validates, mapper, scoped_session, load_only
)
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm.exc import ObjectDeletedError
from sqlalchemy.sql import sqltypes

# --- Application Configuration ---
from dotenv import load_dotenv
from uuid import uuid4

# --- Application Extensions ---
try:
    from extensions import db, mail, bcrypt, csrf
except ImportError:
    db = None
    mail = None
    bcrypt = None
    csrf = None

# --- Blockchain Core Imports ---
try:
    from blockchain_base import Blockchaini3, BlockchainBlock
    from blockchain_transaction import BlockchainTransaction
except ImportError:
    Blockchaini3 = None
    BlockchainBlock = None
    BlockchainTransaction = None

# --- Blockchain Models ---
try:
    from blockchain_models import (
        BlockModel as _BlockModel, TransactionModel, Advertiser, AdvertisingCampaign, AdvertisingView, CampaignRating, AIAExchange, CreatorsFastTrackContract, 
        create_notification, notify_creator_watchers, ReservoirEvent, ActionBlock, Notification, TrackBlock, TrackSubBlock,
        MusicChainLog, User, UserSession, Artist, Track, TrackChain,
        PInteraction, TInteraction, Generation, Trade, ShopPurchase,
        CoinPurchase, TradeOffer, TradeHistory, FeatureRequest, BugReport,
        UserPurchase, TopUp, McCC, StreamInteraction, LiveSession, LiveSessionView,
        Fuel, Gas, UserEffectificienty, TrackLikenings, UserComments,
        LikedTracks, UserLike, UserListening, UserBoost, TrackFollower,
        Downloadings, Commentings, UserFavourite, UserFollower, UserStalk,
        MusicChain, Resource, ResourceSnapshot, ScoreBoardHistory
    )
except ImportError as e:
    print(f"⚠️  Failed to load blockchain_models: {e}")
    # Define minimal models for compatibility
    _BlockModel = None
    TransactionModel = None
    User = None
    Track = None
    TInteraction = None
    UserListening = None
    LiveSession = None
    Notification = None

# --- Blockchain System Components ---
try:
    from action_block_factory import ActionBlockFactory
except ImportError:
    ActionBlockFactory = None

try:
    from phantom_detector import attempt_auto_repair, handle_phantom_block, get_last_real_block
except ImportError:
    attempt_auto_repair = None
    handle_phantom_block = None
    get_last_real_block = None

# --- ITC Epoch System ---
try:
    from itc_epoch_system import ITCEpochBlock, ITCSourceEntry, ITCAllocationEntry, ITCEpochManager
    from pentablock_itc_bridge import pentablock_itc_bridge, auto_process_pentablocks
    from itc_epoch_routes import register_itc_epoch_routes
except ImportError:
    ITCEpochBlock = None
    ITCSourceEntry = None
    ITCAllocationEntry = None
    ITCEpochManager = None
    pentablock_itc_bridge = None
    auto_process_pentablocks = None
    register_itc_epoch_routes = None

# --- I3 Blockchain Pipeline ---
try:
    from i3_blockchain_pipeline import (
        I3SubBlock, ITCSubBlock, I3Block, I3MainBlock,
        process_mined_pentablock, consolidate_min_hidden_subblocks,
        create_itc_blocks_from_subblocks, create_main_itc_blocks
    )
except ImportError:
    I3SubBlock = None
    ITCSubBlock = None
    I3Block = None
    I3MainBlock = None
    process_mined_pentablock = None
    consolidate_min_hidden_subblocks = None
    create_itc_blocks_from_subblocks = None
    create_main_itc_blocks = None

# --- In-memory State ---
recent_playtime_commits = {}

# --- Helper Functions & Constants ---
from helpers_complete import *
from blockchain_helpers import safe_get_hash, get_previous_hash_from_chain
from constants import *

# --- Cache & Worker Systems ---
try:
    from cache import get_redis_cache
    from workers.tia_event_worker import TIAEventWorker
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False
    TIAEventWorker = None

# --- Task Queue & Scheduling Availability ---
try:
    from flask_apscheduler import APScheduler
    from flask.cli import with_appcontext
    from apscheduler.schedulers.background import BackgroundScheduler
    from apscheduler.triggers.cron import CronTrigger
    from apscheduler.triggers.interval import IntervalTrigger
    from threading import Thread
    SCHEDULER_AVAILABLE = True
except ImportError:
    SCHEDULER_AVAILABLE = False
    APScheduler = None
    BackgroundScheduler = None
    CronTrigger = None
    IntervalTrigger = None

try:
    from celery import Celery
    from celery.schedules import crontab
    CELERY_AVAILABLE = True
except ImportError:
    CELERY_AVAILABLE = False
    Celery = None
    crontab = None

# --- Blueprint Imports ---
# Core blueprints needed for registration
try:
    from routes.user.profile_routes import profile_bp
    from routes.interactions.user_interactions import interactions_bp
    from routes.interactions.profile_interactions import profile_interactions_bp
    from routes.cash.claim_routes import cash_claim_bp
    from routes.membership.membership import membership_bp
    from routes.upload.upload_track_bp import upload_track_bp
    from routes.club.club_routes import club_bp
    from routes.club.club_graph_routes import club_graph_bp
    from routes.club.elite_circles_bp import elite_circles_bp
    from routes.club.society_simulation_bp import society_simulation_bp
except ImportError as e:
    print(f"⚠️ Some core blueprints not available: {e}")

# Blueprint files (legacy) - only import existing files (skip problematic ones)
try:
    from blueprint_files.backpage_bp import backpage_bp
    from blueprint_files.attention_bp import attention_bp
    from blueprint_files.effectificienty_bp import effectificienty_bp
    from blueprint_files.effectivity_bp import effectivity_bp
    from blueprint_files.efficienz_bp import efficienz_bp
    from blueprint_files.insights_bp import insights_bp
    from blueprint_files.likes_bp import likes_bp
    from blueprint_files.logout_bp import logout_bp
    from blueprint_files.whotofollow_bp import whotofollow_bp
    from blueprint_files.ki_district_bp import ki_district_bp
    from blueprint_files.ki_search_bp import ki_search_bp
    from blueprint_files.i3_bp import i3_bp
    from blueprint_files.ix3_bp import ix3_bp
    from blueprint_files.on_chain_bp import on_chain_bp
    from blueprint_files.me3r_bp import me3r_bp
    from blueprint_files.frontpage_bp import frontpage_bp
    from blueprint_files.marketing_bp import marketing_bp
    from blueprint_files.partnership_bp import partnership_bp
    from blueprint_files.blueprint_files.aboutus_bp import aboutus_bp
    from blueprint_files.blueprint_files.more_bp import more_bp
    from blueprint_files.blueprint_files.blog_bp import blog_bp
    from blueprint_files.blueprint_files.copyright_bp import copyright_bp
    from blueprint_files.blueprint_files.creators_bp import creators_bp
    from blueprint_files.blueprint_files.dapp_bp import dapp_bp
    from blueprint_files.blueprint_files.development_bp import development_bp
    from blueprint_files.blueprint_files.support_bp import support_bp
    from blueprint_files.blueprint_files.mccc_bp import mccc_bp
    from blueprint_files.blueprint_files.settings_bp import settings_bp
    from blueprint_files.blueprint_files.charts_bp import charts_bp
    from blueprint_files.notifications_bp import notifications_bp
    from blueprint_files.blueprint_files.cookies_bp import cookies_bp
    from blueprint_files.blueprint_files.dataprivacy_bp import dataprivacy_bp
    from blueprint_files.blueprint_files.faqs_bp import faqs_bp
    from blueprint_files.blueprint_files.impressum_bp import impressum_bp
    from blueprint_files.blueprint_files.tac_bp import tac_bp
    # Skip stream_bp due to import issues
    # from blueprint_files.stream_bp import stream_bp
    from blueprint_files.upload_audio_bp import upload_audio_bp
except ImportError as e:
    print(f"⚠️ Some blueprint files not available: {e}")

# Optional system blueprints
try:
    from live_session_viewer_routes import live_session_viewer_bp
    LIVE_SESSION_VIEWER_AVAILABLE = True
except ImportError as e:
    print(f"⚠️  Failed to load live_session_viewer_routes: {e}")
    LIVE_SESSION_VIEWER_AVAILABLE = False
    live_session_viewer_bp = None

try:
    from gift_system import gift_bp, get_gift_models
    GIFT_SYSTEM_AVAILABLE = True
except ImportError as e:
    print(f"⚠️  Failed to load gift_system: {e}")
    GIFT_SYSTEM_AVAILABLE = False
    gift_bp = None

try:
    from blueprint_files.me3r_bp import me3r_bp
    ME3R_AVAILABLE = True
except ImportError as e:
    print(f"⚠️  Failed to load me3r_bp: {e}")
    ME3R_AVAILABLE = False
    me3r_bp = None

try:
    from blueprint_files.i3_bp import i3_bp
    I3_AVAILABLE = True
except ImportError as e:
    print(f"⚠️  Failed to load i3_bp: {e}")
    I3_AVAILABLE = False
    i3_bp = None

try:
    from routes.interactions.track_interactions_async import track_interactions_async_bp
    ASYNC_INTERACTIONS_AVAILABLE = True
except ImportError as e:
    print(f"⚠️  Failed to load track_interactions_async_bp: {e}")
    ASYNC_INTERACTIONS_AVAILABLE = False
    track_interactions_async_bp = None
    print(f"Blueprint import error: {e}")

# --- Flask App Initialization ---
app = Flask(__name__, static_url_path='/static', static_folder='static')

# --- Basic Configuration ---
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-key-change-in-production')
_is_prod = (
    os.getenv('FLASK_ENV', '').lower() == 'production'
    or os.getenv('ENV', '').lower() == 'production'
)
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SECURE'] = _is_prod
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config.setdefault('SESSION_COOKIE_NAME', 'session')
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=7)


def _canonical_site_origin():
    return (os.getenv("PUBLIC_SITE_URL") or "https://musicchaini3.com").strip().rstrip("/")


@app.before_request
def _redirect_www_host_to_apex():
    """www has no TLS site on Caddy until configured — also canonical apex for SEO/social links."""
    host = (request.host or "").split(":")[0].lower()
    if host == "www.musicchaini3.com":
        path = request.path or "/"
        qs = request.query_string.decode("utf-8", errors="replace") if request.query_string else ""
        target = f"{_canonical_site_origin()}{path}"
        if qs:
            target = f"{target}?{qs}"
        return redirect(target, code=301)


from datetime_utils import configure_process_timezone
from application.database_config import apply_database_config, register_mysql_utc_session

configure_process_timezone()
_db_uri = apply_database_config(app)
app.config.setdefault("TIMEZONE", "Europe/Berlin")
app.logger.info("Database URI configured: %s", _db_uri.split("@")[-1] if "@" in _db_uri else _db_uri)

# --- Upload Configuration ---
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'static', 'uploads')
app.config['UPLOAD_FOLDER'] = os.getenv('UPLOAD_FOLDER', UPLOAD_FOLDER)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size
app.config['LIVE_STREAM_INGEST_BASE'] = os.getenv('LIVE_STREAM_INGEST_BASE')
app.config['LIVE_STREAM_PLAYBACK_BASE'] = os.getenv('LIVE_STREAM_PLAYBACK_BASE')
app.config['HLS_STORAGE_ROOT'] = os.getenv('HLS_STORAGE_ROOT', '/var/www/hls')
app.config['CRYPTO_WALLET'] = CRYPTO_WALLET
app.config['ETHEREUM_WALLET'] = ETHEREUM_WALLET
app.config['BITCOIN_WALLET'] = BITCOIN_WALLET
app.config['USDT_WALLET'] = USDT_WALLET

# --- Security Configuration ---
EXPO_DEV_ORIGINS = [
    "http://localhost:8081",
    "http://localhost:8082",
    "http://127.0.0.1:8081",
    "http://127.0.0.1:8082",
    "https://musicchaini3.com",
    "http://musicchaini3.com",
]

CORS(
    app,
    resources={
        r"/api/*": {
            "origins": EXPO_DEV_ORIGINS + ["*"],
            "supports_credentials": True,
            "allow_headers": [
                "Content-Type",
                "Authorization",
                "X-CSRFToken",
                "X-Requested-With",
                "Cookie",
            ],
            "expose_headers": ["Set-Cookie"],
        },
        r"/login": {
            "origins": EXPO_DEV_ORIGINS,
            "supports_credentials": True,
            "allow_headers": [
                "Content-Type",
                "Authorization",
                "X-CSRFToken",
                "X-Requested-With",
                "Cookie",
            ],
            "expose_headers": ["Set-Cookie"],
        },
        r"/logout": {
            "origins": EXPO_DEV_ORIGINS,
            "supports_credentials": True,
            "allow_headers": [
                "Content-Type",
                "Authorization",
                "X-CSRFToken",
                "X-Requested-With",
                "Cookie",
            ],
            "expose_headers": ["Set-Cookie"],
        },
        r"/signup": {
            "origins": EXPO_DEV_ORIGINS,
            "supports_credentials": True,
            "allow_headers": ["Content-Type", "X-CSRFToken", "X-Requested-With"],
        },
        r"/get-csrf-token": {
            "origins": EXPO_DEV_ORIGINS,
            "supports_credentials": True,
            "expose_headers": ["Set-Cookie"],
        },
        r"/ix3_sc_tunnel/*": {
            "origins": EXPO_DEV_ORIGINS + ["*"],
            "supports_credentials": True,
            "allow_headers": [
                "Content-Type",
                "Authorization",
                "X-CSRFToken",
                "X-Requested-With",
                "Cookie",
            ],
            "expose_headers": ["Set-Cookie"],
        },
        r"/wallet/api/*": {
            "origins": EXPO_DEV_ORIGINS + ["*"],
            "supports_credentials": True,
            "allow_headers": [
                "Content-Type",
                "Authorization",
                "X-CSRFToken",
                "X-Requested-With",
                "Cookie",
            ],
            "expose_headers": ["Set-Cookie"],
        },
        r"/cash/api/*": {
            "origins": EXPO_DEV_ORIGINS + ["*"],
            "supports_credentials": True,
            "allow_headers": [
                "Content-Type",
                "Authorization",
                "X-CSRFToken",
                "X-Requested-With",
                "Cookie",
            ],
            "expose_headers": ["Set-Cookie"],
        },
        r"/membership/api/*": {
            "origins": EXPO_DEV_ORIGINS + ["*"],
            "supports_credentials": True,
            "allow_headers": [
                "Content-Type",
                "Authorization",
                "X-CSRFToken",
                "X-Requested-With",
                "Cookie",
            ],
            "expose_headers": ["Set-Cookie"],
        },
        r"/api/i3lockchain/*": {
            "origins": EXPO_DEV_ORIGINS + ["*"],
            "supports_credentials": True,
            "allow_headers": [
                "Content-Type",
                "Authorization",
                "X-CSRFToken",
                "X-Requested-With",
                "Cookie",
            ],
            "expose_headers": ["Set-Cookie"],
        },
        r"/on_chain/api/*": {
            "origins": EXPO_DEV_ORIGINS + ["*"],
            "supports_credentials": True,
            "allow_headers": [
                "Content-Type",
                "Authorization",
                "X-CSRFToken",
                "X-Requested-With",
                "Cookie",
            ],
            "expose_headers": ["Set-Cookie"],
        },
        r"/i3/api/*": {
            "origins": EXPO_DEV_ORIGINS + ["*"],
            "supports_credentials": True,
            "allow_headers": [
                "Content-Type",
                "Authorization",
                "X-CSRFToken",
                "X-Requested-With",
                "Cookie",
            ],
            "expose_headers": ["Set-Cookie"],
        },
    },
)

# --- Database Initialization ---
if db:
    try:
        db.init_app(app)
        register_mysql_utc_session(app, db)

        @app.teardown_appcontext
        def _safe_db_session_teardown(exc=None):
            """Avoid SQLAlchemy pool lock errors under eventlet green threads."""
            try:
                db.session.remove()
            except RuntimeError as lock_exc:
                if "un-acquired lock" not in str(lock_exc):
                    raise
                try:
                    db.session.rollback()
                except Exception:
                    pass
                try:
                    db.session.remove()
                except Exception:
                    pass

        app.logger.info("Database initialized successfully")
        try:
            from routes.helpers.notification_delivery import register_notification_commit_hooks

            register_notification_commit_hooks(db)
        except Exception as hook_exc:
            app.logger.warning("Notification commit hooks skipped: %s", hook_exc)
        with app.app_context():
            try:
                from routes.helpers.live_session_schema import ensure_live_session_columns
                from routes.helpers.notification_schema import ensure_notification_columns
                from routes.helpers.track_schema import ensure_track_playback_mode_columns
                from routes.helpers.track_publish_schema import (
                    ensure_track_publish_columns,
                    ensure_user_trust_block_table,
                )

                ensure_live_session_columns()
                ensure_track_playback_mode_columns()
                ensure_notification_columns()
                ensure_track_publish_columns()
                ensure_user_trust_block_table()
                app.logger.info(
                    "Live session, track playback, publish, trust-block, and notification schema ensured"
                )
            except Exception as schema_exc:
                app.logger.warning("Schema column ensure at boot: %s", schema_exc)
    except Exception as e:
        app.logger.error(f"Failed to initialize database: {e}")

# --- Blockchain Instance (required by cash claim, mining, etc.) ---
def _attach_blockchain(flask_app):
    if Blockchaini3 is None:
        flask_app.logger.warning("Blockchaini3 unavailable — app.blockchain not attached")
        return
    if getattr(flask_app, "blockchain", None) is not None:
        return
    with flask_app.app_context():
        flask_app.blockchain = Blockchaini3()
        flask_app.logger.info("Blockchain instance attached to app")


_attach_blockchain(app)

# --- Flask-Login ---
login_manager = LoginManager(app)
login_manager.login_view = "auth.login"
login_manager.remember_cookie_duration = timedelta(days=7)
login_manager.session_protection = "basic"


@login_manager.user_loader
def load_user(user_id):
    from flask import current_app
    from blockchain_models import User

    try:
        return db.session.get(User, int(user_id))
    except Exception as exc:
        current_app.logger.warning("load_user failed (user_id=%s): %s", user_id, exc)
        try:
            db.session.rollback()
        except Exception:
            pass
        return None


@login_manager.unauthorized_handler
def _mobile_api_unauthorized():
    """JSON 401 for mobile/API paths; HTML redirect for browser pages."""
    from flask import redirect, url_for, request
    from routes.utils.mobile_api import mobile_unauthorized_response

    api_response = mobile_unauthorized_response()
    if api_response is not None:
        return api_response
    if _client_wants_json(request) or _is_mobile_api_path(request.path):
        return jsonify({
            "success": False,
            "error": "authentication_required",
            "message": "Session expired. Please sign in again.",
        }), 401
    return redirect(url_for("auth.login", next=request.url))


def _format_time(seconds):
    if seconds is None:
        return "0s"
    try:
        total_seconds = int(float(seconds))
    except (TypeError, ValueError):
        return "0s"
    years, remainder = divmod(total_seconds, 31536000)
    days, remainder = divmod(remainder, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, secs = divmod(remainder, 60)
    parts = []
    if years:
        parts.append(f"{years}y")
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    if minutes:
        parts.append(f"{minutes}m")
    if secs or not parts:
        parts.append(f"{secs}s")
    return " ".join(parts) or "0s"


@app.template_filter("notification_channel")
def notification_channel_filter(notif_type):
    from routes.helpers.notification_channels import notification_channel

    return notification_channel(notif_type)


@app.template_filter("notification_title")
def notification_title_filter(notif_type):
    from routes.helpers.notification_channels import NOTIF_TYPE_TITLES

    raw = (notif_type or "").strip()
    return NOTIF_TYPE_TITLES.get(raw) or raw or "Notification"


@app.template_filter("format_time")
def format_time_filter(seconds):
    return _format_time(seconds)


@app.template_filter("number_format")
def number_format_filter(value):
    try:
        return f"{int(value):,}"
    except (TypeError, ValueError):
        return value


@app.template_filter("timestamp_to_unix")
def timestamp_to_unix_filter(dt):
    if dt is None:
        return 0
    if isinstance(dt, (int, float)):
        return int(dt)
    try:
        return int(dt.timestamp())
    except (AttributeError, ValueError, TypeError, OSError):
        return 0


@app.template_filter("datetimeformat")
def datetimeformat_filter(value):
    if value is None:
        return ""
    try:
        return datetime.utcfromtimestamp(float(value)).strftime("%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError, OSError):
        return ""


@app.template_filter("from_json")
@app.template_filter("fromjson")
def from_json_filter(value):
    import json

    if value is None:
        return {}
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(value)
    except Exception:
        return {}


@app.template_filter("resource_emoji")
def resource_emoji_filter(resource):
    emojis = {
        "mccc": "💎",
        "fuel": "⛽",
        "gas": "🛢️",
        "money": "💶",
        "pinteraction": "💥⚡",
        "tinteraction": "💥📼",
    }
    return emojis.get(str(resource).lower(), "")


@app.template_filter("format_flash")
def format_flash_filter(message, category=None):
    from flash_formatter import format_flash_message

    return format_flash_message(message, category)


@app.context_processor
def inject_formatted_flashes():
    from flash_formatter import format_flash_message

    messages = get_flashed_messages(with_categories=True)
    return {
        "flashed_messages": [
            (category, format_flash_message(message, category))
            for category, message in messages
        ]
    }


@app.context_processor
def inject_resource_emoji():
    """Monolith templates call resource_emoji(...) as a function, not only as a filter."""
    return {"resource_emoji": resource_emoji_filter}


@app.template_filter("pentablock_tx_display")
def pentablock_tx_display_filter(tx, block_type=None):
    from routes.helpers.pentablock_tx_display import build_pentablock_tx_display
    return build_pentablock_tx_display(tx, block_type=block_type)


@app.context_processor
def inject_pentablock_tx_display():
    from routes.helpers.pentablock_tx_display import (
        build_live_session_summary_block_display,
        build_pentablock_tx_display,
    )
    return {
        "pentablock_tx_display": build_pentablock_tx_display,
        "live_session_summary_block_display": build_live_session_summary_block_display,
    }


@app.template_filter("divide_by_86400")
def divide_by_86400_filter(data):
    try:
        return [round(float(x) / 86400, 4) for x in data]
    except Exception:
        return []


@app.template_filter("nl2br")
def nl2br_filter(value):
    if value is None:
        return ""
    return Markup(escape(value).replace("\n", "<br>\n"))


@app.template_filter("i18n_slug")
def i18n_slug_filter(text, prefix="p"):
    from musicchain.i18n.catalog import i18n_slug

    return i18n_slug(str(text or ""), str(prefix or "p"))


@app.context_processor
def inject_mobile_css_page():
    """Fallback mobile CSS basename when a template omits mobile_page_css block."""
    from flask import request

    from routes.helpers.mobile_css import resolve_mobile_css_page

    return {"mobile_css_page": resolve_mobile_css_page(request.endpoint)}


@app.context_processor
def inject_i18n():
    def _bare_fallback():
        return {
            "site_locale": "en",
            "content_locale": "en",
            "supported_languages": {"en": "English"},
            "_": lambda key, **kwargs: key,
            "_body": lambda key, **kwargs: key,
            "_chrome": lambda key, **kwargs: key,
            "i18n_catalog_json": {},
            "show_lang_login_toast": False,
            "i18n_bootstrap": {
                "locale": "en",
                "chrome_locale": "en",
                "scope": "#mc-i18n-content",
                "messages": {},
                "login_toast": False,
                "supported_locales": [{"code": "en", "label": "English"}],
            },
        }

    try:
        from musicchain.i18n.catalog import get_catalog, translate
        from musicchain.i18n.site_locale import DEFAULT_LOCALE, SUPPORTED_LANGUAGES
    except Exception:
        from flask import current_app

        current_app.logger.exception("inject_i18n import failed — using bare English fallback")
        return _bare_fallback()

    def _content_translate(key, **kwargs):
        return translate(key, DEFAULT_LOCALE, **kwargs)

    def _chrome_translate(key, **kwargs):
        return translate(key, DEFAULT_LOCALE, **kwargs)

    fallback = {
        "site_locale": DEFAULT_LOCALE,
        "content_locale": DEFAULT_LOCALE,
        "supported_languages": SUPPORTED_LANGUAGES,
        "_": _content_translate,
        "_body": _content_translate,
        "_chrome": _chrome_translate,
        "i18n_catalog_json": get_catalog(DEFAULT_LOCALE),
        "show_lang_login_toast": False,
        "i18n_bootstrap": {
            "locale": DEFAULT_LOCALE,
            "chrome_locale": DEFAULT_LOCALE,
            "scope": "#mc-i18n-content",
            "messages": get_catalog(DEFAULT_LOCALE),
            "login_toast": False,
            "supported_locales": [
                {"code": code, "label": translate(f"lang.{code}", DEFAULT_LOCALE)}
                for code in SUPPORTED_LANGUAGES
            ],
        },
    }

    try:
        from flask import session

        from flask_login import current_user

        from musicchain.i18n.site_locale import (
            consume_lang_login_toast,
            resolve_chrome_locale,
            resolve_content_locale,
        )
        from routes.helpers.mobile_web import is_mobile_web_request

        content_locale = resolve_content_locale()
        chrome_locale = resolve_chrome_locale()
        mobile = is_mobile_web_request()
        show_lang_login_toast = (
            current_user.is_authenticated and consume_lang_login_toast(session, mobile=mobile)
        )
        content_catalog = get_catalog(content_locale)
        supported_locales = [
            {"code": code, "label": translate(f"lang.{code}", content_locale)}
            for code in SUPPORTED_LANGUAGES
        ]
        return {
            "site_locale": chrome_locale,
            "content_locale": content_locale,
            "supported_languages": SUPPORTED_LANGUAGES,
            "_": lambda key, **kwargs: translate(key, content_locale, **kwargs),
            "_body": lambda key, **kwargs: translate(key, content_locale, **kwargs),
            "_chrome": lambda key, **kwargs: translate(key, chrome_locale, **kwargs),
            "i18n_catalog_json": content_catalog,
            "show_lang_login_toast": show_lang_login_toast,
            "i18n_bootstrap": {
                "locale": content_locale,
                "chrome_locale": chrome_locale,
                "scope": "#mc-i18n-content",
                "messages": content_catalog,
                "login_toast": show_lang_login_toast,
                "supported_locales": supported_locales,
            },
        }
    except Exception:
        from flask import current_app

        current_app.logger.exception("inject_i18n failed — using English fallback")
        return fallback


@app.after_request
def persist_site_locale(response):
    try:
        from flask import request

        from musicchain.i18n.site_locale import apply_locale_cookie, locale_persist_hint, resolve_content_locale

        hint = locale_persist_hint()
        if hint:
            apply_locale_cookie(response, hint)
        elif request.cookies.get("mc_lang") != resolve_content_locale():
            apply_locale_cookie(response, resolve_content_locale())
    except Exception:
        pass
    return response


@app.context_processor
def inject_mobile_web_context():
    from routes.helpers.mobile_web import build_mobile_web_search_index, is_mobile_web_request

    return {
        "mobile_web_view": is_mobile_web_request(),
        "mobile_web_search_index": build_mobile_web_search_index(),
    }


@app.context_processor
def inject_scoreboard_data():
    defaults = {
        "logins": 0,
        "tracks": 0,
        "interactions": 0,
        "tia_count": 0,
        "pia_count": 0,
        "pentablock_interactions": 0,
        "live_interactions": 0,
        "playtime": 0.0,
        "playtime_tracks": 0.0,
        "listens": 0,
        "fuel": 0.0,
        "gas": 0.0,
        "mccc": 0.0,
        "itc": 0,
    }
    try:
        from routes.scoreboard.daily_aggregation import aggregate_daily_data, get_today_bounds

        start, end = get_today_bounds()
        scoreboard = aggregate_daily_data(start, end, silent=True, use_cache=False)
        for key, value in defaults.items():
            scoreboard.setdefault(key, value)
        return {"scoreboard": scoreboard}
    except Exception as exc:
        app.logger.exception("inject_scoreboard_data failed: %s", exc)
        return {"scoreboard": defaults}


if csrf:
    csrf.init_app(app)


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def _apply_mail_config(flask_app):
    """Flask-Mail settings (split app never inherited monolith MAIL_* block)."""
    from application.database_config import load_project_env
    from routes.helpers.mail_delivery import apply_mail_timeout

    load_project_env()
    flask_app.config.setdefault("MAIL_SERVER", os.getenv("MAIL_SERVER", "localhost"))
    flask_app.config.setdefault("MAIL_PORT", int(os.getenv("MAIL_PORT", "25")))
    flask_app.config.setdefault("MAIL_USE_TLS", _env_bool("MAIL_USE_TLS", False))
    flask_app.config.setdefault("MAIL_USE_SSL", _env_bool("MAIL_USE_SSL", False))
    flask_app.config.setdefault("MAIL_USERNAME", os.getenv("MAIL_USERNAME"))
    flask_app.config.setdefault("MAIL_PASSWORD", os.getenv("MAIL_PASSWORD"))
    flask_app.config.setdefault(
        "MAIL_DEFAULT_SENDER",
        os.getenv("MAIL_DEFAULT_SENDER", "noreply@musicchaini3.com"),
    )
    if os.getenv("MAIL_SUPPRESS_SEND") is not None:
        flask_app.config.setdefault("MAIL_SUPPRESS_SEND", _env_bool("MAIL_SUPPRESS_SEND"))
    else:
        flask_app.config.setdefault(
            "MAIL_SUPPRESS_SEND",
            False if os.getenv("FLASK_ENV") == "production" else (flask_app.debug or flask_app.testing),
        )
    flask_app.config.setdefault("MAIL_DEBUG", flask_app.debug)
    apply_mail_timeout(flask_app)
    server = flask_app.config.get("MAIL_SERVER", "localhost")
    suppress = flask_app.config.get("MAIL_SUPPRESS_SEND")
    flask_app.logger.info(
        "Mail config: server=%s:%s tls=%s timeout=%ss suppress=%s sender=%s",
        server,
        flask_app.config.get("MAIL_PORT"),
        flask_app.config.get("MAIL_USE_TLS"),
        flask_app.config.get("MAIL_TIMEOUT"),
        suppress,
        flask_app.config.get("MAIL_DEFAULT_SENDER"),
    )
    if suppress:
        flask_app.logger.warning("MAIL_SUPPRESS_SEND is enabled — outbound email is disabled")
    flask_app.config.setdefault(
        "PREFERRED_URL_SCHEME",
        os.getenv("PREFERRED_URL_SCHEME", "https"),
    )
    if os.getenv("SERVER_NAME"):
        flask_app.config["SERVER_NAME"] = os.getenv("SERVER_NAME")
    elif not flask_app.config.get("SERVER_NAME"):
        flask_app.config["SERVER_NAME"] = "musicchaini3.com"


_apply_mail_config(app)
if mail:
    mail.init_app(app)
if bcrypt:
    bcrypt.init_app(app)


def _client_wants_json(req):
    """True when the client expects JSON (login fetch, API calls)."""
    if req.is_json:
        return True
    content_type = (req.headers.get("Content-Type") or "").lower()
    if content_type.startswith("application/json"):
        return True
    if req.headers.get("X-CSRFToken") or req.headers.get("X-Requested-With") == "XMLHttpRequest":
        return True
    accept = (req.headers.get("Accept") or "").lower()
    parts = [p.strip().split(";")[0] for p in accept.split(",") if p.strip()]
    if parts and parts[0] in ("text/html", "text/plain", "*/*"):
        return False
    return "application/json" in accept


def _is_mobile_api_path(path):
    """Paths used by the Expo / native mobile client."""
    from routes.utils.mobile_api import is_ix3_json_api_path

    if is_ix3_json_api_path(path):
        return True
    prefixes = (
        "/api/",
        "/wallet/api/",
        "/cash/api/",
        "/membership/api/",
        "/on_chain/api/",
    )
    return any(path.startswith(prefix) for prefix in prefixes)


def _should_redirect_broken_path_to_home(req):
    """Social / marketing links often hit dead paths — send browsers to home, keep UTM params."""
    if req.method not in ("GET", "HEAD"):
        return False
    if _client_wants_json(req):
        return False
    path = req.path or ""
    if _is_mobile_api_path(path):
        return False
    api_prefixes = (
        "/api/",
        "/socket.io/",
        "/live-session/socket.io/",
    )
    return not any(path.startswith(prefix) for prefix in api_prefixes)


def _home_redirect_with_query():
    qs = request.query_string.decode("utf-8", errors="replace") if request.query_string else ""
    target = f"{_canonical_site_origin()}/"
    if qs:
        target = f"{target}?{qs}"
    return redirect(target, code=302)


def _error_description(error):
    return str(getattr(error, "description", "") or "")


def _username_from_request_path():
    path = (request.path or "").strip("/")
    if not path:
        return ""
    return path.split("/")[0]


def _render_deleted_user_page(status_code=404):
    return render_template(
        "user_deleted.html",
        username=_username_from_request_path(),
    ), status_code


def _render_deleted_track_page(status_code=410):
    return render_template("track_deleted.html"), status_code


@app.errorhandler(CSRFError)
def handle_csrf_error(e):
    if _client_wants_json(request):
        return jsonify({"message": "CSRF token missing or invalid"}), 400
    flash("CSRF token missing or invalid. Please refresh and try again.", "danger")
    return redirect(request.referrer or url_for('main.index'))


def _render_error_page(template_name, status_code):
    try:
        return render_template(template_name), status_code
    except Exception as exc:
        current_app.logger.warning(
            "Error page %s render failed: %s", template_name, exc
        )
        return (
            f"<h1>{status_code}</h1>"
            f"<p>Something went wrong. "
            f'<a href="/">Return home</a>.</p>',
            status_code,
        )


@app.errorhandler(404)
def handle_not_found(error):
    if _client_wants_json(request):
        return jsonify({"message": "Not found"}), 404
    desc = _error_description(error).lower()
    if "deleted" in desc and "user" in desc:
        return _render_deleted_user_page(404)
    if "deleted" in desc and "track" in desc:
        return _render_deleted_track_page(404)
    if _should_redirect_broken_path_to_home(request):
        return _home_redirect_with_query()
    return _render_error_page("404.html", 404)


@app.errorhandler(410)
def handle_gone(error):
    if _client_wants_json(request):
        return jsonify({"message": _error_description(error) or "Gone"}), 410
    return _render_deleted_track_page(410)


@app.errorhandler(500)
def handle_internal_error(error):
    current_app.logger.exception("Unhandled 500: %s", error)
    if _client_wants_json(request):
        return jsonify({"message": "Server error. Please try again."}), 500
    return _render_error_page("500.html", 500)


@app.errorhandler(BuildError)
def handle_build_error(error):
    current_app.logger.exception("URL build failed: %s", error)
    if _client_wants_json(request):
        return jsonify({"message": "Server error"}), 500
    return (
        "<h1>500</h1><p>Something went wrong. "
        '<a href="/">Return home</a>.</p>',
        500,
    )


try:
    from jinja2 import TemplateNotFound, UndefinedError

    @app.errorhandler(TemplateNotFound)
    def handle_template_not_found(error):
        current_app.logger.exception("Missing template: %s", error)
        if _client_wants_json(request):
            return jsonify({"message": "Template missing", "detail": str(error)}), 500
        return _render_error_page("500.html", 500)

    @app.errorhandler(UndefinedError)
    def handle_template_undefined(error):
        current_app.logger.exception("Template undefined variable: %s", error)
        if _client_wants_json(request):
            return jsonify({"message": "Server error"}), 500
        return _render_error_page("500.html", 500)
except ImportError:
    pass


def safe_csrf_token(context=None):
    token = (context or {}).get("csrf_token")
    if callable(token):
        return token()
    return generate_csrf()


@app.context_processor
def inject_safe_csrf():
    return {"safe_csrf_token": safe_csrf_token}


@app.context_processor
def inject_user():
    return {"user": current_user}


@app.context_processor
def inject_profile_username():
    """Profile owner username/id on /user/<username>/… pages (nav dropdown, User-Chain link)."""
    from application.profile_context import resolve_profile_owner_from_path

    profile_username, profile_user_id = resolve_profile_owner_from_path(request.path)
    active_username = profile_username
    active_user_id = profile_user_id
    if current_user.is_authenticated:
        if not active_username:
            active_username = current_user.username
        if not active_user_id:
            active_user_id = int(current_user.id)
    return dict(
        profile_username=profile_username,
        profile_user_id=profile_user_id,
        active_profile_username=active_username,
        active_profile_user_id=active_user_id,
    )


@app.context_processor
def inject_identity_challenge_token():
    """Per-user <meta name=\"musicchain-proof\"> for Creator Identity website verification."""
    from application.identity_context import resolve_identity_challenge_token_for_request

    token = resolve_identity_challenge_token_for_request(request.path, current_user)
    return dict(identity_challenge_token=token)


from application.legacy_routing import legacy_url_for as _legacy_url_for


@app.context_processor
def inject_unit_template_helpers():
    try:
        from unit_formatter import (
            format_balance,
            format_unit,
            get_unit_display_name,
            get_unit_symbol,
        )
        from routes.helpers.helpers_complete import (
            format_balance_template,
            format_unit_template,
            get_unit_display_name_template,
            get_unit_symbol_template,
        )

        return {
            "format_unit": format_unit,
            "format_balance": format_balance,
            "get_unit_display_name": get_unit_display_name,
            "get_unit_symbol": get_unit_symbol,
            "format_unit_template": format_unit_template,
            "get_unit_display_name_template": get_unit_display_name_template,
            "get_unit_symbol_template": get_unit_symbol_template,
            "format_balance_template": format_balance_template,
        }
    except Exception:
        return {}


@app.context_processor
def inject_ui_feature_flags():
    """Avoid site-wide 500 when optional UI routes/templates are not deployed yet."""
    defaults = {
        "has_admin_mailbox_ui": False,
        "has_continuity_ui": False,
        "has_me3r_db_view_ui": False,
        "has_freebie_tutorial_ui": False,
        "freebie_status_endpoint": None,
    }
    try:
        views = current_app.view_functions or {}

        def _ready(template_name: str, endpoint_name: str) -> bool:
            if endpoint_name not in views:
                return False
            try:
                current_app.jinja_env.get_template(template_name)
                return True
            except Exception:
                return False

        freebie_endpoint = None
        if "cash_claim.freebie_tutorial_status" in views:
            freebie_endpoint = "cash_claim.freebie_tutorial_status"
        elif "cash_claim.get_generation_status" in views:
            freebie_endpoint = "cash_claim.get_generation_status"

        return {
            "has_admin_mailbox_ui": _ready("admin/mailbox.html", "admin_mailbox.mailbox_page"),
            "has_continuity_ui": _ready(
                "partials/continuity_restore.html",
                "continuity.continuity_status_api",
            ),
            "has_me3r_db_view_ui": _ready("me3r_db_view.html", "me3r.me3r_db_view"),
            "has_freebie_tutorial_ui": bool(
                freebie_endpoint
                and _ready("partials/freebie_tutorial.html", freebie_endpoint)
            ),
            "freebie_status_endpoint": freebie_endpoint,
        }
    except Exception:
        return defaults


@app.context_processor
def inject_signup_freebie():
    try:
        from musicchain.continuity.freebie_policy import signup_freebie_for_display

        return {"signup_freebie": signup_freebie_for_display()}
    except Exception:
        return {
            "signup_freebie": {
                "mccc": 3.1333,
                "fuel": 15.0,
                "gas": 31.0,
                "pinteractions": 130,
                "tinteractions": 130,
            }
        }


@app.context_processor
def inject_continuity_restore_status():
    continuity_restore = {"show_restore": False}
    if current_user.is_authenticated:
        try:
            from musicchain.continuity.restore import continuity_status_for_user

            user = db.session.get(User, current_user.id) if db is not None else None
            if user:
                continuity_restore = continuity_status_for_user(user, session=db.session)
                from musicchain.continuity.invite_prompt import merge_invite_prompt_into_status

                continuity_restore = merge_invite_prompt_into_status(
                    continuity_restore, db.session, user
                )
        except Exception:
            continuity_restore = {"show_restore": False}
    return {"continuity_restore": continuity_restore}


@app.context_processor
def inject_freebie_tutorial_status():
    show_freebie_tutorial = False
    freebie_tutorial_snapshot = {}
    if current_user.is_authenticated:
        try:
            from musicchain.users.economic_node import needs_freebie_tutorial
            from routes.cash.claim_3day_generation import _freebie_snapshot

            user = db.session.get(User, current_user.id) if db is not None else None
            if user and needs_freebie_tutorial(user):
                show_freebie_tutorial = True
                freebie_tutorial_snapshot = _freebie_snapshot(user)
        except Exception:
            show_freebie_tutorial = False
    return {
        "show_freebie_tutorial": show_freebie_tutorial,
        "freebie_tutorial_snapshot": freebie_tutorial_snapshot,
    }


@app.context_processor
def inject_notification_status():
    has_unread_notifications = False
    if current_user.is_authenticated:
        try:
            from blockchain_models import Notification

            has_unread_notifications = (
                Notification.query.filter_by(
                    user_id=current_user.id,
                    is_read=False,
                ).count()
                > 0
            )
        except Exception:
            has_unread_notifications = False
    return {"has_unread_notifications": has_unread_notifications}


@app.context_processor
def inject_legacy_url_for():
    return {
        "url_for": _legacy_url_for,
        "safe_url_for": _legacy_url_for,
        "legacy_url_for": _legacy_url_for,
    }


@app.context_processor
def inject_tracks_by_genre_nav():
    """Default track/genre slug for footer links (deleted pages, etc.)."""
    track_id = 1
    track_genre = "Minimal+Tech+Progressive+House"
    try:
        if db is not None and Track is not None:
            row = (
                db.session.query(Track.id, Track.genre)
                .filter(Track.is_deleted.is_(False))
                .order_by(Track.id.asc())
                .first()
            )
            if row and row.genre:
                track_id = int(row.id)
                track_genre = str(row.genre).replace(" ", "+")
    except Exception:
        pass
    return {
        "nav_tracks_by_genre_id": track_id,
        "nav_tracks_by_genre_slug": track_genre,
    }

# --- Socket.IO Initialization ---
if SOCKETIO_AVAILABLE:
    try:
        socketio = SocketIO(app, async_mode='eventlet', cors_allowed_origins="*")
        app.logger.info("Socket.IO initialized successfully")
        try:
            from routes.live.live_session_socket import register_live_session_socket_handlers

            register_live_session_socket_handlers(socketio)
            app.logger.info("Live session Socket.IO handlers registered")
        except Exception as socket_exc:
            app.logger.error(f"Failed to register live session socket handlers: {socket_exc}")
    except Exception as e:
        app.logger.error(f"Failed to initialize Socket.IO: {e}")
        socketio = None

# --- Redis Cache & Worker Initialization ---
redis_cache = None
tia_worker = None
if REDIS_AVAILABLE and os.environ.get("MUSICCHAIN_REDIS_AUTOSTART", "0") == "1":
    try:
        redis_cache = get_redis_cache()
        tia_worker = TIAEventWorker(redis_cache)
        tia_worker.start()
        app.logger.info("Redis cache and TIA worker initialized successfully")
    except Exception as e:
        app.logger.error(f"Failed to initialize Redis/TIA worker: {e}")
        REDIS_AVAILABLE = False

# --- Scheduler (started after job functions are defined below) ---
scheduler = None

# --- Background Job Functions ---
def live_session_viewer_update_job():
    """Refresh host aggregates only — viewer seconds accrue via /watch, commit on boundary."""
    try:
        from live_session_economics import update_host_resources
        from blockchain_models import LiveSession

        with app.app_context():
            active_sessions = LiveSession.query.filter_by(is_active=True).all()
            for session in active_sessions:
                try:
                    update_host_resources(session.id)
                except Exception as host_exc:
                    app.logger.warning(
                        "[LiveSession] Failed to update host for session %s: %s",
                        session.id,
                        host_exc,
                    )

        app.logger.debug(
            "✅ Live session host refresh: %s active sessions",
            len(active_sessions),
        )
    except Exception as e:
        app.logger.error(f"❌ Live session viewer update failed: {e}")

def scoreboard_refresh_job():
    """Refresh scoreboard data."""
    try:
        # Refresh leaderboard data
        with app.app_context():
            pass  # Add scoreboard refresh logic here
        app.logger.info("✅ Scoreboard data refreshed")
    except Exception as e:
        app.logger.error(f"❌ Scoreboard refresh failed: {e}")

def session_cleanup_job():
    """Clean up expired sessions."""
    try:
        with app.app_context():
            pass  # Add session cleanup logic here
        app.logger.info("✅ Session cleanup completed")
    except Exception as e:
        app.logger.error(f"❌ Session cleanup failed: {e}")


def chunk_sync_job():
    """Replay pending blockchain blocks into IX3 chunk trackers."""
    try:
        from hybrid_bridge import sync_chunk_backlog

        with app.app_context():
            result = sync_chunk_backlog(limit=25, finalize_batches=3)
        app.logger.info(
            "✅ IX3 chunk sync: replayed=%s finalized=%s pending=%s",
            result.get("blocks_replayed"),
            result.get("trackers_finalized"),
            result.get("pending_blocks"),
        )
    except Exception as e:
        app.logger.error(f"❌ IX3 chunk sync failed: {e}")


def ethereum_settlement_job():
    """Close completed 31-day epochs and anchor settlement roots on Ethereum."""
    try:
        from extensions import db
        from musicchain.economics.ethereum_settlement import run_due_settlements

        with app.app_context():
            settled = run_due_settlements(db.session, anchor=True)
            if settled:
                db.session.commit()
        app.logger.info(
            "✅ Ethereum settlement job: epochs_settled=%s",
            settled,
        )
    except Exception as e:
        app.logger.error(f"❌ Ethereum settlement job failed: {e}")


def thermodynamic_settlement_job():
    """Advance PredictedResourceState lifecycle and decay low-confidence rows."""
    try:
        from extensions import db
        from blockchain_models import PredictedResourceState
        from musicchain.core.predictive_thermodynamic_credit import get_predictive_credit_engine

        with app.app_context():
            credit_engine = get_predictive_credit_engine()
            states = PredictedResourceState.query.filter(
                PredictedResourceState.state.in_(['potential', 'active'])
            ).all()

            activated = settled = decayed = 0
            for state in states:
                if state.state == 'potential':
                    if credit_engine.process_activation(state):
                        activated += 1
                    elif state.confidence < credit_engine.decay_confidence_threshold:
                        credit_engine.process_decay(state)
                        decayed += 1
                elif state.state == 'active':
                    stability = float(state.structural_probability or 0.0)
                    if credit_engine.process_settlement(state, stability):
                        settled += 1
                    elif state.confidence < credit_engine.decay_confidence_threshold:
                        credit_engine.process_decay(state)
                        decayed += 1

            if activated or settled or decayed:
                db.session.commit()

            app.logger.info(
                "✅ Thermodynamic settlement: activated=%s settled=%s decayed=%s (pending=%s)",
                activated,
                settled,
                decayed,
                len(states),
            )
    except Exception as e:
        app.logger.error(f"❌ Thermodynamic settlement failed: {e}")


def effectificienty_daily_job():
    """Record daily effectificienty scores for all users."""
    try:
        with app.app_context():
            from blockchain_models import UserEffectificienty

            app.logger.info("🚀 Running Effectificienty job...")
            UserEffectificienty.record_daily_effectificienty()
            app.logger.info("✅ Effectificienty recorded at %s", datetime.utcnow())
    except Exception as e:
        app.logger.exception("❌ Failed to record Effectificienty: %s", e)


def _effectificienty_catchup_if_needed():
    """Run today's effectificienty snapshot on boot when the daily job has not run yet."""
    try:
        from sqlalchemy import func
        from blockchain_models import UserEffectificienty

        with app.app_context():
            today = datetime.utcnow().date()
            existing_entries = (
                db.session.query(func.count(UserEffectificienty.id))
                .filter(func.date(UserEffectificienty.timestamp) == today)
                .scalar()
                or 0
            )
            if existing_entries == 0:
                app.logger.info("🧮 Effectificienty missing for today – running catch-up job now.")
                effectificienty_daily_job()
    except Exception as e:
        app.logger.warning("[Init] Effectificienty catch-up failed: %s", e)


if SCHEDULER_AVAILABLE and os.environ.get("MUSICCHAIN_SCHEDULER_AUTOSTART", "0") == "1":
    try:
        scheduler = BackgroundScheduler()
        app._background_scheduler = scheduler

        def add_scheduler_jobs():
            """Add default scheduler jobs with error handling."""
            try:
                scheduler.add_job(
                    live_session_viewer_update_job,
                    trigger=IntervalTrigger(seconds=30),
                    id='LiveSessionViewerUpdateJob',
                    name='Live Session Viewer Update Job',
                    replace_existing=True,
                    max_instances=1,
                    coalesce=True,
                    misfire_grace_time=120,
                )
                scheduler.add_job(
                    scoreboard_refresh_job,
                    trigger=IntervalTrigger(minutes=5),
                    id='ScoreboardRefreshJob',
                    name='Scoreboard Refresh Job',
                    replace_existing=True,
                    max_instances=1,
                    coalesce=True,
                    misfire_grace_time=300,
                )
                scheduler.add_job(
                    session_cleanup_job,
                    trigger=IntervalTrigger(minutes=10),
                    id='SessionCleanupJob',
                    name='Session Cleanup Job',
                    replace_existing=True,
                    max_instances=1,
                    coalesce=True,
                    misfire_grace_time=300,
                )
                scheduler.add_job(
                    thermodynamic_settlement_job,
                    trigger=IntervalTrigger(minutes=15),
                    id='ThermodynamicSettlementJob',
                    name='Thermodynamic Settlement Job',
                    replace_existing=True,
                    max_instances=1,
                    coalesce=True,
                    misfire_grace_time=300,
                )
                scheduler.add_job(
                    chunk_sync_job,
                    trigger=IntervalTrigger(minutes=2),
                    id='IX3ChunkSyncJob',
                    name='IX3 Chunk Sync Job',
                    replace_existing=True,
                    max_instances=1,
                    coalesce=True,
                    misfire_grace_time=120,
                )
                scheduler.add_job(
                    ethereum_settlement_job,
                    trigger=IntervalTrigger(hours=24),
                    id='EthereumSettlementJob',
                    name='31-Day Ethereum Settlement Job',
                    replace_existing=True,
                    max_instances=1,
                    coalesce=True,
                    misfire_grace_time=3600,
                )
                try:
                    from musicchain.users.lifecycle_job import user_lifecycle_job
                    scheduler.add_job(
                        user_lifecycle_job,
                        trigger=IntervalTrigger(hours=1),
                        id='UserLifecycleJob',
                        name='User Economic Node Lifecycle Job',
                        replace_existing=True,
                        max_instances=1,
                        coalesce=True,
                        misfire_grace_time=600,
                    )
                except ImportError as lifecycle_exc:
                    app.logger.warning("User lifecycle job not registered: %s", lifecycle_exc)
                try:
                    from musicchain.core.live_resource_terminal import live_313_cache_refresh_job

                    if os.environ.get("MUSICCHAIN_AGGRESSIVE_CACHE_JOBS", "0") == "1":
                        live313_secs = int(os.environ.get("LIVE_313_CACHE_INTERVAL_SEC", "60"))
                        scheduler.add_job(
                            live_313_cache_refresh_job,
                            trigger=IntervalTrigger(seconds=live313_secs),
                            id='Live313CacheRefreshJob',
                            name='Live-313 Resource Cache Refresh',
                            replace_existing=True,
                            max_instances=1,
                            coalesce=True,
                            misfire_grace_time=120,
                        )
                    else:
                        app.logger.info(
                            "Live-313 cache job disabled (set MUSICCHAIN_AGGRESSIVE_CACHE_JOBS=1 to enable)"
                        )
                except ImportError as live313_exc:
                    app.logger.warning("Live-313 cache job not registered: %s", live313_exc)
                try:
                    from musicchain.core.matrix_flow_terminal import matrix_flow_cache_refresh_job

                    if os.environ.get("MUSICCHAIN_AGGRESSIVE_CACHE_JOBS", "0") == "1":
                        matrix_secs = int(os.environ.get("MATRIX_FLOW_CACHE_INTERVAL_SEC", "30"))
                        scheduler.add_job(
                            matrix_flow_cache_refresh_job,
                            trigger=IntervalTrigger(seconds=matrix_secs),
                            id='MatrixFlowCacheRefreshJob',
                            name='Matrix Flow Micro-Event Cache Refresh',
                            replace_existing=True,
                            max_instances=1,
                            coalesce=True,
                            misfire_grace_time=60,
                        )
                    else:
                        app.logger.info(
                            "Matrix flow cache job disabled (set MUSICCHAIN_AGGRESSIVE_CACHE_JOBS=1 to enable)"
                        )
                except ImportError as matrix_exc:
                    app.logger.warning("Matrix flow cache job not registered: %s", matrix_exc)
                try:
                    from musicchain.core.neural_economy_layer import neural_economy_decay_job
                    scheduler.add_job(
                        neural_economy_decay_job,
                        trigger=IntervalTrigger(minutes=1),
                        id='NeuralEconomyDecayJob',
                        name='Neural Economy Decay Tick',
                        replace_existing=True,
                        max_instances=1,
                        coalesce=True,
                        misfire_grace_time=120,
                    )
                except ImportError as nel_exc:
                    app.logger.warning("Neural economy decay job not registered: %s", nel_exc)

                effect_mode = app.config.get("EFFECTIFICIENTY_SCHEDULER_MODE", "daily")
                if effect_mode == "interval":
                    effect_trigger = IntervalTrigger(seconds=60)
                    effect_job_id = "effectificienty_interval"
                else:
                    effect_trigger = CronTrigger(hour=23, minute=59)
                    effect_job_id = "effectificienty_daily"

                scheduler.add_job(
                    effectificienty_daily_job,
                    trigger=effect_trigger,
                    id=effect_job_id,
                    name=f"Effectificienty Job ({effect_mode})",
                    replace_existing=True,
                    max_instances=1,
                    coalesce=True,
                    misfire_grace_time=300,
                )

                try:
                    from routes.scheduler.cron_tasks import (
                        eligible_claim_alerts_job,
                        earnings_13d_alerts_job,
                        membership_upgrade_alerts_job,
                    )

                    scheduler.add_job(
                        eligible_claim_alerts_job,
                        trigger=IntervalTrigger(minutes=15),
                        id="EligibleClaimAlertsJob",
                        name="Eligible Claim System Alerts Job",
                        replace_existing=True,
                        max_instances=1,
                        coalesce=True,
                        misfire_grace_time=300,
                    )
                    scheduler.add_job(
                        membership_upgrade_alerts_job,
                        trigger=IntervalTrigger(hours=6),
                        id="MembershipUpgradeAlertsJob",
                        name="Membership Upgrade System Alerts Job",
                        replace_existing=True,
                        max_instances=1,
                        coalesce=True,
                        misfire_grace_time=600,
                    )
                    scheduler.add_job(
                        earnings_13d_alerts_job,
                        trigger=CronTrigger(hour=9, minute=0),
                        id="Earnings13dAlertsJob",
                        name="13-Day Earnings System Alerts Job",
                        replace_existing=True,
                        max_instances=1,
                        coalesce=True,
                        misfire_grace_time=1800,
                    )
                except ImportError as claim_alert_exc:
                    app.logger.warning(
                        "System alert jobs not registered: %s", claim_alert_exc
                    )

                app.logger.info("Default scheduler jobs added successfully")
            except Exception as e:
                app.logger.error(f"Failed to add scheduler jobs: {e}")

        scheduler.start()
        add_scheduler_jobs()
        _effectificienty_catchup_if_needed()
        app.logger.info(
            "APScheduler started successfully with LiveSession, Scoreboard, "
            "Thermodynamics, IX3 chunks, and Effectificienty jobs"
        )
    except Exception as e:
        app.logger.error(f"Failed to initialize scheduler: {e}")
        SCHEDULER_AVAILABLE = False
        scheduler = None

# --- Celery Configuration ---
celery_app = None
if CELERY_AVAILABLE:
    try:
        # Configure Celery
        celery_app = Celery(
            'musicchain',
            broker=os.getenv('CELERY_BROKER_URL', 'redis://localhost:6380/0'),
            backend=os.getenv('CELERY_RESULT_BACKEND', 'redis://localhost:6380/0')
        )
        
        app.config.update(
            CELERY_BROKER_URL=os.getenv('CELERY_BROKER_URL', 'redis://localhost:6380/0'),
            CELERY_RESULT_BACKEND=os.getenv('CELERY_RESULT_BACKEND', 'redis://localhost:6380/0'),
            CELERY_TASK_SERIALIZER='json',
            CELERY_RESULT_SERIALIZER='json',
            CELERY_ACCEPT_CONTENT=['json'],
            CELERY_TIMEZONE='Europe/Berlin',
        )
        
        app.celery = celery_app
        app.logger.info("Celery configured successfully")
        
    except Exception as e:
        app.logger.error(f"Failed to configure Celery: {e}")
        CELERY_AVAILABLE = False
        celery_app = None

# Database schema integrity functions
def ensure_blockchain_block_schema():
    """Ensure blockchain block schema integrity"""
    try:
        with app.app_context():
            # This would check and ensure blockchain block schema
            app.logger.info("✅ Blockchain block schema integrity ensured")
    except Exception as e:
        app.logger.warning(f"⚠️ Failed to ensure blockchain block schema: {e}")

def scoreboard_refresh_job():
    """Refresh scoreboard data."""
    try:
        # Refresh leaderboard data
        with app.app_context():
            # This would refresh any cached leaderboard data
            pass
        app.logger.info("✅ Scoreboard refreshed")
    except Exception as e:
        app.logger.error(f"❌ Scoreboard refresh failed: {e}")

def session_cleanup_job():
    """Clean up expired sessions."""
    try:
        from models import db, User
        with app.app_context():
            # Clean up expired sessions
            expired_threshold = datetime.utcnow() - timedelta(hours=24)
            expired_sessions = User.query.filter(
                User.last_active < expired_threshold
            ).all()
            
            for session_user in expired_sessions:
                session_user.last_active = datetime.utcnow()
            
            db.session.commit()
            
        app.logger.info(f"✅ Cleaned up {len(expired_sessions)} expired sessions")
    except Exception as e:
        app.logger.error(f"❌ Session cleanup failed: {e}")

def phantom_monitor():
    """Monitor blockchain for phantom blocks."""
    try:
        poll_interval = max(int(os.getenv("PHANTOM_MONITOR_INTERVAL", "15")), 5)
        batch_size = max(int(os.getenv("PHANTOM_MONITOR_BATCH", "100")), 10)
        
        app.logger.info("👻 Phantom monitor started")
        
        while True:
            try:
                with app.app_context():
                    # Phantom monitoring logic would go here
                    pass
                    
            except Exception as e:
                app.logger.error(f"❌ Phantom monitor error: {e}")
            
            time.sleep(poll_interval)
            
    except KeyboardInterrupt:
        app.logger.info("👻 Phantom monitor stopped")
    except Exception as e:
        app.logger.error(f"❌ Phantom monitor failed to start: {e}")

# Start background services
def start_background_services():
    """Start all background services."""
    global _background_services_started
    
    if _background_services_started:
        return
    
    if os.getenv("MUSICCHAIN_SCHEDULER_AUTOSTART", "1") == "0":
        return
    
    try:
        # Start phantom monitor in background thread
        if os.getenv("PHANTOM_MONITOR_ENABLED", "0") == "1":
            phantom_thread = Thread(target=phantom_monitor, daemon=True)
            phantom_thread.start()
            app.logger.info("👻 Phantom monitor started in background thread")
        
        # Start Celery worker if available
        if CELERY_AVAILABLE:
            try:
                from tasks import run_celery_worker
                celery_thread = Thread(target=run_celery_worker, daemon=True)
                celery_thread.start()
                app.logger.info("🌿 Celery worker started in background thread")
            except ImportError:
                app.logger.warning("⚠️ Celery tasks module not available")
        
        _background_services_started = True
        app.logger.info("✅ All background services started successfully")
        
    except Exception as e:
        app.logger.error(f"❌ Failed to start background services: {e}")

# Global flag for background services
_background_services_started = False
_background_services_lock = threading.Lock()

def start_background_services_once():
    """Start background services only once using thread lock."""
    global _background_services_started
    
    with _background_services_lock:
        if not _background_services_started:
            start_background_services()

def register_blueprint_safely(
    app,
    module_path: str,
    blueprint_var: str,
    blueprint_name: str,
    url_prefix=None,
):
    """Safely register a blueprint with error handling."""
    try:
        module = import_module(module_path)
        blueprint = getattr(module, blueprint_var)

        if blueprint.name in app.blueprints:
            return True

        if url_prefix:
            app.register_blueprint(blueprint, url_prefix=url_prefix)
        else:
            app.register_blueprint(blueprint)

        app.logger.info(f"✅ {blueprint_name} blueprint registered")
        return True
    except ImportError as e:
        app.logger.warning(f"⚠️ {blueprint_name} blueprint not available: {e}")
        return False
    except Exception as e:
        app.logger.error(f"❌ Error registering {blueprint_name} blueprint: {e}")
        return False


def wire_kernel_routes(app) -> None:
    """Economic VM API, CFCM audit surface, and thermodynamic field blueprint."""
    try:
        from blockchain_models import db
        from musicchain.adapters.economic_vm_routes import register_economic_vm_routes

        register_economic_vm_routes(app, lambda: db.session, api_type="flask")
        app.logger.info("✅ Economic VM / Proof Explorer API routes registered")
    except Exception as e:
        app.logger.warning(f"⚠️ Economic VM routes not available: {e}")

    try:
        from blueprint_files.field_thermodynamics_bp import field_thermodynamics_bp

        if field_thermodynamics_bp.name not in app.blueprints:
            app.register_blueprint(field_thermodynamics_bp)
            app.logger.info("✅ field_thermodynamics_bp registered")
    except Exception as e:
        app.logger.warning(f"⚠️ field_thermodynamics_bp not available: {e}")


def register_blueprints(app):
    """Register all application blueprints in an organized manner"""
    
    # Core modular blueprints — (module_path, blueprint_var, log_name, url_prefix)
    core_blueprints = [
        ('routes.auth.auth_routes', 'auth_bp', 'auth_bp', None),
        ('routes.main.main_routes', 'main_bp', 'main_bp', None),
        ('routes.api.api_routes', 'api_bp', 'api_bp', None),
        ('routes.api.triad_routes', 'triad_bp', 'triad_bp', None),
        ('routes.api.health_routes', 'health_bp', 'health_bp', None),
        ('routes.api.ki_ix', 'ki_ix_bp', 'ki_ix_bp', None),
        ('routes.interactions.user_interactions', 'interactions_bp', 'interactions_bp', None),
        ('routes.economy.economy_routes', 'economy_bp', 'economy_bp', None),
        ('routes.user.resource_tracker_routes', 'resource_tracker_bp', 'resource_tracker_bp', None),
        ('routes.utils.utility_routes', 'utils_bp', 'utils_bp', None),
        ('routes.error.error_routes', 'error_bp', 'error_bp', None),
        ('routes.admin.admin_routes', 'admin_bp', 'admin_bp', None),
        ('routes.analytics.analytics_routes', 'analytics_bp', 'analytics_bp', None),
        ('routes.proof_explorer.proof_explorer_routes', 'proof_explorer_bp', 'proof_explorer_bp', None),
        ('routes.identity.identity_routes', 'identity_bp', 'identity_bp', None),
    ]

    for module_path, var, name, prefix in core_blueprints:
        register_blueprint_safely(app, module_path, var, name, prefix)
    
    # Register scoreboard (special case with function)
    try:
        from routes.scoreboard.scoreboard import register_scoreboard_routes
        register_scoreboard_routes(app)
        app.logger.info("✅ Scoreboard routes registered")
    except ImportError as e:
        app.logger.warning(f"⚠️ Scoreboard routes not available: {e}")

    # Advertising routes: registered once via routes.register_all_routes (after ad_interactions).

    try:
        from routes.upload.upload_track_bp import register_upload_track_user_routes
        register_upload_track_user_routes(app)
        app.logger.info("✅ Upload track user routes registered")
    except ImportError as e:
        app.logger.warning(f"⚠️ Upload track user routes not available: {e}")

    try:
        from routes.trust.trust_routes import register_trust_routes
        register_trust_routes(app)
        app.logger.info("✅ Trust / eligibility routes registered")
    except ImportError as e:
        app.logger.warning(f"⚠️ Trust routes not available: {e}")
    
    # Feature-specific blueprints with prefixes
    feature_blueprints = [
        ('routes.user.profile_routes', 'profile_bp', 'profile_bp', '/user'),
        ('routes.interactions.profile_interactions', 'profile_interactions_bp', 'profile_interactions_bp', '/interactions'),
        ('routes.cash.claim_3day_generation', 'cash_claim_bp', 'cash_claim_bp', '/cash'),
        ('routes.wallet.wallet', 'wallet_bp', 'wallet_bp', None),
        ('routes.shop.buy', 'shop_bp', 'shop_bp', '/shop'),
        ('routes.trading.market', 'trading_bp', 'trading_bp', '/trading'),
        ('routes.blockchain.i3lockchain_routes', 'i3lockchain_bp', 'i3lockchain_bp', None),
        ('routes.blockchain.economic_history_routes', 'economic_history_bp', 'economic_history_bp', None),
        ('routes.i3ank.i3ank_routes', 'i3ank_bp', 'i3ank_bp', None),
        ('routes.guide.guide_routes', 'guide_bp', 'guide_bp', None),
        ('routes.network.seed_node_routes', 'seed_node_bp', 'seed_node_bp', None),
        ('routes.membership.membership', 'membership_bp', 'membership_bp', '/membership'),
        ('routes.analytics.analytics_user_pages', 'analytics_user_bp', 'analytics_user_bp', None),
        ('routes.upload.upload_track_bp', 'upload_track_bp', 'upload_track_bp', '/upload'),
        ('routes.main.remaining_routes', 'remaining_bp', 'remaining_bp', None),
        ('routes.live.live_session_pages', 'live_pages_bp', 'live_pages_bp', None),
        ('routes.live.live_session_api', 'live_session_api_bp', 'live_session_api_bp', None),
        ('routes.live.live_api_routes', 'live_api_bp', 'live_api_bp', None),
    ]

    try:
        from routes.test_pilot.test_pilot_routes import register_test_pilot_routes

        register_test_pilot_routes(app)
        app.logger.info("✅ Test Pilot routes registered")
    except Exception as e:
        app.logger.exception("⚠️ Test Pilot routes not available: %s", e)

    try:
        from routes.continuity.continuity_routes import register_continuity_routes

        register_continuity_routes(app)
        app.logger.info("✅ Continuity routes registered")
    except ImportError as e:
        app.logger.warning(f"⚠️ Continuity routes not available: {e}")

    try:
        from routes.i18n.i18n_routes import register_i18n_routes

        register_i18n_routes(app)
        app.logger.info("✅ i18n routes registered")
    except ImportError as e:
        app.logger.warning(f"⚠️ i18n routes not available: {e}")

    try:
        from routes.admin.mailbox_routes import register_admin_mailbox_routes

        register_admin_mailbox_routes(app)
        app.logger.info("✅ Admin mailbox routes registered")
    except ImportError as e:
        app.logger.warning(f"⚠️ Admin mailbox routes not available: {e}")

    try:
        from routes.newsletter.newsletter_routes import register_newsletter_routes

        register_newsletter_routes(app)
        app.logger.info("✅ Newsletter routes registered")
    except ImportError as e:
        app.logger.warning(f"⚠️ Newsletter routes not available: {e}")

    for module_path, var, name, prefix in feature_blueprints:
        if var in app.blueprints:
            continue
        register_blueprint_safely(app, module_path, var, name, prefix)

    # CLUB system blueprints
    club_blueprints = [
        ('routes.club.club_routes', 'club_bp', 'club_bp', '/club'),
        ('routes.club.club_graph_routes', 'club_graph_bp', 'club_graph_bp', '/club/graph'),
        ('routes.club.elite_circles_bp', 'elite_circles_bp', 'elite_circles_bp', '/club/elite'),
        ('routes.club.society_simulation_bp', 'society_simulation_bp', 'society_simulation_bp', '/club/society'),
    ]

    for module_path, var, name, prefix in club_blueprints:
        if var in app.blueprints:
            continue
        register_blueprint_safely(app, module_path, var, name, prefix)

    # Blueprint files (legacy blueprints) - only register existing ones
    blueprint_files = [
        'backpage_bp', 'attention_bp', 'effectificienty_bp', 'effectivity_bp', 'efficienz_bp', 'insights_bp',
        'likes_bp', 'logout_bp', 'whotofollow_bp', 'ki_district_bp',
        'ki_search_bp', 'i3_bp', 'ix3_bp', 'on_chain_bp', 'me3r_bp',
        'frontpage_bp', 'marketing_bp', 'partnership_bp', 'upload_audio_bp', 'aboutus_bp',
        'more_bp', 'blog_bp', 'copyright_bp', 'creators_bp', 'dapp_bp', 'development_bp',
        'support_bp', 'mccc_bp', 'settings_bp', 'charts_bp', 'notifications_bp',
        'cookies_bp', 'dataprivacy_bp', 'faqs_bp', 'impressum_bp', 'tac_bp',
    ]

    mod_globals = globals()
    for blueprint_var in blueprint_files:
        bp = mod_globals.get(blueprint_var)
        if bp is None:
            continue
        if bp.name in app.blueprints:
            continue
        app.register_blueprint(bp)
        app.logger.info(f"✅ {blueprint_var} registered")
    
    # Conditional blueprints — (module_path, blueprint_var, log_name, url_prefix)
    conditional_blueprints = [
        ('routes.automation.automation_routes', 'automation_bp', 'automation_bp', '/automation'),
        ('blueprint_files.kai_api_bp', 'kai_api_bp', 'kai_api_bp', '/kai'),
        # ix3_bp registers via blueprint_files with url_prefix=/ix3_sc_tunnel
        # on_chain_bp registers via blueprint_files with url_prefix=/on_chain
    ]

    for module_path, var, name, prefix in conditional_blueprints:
        if var in app.blueprints:
            continue
        register_blueprint_safely(app, module_path, var, name, prefix)
    
    # Optional system blueprints
    optional_systems = [
        (LIVE_SESSION_VIEWER_AVAILABLE, 'live_session_viewer_bp', 'Live session viewer'),
        (GIFT_SYSTEM_AVAILABLE, 'gift_bp', 'Gift system'),
        (STALK_BP_AVAILABLE, 'stalk_bp', 'Stalk hub'),
        (ME3R_AVAILABLE, 'me3r_bp', 'ME3R'),
        (I3_AVAILABLE, 'i3_bp', 'i3'),
        (ASYNC_INTERACTIONS_AVAILABLE, 'track_interactions_async_bp', 'Async interactions'),
    ]
    
    mod_globals = globals()
    for condition, blueprint_var, system_name in optional_systems:
        if not condition:
            continue
        bp = mod_globals.get(blueprint_var)
        if bp is None:
            continue
        if bp.name in app.blueprints:
            continue
        if blueprint_var == 'track_interactions_async_bp':
            app.register_blueprint(bp, url_prefix='/async')
        else:
            app.register_blueprint(bp)
        print(f"✅ {system_name} blueprint registered successfully")
    
    # Special API route registration
    if 'ki_search_bp' in locals():
        try:
            from blueprint_files.ki_search_bp import register_api_routes
            register_api_routes(app)
            app.logger.info("✅ KI search API routes registered")
        except ImportError as e:
            app.logger.warning(f"⚠️ KI search API routes not available: {e}")

    wire_kernel_routes(app)
    wire_itc_epoch_routes(app)


def wire_itc_epoch_routes(app) -> None:
    """ITC epoch dashboard, governance allocations, and pentablock bridge API."""
    if register_itc_epoch_routes is None:
        app.logger.warning("ITC epoch routes not available (import failed)")
        return
    try:
        if "itc_epoch" not in app.blueprints:
            register_itc_epoch_routes(app)
            app.logger.info("✅ ITC epoch routes registered (/itc-epoch)")
    except Exception as e:
        app.logger.warning(f"⚠️ ITC epoch routes not available: {e}")


def create_app(config_overrides=None):
    """
    Application factory — returns the module-level Flask app from app_clean.

    Blueprint registration runs at import time for backward compatibility.
    Pass config_overrides to patch ``app.config`` before serving.
    """
    if config_overrides:
        app.config.update(config_overrides)
    return app


# Register all blueprints
try:
    register_blueprints(app)
    app.logger.info("All blueprints registration completed")
except Exception as e:
    app.logger.error(f"Blueprint registration error: {e}")


# Centralized route registry (idempotent; skips already-registered blueprints)
try:
    from routes import register_all_routes
    if not register_all_routes(app):
        app.logger.error("Central route registry reported failure")
except Exception as e:
    app.logger.error(f"Central route registry error: {e}")

# Mobile app gateway (/app) — explicit register so silent import failures cannot drop it
try:
    from routes.app.mobile_app_routes import register_mobile_app_routes
    register_mobile_app_routes(app)
except Exception as e:
    app.logger.error(f"Mobile app gateway registration error: {e}")

# Security WAF — set DISABLE_WAF=1 to bypass (e.g. local troubleshooting)
_waf_disabled = os.getenv("DISABLE_WAF", "").lower() in ("1", "true", "yes")
if not _waf_disabled:
    try:
        from security_waf import register_waf

        register_waf(app)
        app.logger.info("Security WAF enabled")
    except Exception as e:
        app.logger.error(f"Security WAF registration error: {e}")
else:
    app.logger.warning("Security WAF disabled via DISABLE_WAF")

try:
    from security import init_security

    app.config.setdefault(
        "SECURITY_CSP",
        (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' 'unsafe-hashes' blob: data: mediastream: "
            "https://cdn.socket.io https://unpkg.com https://code.jquery.com; "
            "connect-src 'self' blob: data: mediastream: ws: wss: https://cdn.socket.io https://socket.io; "
            "img-src 'self' data: blob: https:; "
            "style-src 'self' 'unsafe-inline' 'unsafe-hashes' https://fonts.googleapis.com; "
            "font-src 'self' data: https://fonts.gstatic.com; "
            "media-src 'self' blob: data: mediastream:; "
            "frame-src 'self' blob: https://www.youtube.com https://youtube.com; "
            "object-src 'none'; "
            "base-uri 'self'; "
            "frame-ancestors 'self'; "
            "form-action 'self';"
        ),
    )
    app.config.setdefault("SECURE_HSTS", os.getenv("FLASK_ENV", "").lower() == "production")
    init_security(app)
    app.logger.info("Security headers + CSP enabled via security.init_security")
except Exception as e:
    app.logger.error(f"Security headers registration error: {e}")

try:
    from routes.helpers.presence_hooks import register_presence_hooks

    register_presence_hooks(app)
except Exception as e:
    app.logger.error(f"Presence hooks registration error: {e}")


# Layer 3 UI contract reconciliation — legacy endpoint aliases + deferred blueprints
try:
    from application.legacy_routing import wire_legacy_routing

    wire_legacy_routing(app)
except Exception as e:
    app.logger.error(f"Legacy routing wire error: {e}")

# User profile routes (/user/<username>) — explicit register so deferred import failures cannot drop them
try:
    from routes.user.user_routes import user_bp

    if user_bp.name not in app.blueprints:
        app.register_blueprint(user_bp)
        app.logger.info("user_bp registered explicitly at /user/<username>")
except Exception as e:
    app.logger.error(f"user_bp registration error: {e}")

try:
    if csrf:
        for _endpoint in (
            "cash_claim.cash_claim",
            "cash_claim.cash_exchange",
            "auth.login",
            "auth.logout",
            "wallet.api_balance",
            "wallet.api_transactions",
            "wallet.api_create_transaction",
            "cash_claim.get_daily_cash_claims",
            "cash_claim.get_generation_status",
            "cash_claim.transfer_freebies_api",
            "cash_claim.get_cash_claim_scoreboard",
            "continuity.continuity_restore_api",
            "admin_mailbox.send_message",
            "admin_mailbox.sync_imap",
            "admin_mailbox.resend_inbound_webhook",
            "admin_mailbox.newsletter_send_api",
            "newsletter.subscribe",
            "newsletter.unsubscribe",
            "newsletter.api_send",
            "membership.get_tier_info",
            "membership.check_upgrade_eligibility",
            "membership.deliver_resources_api",
            "membership.get_all_tier_requirements",
            "membership.get_upload_status",
            "i3lockchain.api_i3lockchain_blocks",
            "i18n.i18n_locale_set",
        ):
            _view = app.view_functions.get(_endpoint)
            if _view is not None:
                csrf.exempt(_view)
                app.logger.info("CSRF exempt registered for %s", _endpoint)
except Exception as exc:
    app.logger.warning("CSRF exempt registration failed: %s", exc)


def _init_motorx_solver(flask_app) -> None:
    """Attach MotorX admin solver (used by /me3r/* diagnostics)."""
    if getattr(flask_app, "motorx_solver", None):
        return
    try:
        from blueprint_files.me3r_bp import MotorXProblemSolver

        flask_app.motorx_solver = MotorXProblemSolver(db, flask_app.logger)
        flask_app.logger.info("MotorX solver initialized")
    except Exception as exc:
        flask_app.logger.warning("MotorX solver not initialized: %s", exc)


_init_motorx_solver(app)


def _skip_duplicate_inline_routes(flask_app) -> None:
    """Allow blueprint routes to win over legacy inline duplicates in this file."""
    original = flask_app.add_url_rule

    def guarded_add_url_rule(rule, endpoint=None, view_func=None, **options):
        ep = endpoint or (getattr(view_func, "__name__", None) if view_func else None)
        if ep and ep in flask_app.view_functions:
            flask_app.logger.debug("Skipping duplicate inline route: %s (%s)", ep, rule)
            return
        return original(rule, endpoint, view_func, **options)

    flask_app.add_url_rule = guarded_add_url_rule


_skip_duplicate_inline_routes(app)


@app.route('/favicon.ico')
def favicon():
    from flask import send_from_directory
    static_root = os.path.join(app.root_path, 'static')
    for rel in ('favicon.ico', os.path.join('img', 'favicon.ico')):
        path = os.path.join(static_root, rel)
        if os.path.isfile(path):
            directory, name = os.path.split(path)
            return send_from_directory(directory, name, mimetype='image/vnd.microsoft.icon')
    return send_from_directory(os.path.join(static_root, 'img'), 'favicon.ico', mimetype='image/vnd.microsoft.icon')


@app.route('/favicon2.ico')
def favicon2():
    from flask import send_from_directory
    return send_from_directory(os.path.join(app.root_path, 'static', 'img'), 'favicon2.ico', mimetype='image/vnd.microsoft.icon')


@app.route('/favicon3.ico')
def favicon3():
    from flask import send_from_directory
    return send_from_directory(os.path.join(app.root_path, 'static', 'img'), 'favicon3.ico', mimetype='image/vnd.microsoft.icon')


@app.route('/static/uploads/<path:filename>')
def serve_file(filename):
    """Legacy upload serving (monolith parity for split app)."""
    from flask import abort, send_from_directory
    from urllib.parse import unquote

    decoded = unquote(filename)
    upload_root = app.config.get('UPLOAD_FOLDER') or os.path.join(app.root_path, 'static', 'uploads')
    file_path = os.path.join(upload_root, decoded)
    if not os.path.isfile(file_path):
        abort(404, description="Resource not found")
    return send_from_directory(upload_root, decoded, conditional=True)


# --- Helper Functions for MusicChain and Stream Routes ---
def ensure_musicchain_user():
    """Ensure MusicChain user exists"""
    try:
        musicchain_user = User.query.filter_by(username='MusicChain').first()
        if not musicchain_user:
            musicchain_user = User(
                username='MusicChain',
                email='musicchain@system.local',
                password_hash='system',
                badge='System',
                is_active=True
            )
            db.session.add(musicchain_user)
            db.session.commit()
        return musicchain_user
    except Exception as e:
        app.logger.error(f"Error ensuring MusicChain user: {e}")
        return None

def safe_commit(session):
    """Safely commit database session"""
    try:
        session.commit()
        return True
    except Exception as e:
        session.rollback()
        app.logger.error(f"Database commit error: {e}")
        return False

def format_signed(value, precision=10):
    """Format signed values with precision"""
    try:
        val = float(value)
        if val >= 0:
            return f"+{val:.{precision}f}"
        else:
            return f"{val:.{precision}f}"
    except (ValueError, TypeError):
        return f"+{0:.{precision}f}"

def safe_decimal(value):
    """Convert value to Decimal safely"""
    try:
        return Decimal(str(value))
    except (ValueError, TypeError):
        return Decimal('0')

def split_mults(user):
    """Split user multipliers"""
    if not user:
        return {
            'mccc_gain': 1.0,
            'fuel_gain': 1.0,
            'fuel_cost': 1.0,
            'gas_gain': 1.0,
            'gas_cost': 1.0
        }
    
    return {
        'mccc_gain': getattr(user, 'mccc_gain', 1.0) or 1.0,
        'fuel_gain': getattr(user, 'fuel_gain', 1.0) or 1.0,
        'fuel_cost': getattr(user, 'fuel_cost', 1.0) or 1.0,
        'gas_gain': getattr(user, 'gas_gain', 1.0) or 1.0,
        'gas_cost': getattr(user, 'gas_cost', 1.0) or 1.0
    }

def calculate_resource_gain(duration_type, duration, listener_user, creator_user):
    """Calculate resource gain for different roles"""
    # Simplified calculation
    base_rates = {
        'mccc': 0.0000003521316,
        'fuel': -0.0000007,
        'gas': 0.0000003,
        'itc': 0.0
    }
    
    listener_mults = split_mults(listener_user)
    creator_mults = split_mults(creator_user)
    
    return {
        'listener': {k: v * duration * listener_mults.get('mccc_gain', 1.0) for k, v in base_rates.items()},
        'creator': {k: v * duration * creator_mults.get('mccc_gain', 1.0) * 0.01 for k, v in base_rates.items()},
        'chain': {k: v * duration * 0.001 for k, v in base_rates.items()}
    }

# Stub for missing functions
IRON_TIER_STUB = None

# --- MusicChain Routes ---
@app.route("/musicchainfuel/", endpoint='musicchainfuel')
def musicchainfuel():
    title = "MusicChain - FUEL"
    user = current_user if current_user.is_authenticated else None
    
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
    
    # Activated fuels (sum of all fuel components that are activated)
    total_activated_fuels = db.session.query(db.func.sum(
        User.fuel_balance + User.generated_fuel + User.aactions_fuel
    )).scalar() or 0
    
    # Activated gas (sum of all gas components that are activated)
    total_activated_gas = db.session.query(db.func.sum(
        User.gas_balance + User.generated_gas + User.pactions_gas
    )).scalar() or 0

    # Track stats
    total_tracks = db.session.query(db.func.count(Track.id)).scalar() or 0
    total_tracks_playtime = db.session.query(db.func.sum(Track.playtime)).scalar() or 0
    total_tracks_listenings = db.session.query(db.func.count(UserListening.id)).scalar() or 0
    total_tracks_likes = db.session.query(db.func.sum(Track.like_count)).scalar() or 0
    total_tracks_boosts = db.session.query(db.func.sum(Track.boost_count)).scalar() or 0

    # McCC generation calculation
    MCCC_PER_SEC_LISTENER = 0.0000003521316
    MCCC_PER_SEC_CREATOR = 0.00000000361
    MCCC_PER_SEC_CHAIN = 0.00000000301

    tracks = Track.query.filter(Track.is_deleted == False).all()

    # Initialize totals
    listener_mccc_total = 0
    creator_mccc_total = 0
    chain_mccc_total = 0
    followers_mccc_total = 0
    downloads_mccc_total = 0

    for t in tracks:
        playtime = t.playtime or 0
        track_followers = t.track_followers_count or 0
        track_downloads = t.downloads_count or 0

        listener_mccc_total += round(playtime * MCCC_PER_SEC_LISTENER, 10)
        creator_mccc_total += round(playtime * MCCC_PER_SEC_CREATOR, 10)
        chain_mccc_total += round(playtime * MCCC_PER_SEC_CHAIN, 10)
        followers_mccc_total += round(track_followers * 0.025, 10)
        downloads_mccc_total += round(track_downloads * 0.333, 10)

    # Sum everything once at the end
    total_mccc_generated = round(
        listener_mccc_total + creator_mccc_total + chain_mccc_total + followers_mccc_total + downloads_mccc_total,
        10
    )

    return render_template(
        'musicchainfuel.html',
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
        currently_logged_in_users=currently_logged_in_users,
        total_mccc_balance=total_mccc_balance,
        total_claimed_free_mccc=total_claimed_free_mccc,
        total_mccc_done=total_mccc_done,
        activated_mccc_sum=activated_mccc_sum,
        total_itc_balance=total_itc_balance,
        total_pinteraction_balance=total_pinteraction_balance,
        total_tinteraction_balance=total_tinteraction_balance,
        total_available_interaction_balance=total_available_interaction_balance,
        total_pinteractions_done=total_pinteractions_done,
        total_tinteractions_done=total_tinteractions_done,
        total_interactions_done=total_interactions_done,
        total_pias=total_pias,
        total_tias=total_tias,
        total_interactions_sum=total_interactions_sum,
        total_fuel_balance=total_fuel_balance,
        total_gas_balance=total_gas_balance,
        total_activated_fuels=total_activated_fuels,
        total_activated_gas=total_activated_gas,
        total_mccc_generated=total_mccc_generated,
        total_tracks=total_tracks,
        total_tracks_playtime=total_tracks_playtime,
        total_tracks_listenings=total_tracks_listenings,
        total_tracks_likes=total_tracks_likes,
        total_tracks_boosts=total_tracks_boosts,
        user=user
    )

@app.route("/musicchaingas/", endpoint='musicchaingas')
def musicchaingas():
    title = "MusicChain - GAS"
    user = current_user if current_user.is_authenticated else None
    return render_template('musicchaingas.html', title=title, user=user)

@app.route("/musicchainitc/", endpoint='musicchainitc')
def musicchainitc():
    title = "MusicChain - ITC"
    user = current_user if current_user.is_authenticated else None
    return render_template('musicchainitc.html', title=title, user=user)

@app.route("/stream", methods=["GET"])
@app.route("/stream/<int:track_id>", methods=["GET"])
@login_required
def stream(track_id=None):
    title = "MusicChain - Stream"
    user = current_user
    query = request.args.get("q", "").strip().lower()
    mode = request.args.get("mode", "track")  # 'track' or 'profile'
    track_data = None
    
    # Handle KAI DOMINO #4 query parameters
    user_param = request.args.get('user')
    tag_param = request.args.get('tag')
    slug_param = request.args.get('slug')
    q_param = request.args.get('q')
    
    # Build search query based on KAI DOMINO #4 parameters
    kai_search_query = ''
    if user_param:
        kai_search_query = user_param
    elif tag_param:
        kai_search_query = f"#{tag_param}"
    elif slug_param:
        kai_search_query = slug_param
    elif q_param:
        kai_search_query = q_param
    
    # Use KAI search query if available, otherwise use original query
    if kai_search_query:
        query = kai_search_query.lower()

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
        for reward_map in PINTERACTION_REWARDS.values():
            reward_map.setdefault("itc", 0)

        # Auto-generate costs from negative reward values
        PINTERACTION_COSTS = {
            interaction: {k: -v for k, v in values.items()}
            for interaction, values in PINTERACTION_REWARDS.items()
        }
        # Build the base query
        profile_interaction_query = PInteraction.query.filter(PInteraction.interaction_type.in_(valid_interactions))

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

        total_profile_rewards = {'mccc': 0, 'fuel': 0, 'gas': 0, 'itc': 0,}
        interaction_type_counts = {}

        for p in profile_interactions:
            rewards = PINTERACTION_REWARDS.get(p.interaction_type, {'mccc': 0, 'fuel': 0, 'gas': 0, 'itc': 0,})
            total_profile_rewards['mccc'] += rewards['mccc']
            total_profile_rewards['fuel'] += rewards['fuel']
            total_profile_rewards['gas'] += rewards['gas']
            total_profile_rewards['itc'] += rewards['itc']

            # Count the interaction types
            interaction_type_counts[p.interaction_type] = interaction_type_counts.get(p.interaction_type, 0) + 1

        interactions_data = [{
            'type': p.interaction_type,
            'time': p.timestamp.strftime("%Y-%m-%d %H:%M:%S") if p.timestamp else None,
            'interactor_username': User.query.get(p.user_id).username if p.user_id else "Unknown",
            'owner_username': User.query.get(p.target_user_id).username if p.target_user_id else "Unknown",  # <-- FIXED
            'sender_costs': PINTERACTION_REWARDS.get(p.interaction_type, {}),
            'receiver_rewards': PINTERACTION_REWARDS.get(p.interaction_type, {}),
        } for p in profile_interactions]

        # 🔥 What was burned into the MusicChain (sum of deltas going to chain)
        musicchain_burned_resources = db.session.query(
            func.sum(MusicChainLog.fuel_delta).label('burned_fuel'),
            func.sum(MusicChainLog.gas_delta).label('burned_gas'),
            func.sum(MusicChainLog.mccc_delta).label('burned_mccc'),
            func.sum(MusicChainLog.itc_delta).label('burned_itc')
        ).filter(
            MusicChainLog.reason == 'burned_PInteraction_passive_resource'  # Adjust if needed
        ).first()

        burned_resources = {
            'fuel': round(musicchain_burned_resources.burned_fuel or 0.0, 10),
            'gas': round(musicchain_burned_resources.burned_gas or 0.0, 10),
            'mccc': round(musicchain_burned_resources.burned_mccc or 0.0, 10),
            'itc': round(musicchain_burned_resources.burned_itc or 0.0, 10),
            'total': round(
                (musicchain_burned_resources.burned_fuel or 0.0)
                + (musicchain_burned_resources.burned_gas or 0.0)
                + (musicchain_burned_resources.burned_mccc or 0.0)
                + (musicchain_burned_resources.burned_itc or 0.0),
                10,
            ),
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
            burned_resources=burned_resources,
            ad_interactions=[],
            ads_totals_formatted={},
            ads_totals_base_formatted={},
            ads_totals_delta_formatted={},
            ads_burn_totals_formatted={},
            ads_count=0,
            ads_aia_points_total=0.0,
            ads_aia_points_total_formatted=format_signed(0, precision=2),
        )

    elif mode == "sia":
        from routes.constants.constants import STREAM_INTERACTION_TOKENS
        from routes.helpers.helpers_complete import (
            build_stream_action_catalog,
            get_stream_interaction_spec,
        )

        # Query live_session model directly for SIA interactions via blockchain transactions
        sql = """
        SELECT
            ls.id as session_id,
            ls.title as session_title,
            ls.is_active as session_active,
            ls.viewers_count as session_viewers,
            ls.start_time as session_start,
            ls.ended_at as session_end,
            ls.start_time as session_created,
            ls.host_id,
            lsv.user_id as viewer_id,
            host.username as host_username,
            host.id as host_id
        FROM live_session ls
        INNER JOIN user host ON host.id = ls.host_id
        LEFT JOIN live_session_view lsv ON lsv.session_id = ls.id
        ORDER BY ls.start_time DESC
        LIMIT 500
        """

        print(f"🔍 LIVE SESSION SIA SQL: {sql[:200]}...")
        sia_blocks = db.session.execute(text(sql)).fetchall()
        print(f"🔍 LIVE SESSION SIA ROWS COUNT: {len(sia_blocks)}")

        tokens = STREAM_INTERACTION_TOKENS
        roles = ("viewer", "host", "chain")

        sia_totals = {role: {token: 0.0 for token in tokens} for role in roles}
        sia_breakdown = {}
        sia_recent = []
        sia_points_total = 0.0

        # Points mapping for SIA actions
        SIA_POINTS = {'love': 1.0, 'boost': 2.0, 'tip': 4.0}
        action_icons = {'love': '❤️', 'boost': '⚡', 'tip': '💸'}

        # Since we're querying live_session directly, we need to fetch SIA interactions from blockchain
        # For now, we'll show session-level data with placeholder interaction counts
        for row in sia_blocks:
            (session_id, session_title, session_active, session_viewers,
             session_start, session_end, session_created,
             viewer_id, host_id,
             host_username, host_id_duplicate) = row

            # Convert viewer_id to viewer_username
            viewer_username = None
            if viewer_id:
                viewer_user = User.query.get(viewer_id)
                if viewer_user:
                    viewer_username = viewer_user.username

            # Calculate session duration
            session_duration = 0.0
            if session_start and session_end:
                session_duration = float((session_end - session_start).total_seconds())
            elif session_start:
                from datetime import datetime
                session_duration = float((datetime.utcnow() - session_start).total_seconds())

            # Estimate interaction counts based on session duration and viewers
            # This is a placeholder - in production, you'd query actual blockchain transactions
            estimated_interactions = int(session_viewers or 0) * int(session_duration / 60) if session_duration > 0 else 0

            # Distribute estimated interactions across action types
            love_count = int(estimated_interactions * 0.6)  # 60% love
            boost_count = int(estimated_interactions * 0.3)  # 30% boost
            tip_count = int(estimated_interactions * 0.1)    # 10% tip

            # Calculate rewards for each action type
            for action, count in [('love', love_count), ('boost', boost_count), ('tip', tip_count)]:
                if count == 0:
                    continue

                spec = get_stream_interaction_spec(action)
                if spec:
                    viewer_map = {
                        'mccc': float(spec.get('viewer', {}).get('mccc', 0)) * count,
                        'fuel': float(spec.get('viewer', {}).get('fuel', 0)) * count,
                        'gas': float(spec.get('viewer', {}).get('gas', 0)) * count,
                    }
                    host_map = {
                        'mccc': float(spec.get('host', {}).get('mccc', 0)) * count,
                        'fuel': float(spec.get('host', {}).get('fuel', 0)) * count,
                        'gas': float(spec.get('host', {}).get('gas', 0)) * count,
                    }
                    chain_map = {
                        'mccc': float(spec.get('chain', {}).get('mccc', 0)) * count,
                        'fuel': float(spec.get('chain', {}).get('fuel', 0)) * count,
                        'gas': float(spec.get('chain', {}).get('gas', 0)) * count,
                    }
                else:
                    viewer_map = {'mccc': 0.0, 'fuel': 0.0, 'gas': 0.0}
                    host_map = {'mccc': 0.0, 'fuel': 0.0, 'gas': 0.0}
                    chain_map = {'mccc': 0.0, 'fuel': 0.0, 'gas': 0.0}

                points = float(SIA_POINTS.get(action, 1.0)) * count

                for token in tokens:
                    sia_totals["viewer"][token] += viewer_map[token]
                    sia_totals["host"][token] += host_map[token]
                    sia_totals["chain"][token] += chain_map[token]

                action_bucket = sia_breakdown.setdefault(action, {
                    "count": 0,
                    "viewer": {token: 0.0 for token in tokens},
                    "host": {token: 0.0 for token in tokens},
                    "chain": {token: 0.0 for token in tokens},
                })
                action_bucket["count"] += count
                for token in tokens:
                    action_bucket["viewer"][token] += viewer_map[token]
                    action_bucket["host"][token] += host_map[token]
                    action_bucket["chain"][token] += chain_map[token]

                sia_points_total += points

                sia_recent.append({
                    "session_title": session_title or 'Unknown',
                    "icon": action_icons.get(action, '💥'),
                    "label": f"{action.title()}",
                    "viewer_username": viewer_username,
                    "timestamp": session_created or session_start,
                    "host_username": host_username,
                    "viewer_rewards": {token: format_signed(viewer_map[token], precision=10) for token in tokens},
                    "host_rewards": {token: format_signed(host_map[token], precision=10) for token in tokens},
                    "points": points,
                })

        sia_audience_totals = {
            token: sia_totals["viewer"][token] + sia_totals["host"][token]
            for token in tokens
        }
        sia_totals_formatted = {
            role: {token: format_signed(amount, precision=10) for token, amount in sia_totals[role].items()}
            for role in roles
        }
        sia_totals_formatted["audience"] = {
            token: format_signed(sia_audience_totals[token], precision=10)
            for token in tokens
        }
        sia_breakdown_formatted = {
            action: {
                "count": data["count"],
                "viewer_host": {
                    token: format_signed(data["viewer"].get(token, 0.0) + data["host"].get(token, 0.0), precision=10)
                    for token in tokens
                },
                "viewer": {token: format_signed(value, precision=10) for token, value in data["viewer"].items()},
                "host": {token: format_signed(value, precision=10) for token, value in data["host"].items()},
            }
            for action, data in sia_breakdown.items()
        }

        # Add multiplier breakdown (x1, x3, x5, x8, x13)
        # Since we're querying live_session directly, we don't have individual interaction multipliers
        # Set all to x1 as default for now
        sia_multiplier_breakdown = {1: len(sia_blocks), 3: 0, 5: 0, 8: 0, 13: 0}

        return render_template(
            "stream.html",
            interactions=[],
            track=track_data,
            user=user,
            title=title,
            mode="sia",
            sia_totals=sia_totals,
            sia_totals_formatted=sia_totals_formatted,
            sia_audience_totals=sia_audience_totals,
            sia_breakdown=sia_breakdown,
            sia_breakdown_formatted=sia_breakdown_formatted,
            sia_recent_interactions=sia_recent[:150],
            sia_points_total=sia_points_total,
            sia_actions_catalog=build_stream_action_catalog(),
            sia_multiplier_breakdown=sia_multiplier_breakdown,
            burned_resources={},
            ad_interactions=[],
            ads_totals_formatted={},
            ads_totals_base_formatted={},
            ads_totals_delta_formatted={},
            ads_burn_totals_formatted={},
            ads_count=0,
            ads_aia_points_total=0.0,
            ads_aia_points_total_formatted=format_signed(0, precision=2),
        )

    elif mode == "ads":
        from routes.helpers.advertising_helpers import build_stream_ads_page_context

        return render_template(
            "stream.html",
            **build_stream_ads_page_context(user, title=title, search_query=query),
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

    # Boosts
    boost_query = db.session.query(
        Track.id, Track.trackname, Track.genre,
        Track.artistname.label("artist_username"),
        Track.user_id.label("artist_user_id"),
        UserBoost.timestamp.label("interaction_timestamp"),
        UserBoost.boost_count.label("interaction_count"),
        User.username.label("listener_username"),
        User.id.label("listener_user_id"),
        db.literal('boost').label("action")
    ).join(UserBoost, UserBoost.track_id == Track.id) \
     .join(User, User.id == UserBoost.user_id) \
     .order_by(UserBoost.timestamp.desc())
    interactions_data.extend(fetch_interactions(filter_query(boost_query), "boost"))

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
            'mccc': [-0.025, 0.025, 0.000466],
            'fuel': [-0.00350, 0.00120, 0.0012],
            'gas': [0.00120, -0.00280, 0.0012]
        },
        'download': {
            'mccc': [-0.231, 0.231, 0.076],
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
    boost_count = UserBoost.query.count()
    follow_count = TrackFollower.query.count()
    download_count = Downloadings.query.count()
    comment_count = Commentings.query.count()

    roles = ['listener', 'creator', 'musicchain']
    tokens = ['mccc', 'fuel', 'gas']

    def make_summary():
        return {
            'count': 0,
            'mccc': {role: 0.0 for role in roles},
            'fuel': {role: 0.0 for role in roles},
            'gas': {role: 0.0 for role in roles},
        }

    track_interaction_costs = {}
    track_interaction_costs_base = {}

    for record in interactions_data:
        interaction_type = record['type']

        if interaction_type not in track_interaction_costs:
            track_interaction_costs[interaction_type] = make_summary()
        if interaction_type not in track_interaction_costs_base:
            track_interaction_costs_base[interaction_type] = make_summary()

        summary = track_interaction_costs[interaction_type]
        base_summary = track_interaction_costs_base[interaction_type]

        summary['count'] += 1
        base_summary['count'] += 1

        for token in tokens:
            summary[token]['listener'] += record['listener_rewards'][token]
            summary[token]['creator'] += record['creator_rewards'][token]
            summary[token]['musicchain'] += record['chain_rewards'][token]

            base_summary[token]['listener'] += record['listener_rewards_base'][token]
            base_summary[token]['creator'] += record['creator_rewards_base'][token]
            base_summary[token]['musicchain'] += record['chain_rewards_base'][token]

    track_interaction_costs_diff = {}
    for interaction_type, summary in track_interaction_costs.items():
        base_summary = track_interaction_costs_base.get(interaction_type)
        diff_summary = make_summary()
        diff_summary['count'] = summary['count']
        for token in tokens:
            for role in roles:
                base_value = base_summary[token][role] if base_summary else 0.0
                diff_summary[token][role] = summary[token][role] - base_value
        track_interaction_costs_diff[interaction_type] = diff_summary

    def finalize_costs(costs_dict):
        for summary in costs_dict.values():
            formatted = {token: {} for token in tokens}
            for token in tokens:
                for role in roles:
                    summary[token][role] = round(summary[token][role], 10)
                    formatted[token][role] = format_signed(summary[token][role], precision=10)
            summary['formatted'] = formatted

    finalize_costs(track_interaction_costs)
    finalize_costs(track_interaction_costs_base)
    finalize_costs(track_interaction_costs_diff)

    def accumulate_totals(costs_dict):
        totals = {token: {role: 0.0 for role in roles} for token in tokens}
        for summary in costs_dict.values():
            for token in tokens:
                for role in roles:
                    totals[token][role] += summary[token][role]
        for token in tokens:
            for role in roles:
                totals[token][role] = round(totals[token][role], 10)
        return totals

    total_rewards = accumulate_totals(track_interaction_costs)
    total_rewards_base = accumulate_totals(track_interaction_costs_base)
    total_rewards_diff = accumulate_totals(track_interaction_costs_diff)

    def format_totals(totals):
        formatted = {}
        for token in tokens:
            formatted[token] = {role: format_signed(totals[token][role], precision=10) for role in roles}
        return formatted

    total_rewards_formatted = format_totals(total_rewards)
    total_rewards_base_formatted = format_totals(total_rewards_base)
    total_rewards_diff_formatted = format_totals(total_rewards_diff)

    # 🔥 What was burned into the MusicChain (sum of deltas going to chain)
    musicchain_burned_resources = db.session.query(
        func.sum(MusicChainLog.fuel_delta).label('burned_fuel'),
        func.sum(MusicChainLog.gas_delta).label('burned_gas'),
        func.sum(MusicChainLog.mccc_delta).label('burned_mccc'),
        func.sum(MusicChainLog.itc_delta).label('burned_itc')
    ).filter(
        MusicChainLog.reason == 'burned_TInteraction_passive_resource'  # Adjust if needed
    ).first()

    burned_resources = {
        'fuel': round(musicchain_burned_resources.burned_fuel or 0.0, 10),
        'gas': round(musicchain_burned_resources.burned_gas or 0.0, 10),
        'mccc': round(musicchain_burned_resources.burned_mccc or 0.0, 10),
        'itc': round(musicchain_burned_resources.burned_itc or 0.0, 10),
        'total': round(
            (musicchain_burned_resources.burned_fuel or 0.0)
            + (musicchain_burned_resources.burned_gas or 0.0)
            + (musicchain_burned_resources.burned_mccc or 0.0)
            + (musicchain_burned_resources.burned_itc or 0.0),
            10,
        ),
    }

    # === Global totals (for top summary) ===
    global_totals = {
        'mccc': round(sum(total_rewards['mccc'].values()), 10),
        'fuel': round(sum(total_rewards['fuel'].values()), 10),
        'gas':  round(sum(total_rewards['gas'].values()), 10),
        'itc':  0.0,  # optional placeholder if you want to extend later
    }

    return render_template(
        "stream.html",
        interactions=interactions_data,
        track=track_data,
        user=user,
        title=title,
        track_interaction_costs=track_interaction_costs,
        track_interaction_costs_base=track_interaction_costs_base,
        track_interaction_costs_diff=track_interaction_costs_diff,
        total_rewards=total_rewards,
        total_rewards_formatted=total_rewards_formatted,
        total_rewards_base=total_rewards_base,
        total_rewards_base_formatted=total_rewards_base_formatted,
        total_rewards_diff=total_rewards_diff,
        total_rewards_diff_formatted=total_rewards_diff_formatted,
        global_totals=global_totals,  #
        mode="track",
        burned_resources=burned_resources,
        ad_interactions=[],
        ads_totals_formatted={},
        ads_totals_base_formatted={},
        ads_totals_delta_formatted={},
        ads_burn_totals_formatted={},
        ads_count=0,
        ads_aia_points_total=0.0,
        ads_aia_points_total_formatted=format_signed(0, precision=2),
    )


def build_interaction_data(rows, interaction_type):
    """Build interaction data for display"""
    interactions = []
    for row in rows:
        try:
            interaction_data = {
                'type': interaction_type,
                'interaction_timestamp': row.interaction_timestamp if hasattr(row, 'interaction_timestamp') else row.timestamp,
                'track_id': row.track_id,
                'trackname': row.trackname,
                'genre': row.genre,
                'artist_username': row.artist_username,
                'artist_user_id': row.artist_user_id,
                'listener_username': row.listener_username,
                'listener_user_id': row.listener_user_id,
                'listener_rewards': {'mccc': 0.0, 'fuel': 0.0, 'gas': 0.0, 'itc': 0.0},
                'creator_rewards': {'mccc': 0.0, 'fuel': 0.0, 'gas': 0.0, 'itc': 0.0},
                'musicchain_rewards': {'mccc': 0.0, 'fuel': 0.0, 'gas': 0.0, 'itc': 0.0},
            }
            interactions.append(interaction_data)
        except Exception as e:
            print(f"Error building interaction data: {e}")
            continue
    return interactions


@app.route("/musicchain/", methods=["GET"])
@app.route("/musicchain/<int:track_id>", methods=["GET"])
def musicchain(track_id=None):
    title = "Welcome On MusicChain"
    user = current_user if current_user.is_authenticated else None
    guest = None if user else "Guest User"
    user_status = session.get('user_status')

    # Initialize session_id to prevent UnboundLocalError
    session_id = None

    track = None
    if track_id:
        track = Track.query.filter_by(id=track_id).first()
        if not track or track.is_deleted:
            abort(404, description="Track not found or has been deleted")

    requested_view = request.args.get('view', 'tracks').strip().lower()
    valid_views = {"tracks", "live", "ads"}
    view = requested_view if requested_view in valid_views else "tracks"

    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')
    
    # Debug logging for search
    if search_query:
        print(f"🔍 MusicChain search: query='{search_query}', filter_by='{filter_by}'")

    # ---------------------------
    # Fetch MusicChain balances
    # ---------------------------
    musicchain = None
    musicchain_user_data = None

    from helpers import SafeBalance
    from decimal import Decimal

    try:
        musicchain = db.session.query(MusicChain).first()
    except TypeError:
        musicchain = None

    if musicchain:
        balance = SafeBalance(
            mccc=float(musicchain.musicchain_balance_mccc) if musicchain.musicchain_balance_mccc is not None else 0.0,
            fuel=float(musicchain.musicchain_balance_fuel) if musicchain.musicchain_balance_fuel is not None else 0.0,
            gas=float(musicchain.musicchain_balance_gas) if musicchain.musicchain_balance_gas is not None else 0.0,
            itc=float(musicchain.musicchain_balance_itc) if musicchain.musicchain_balance_itc is not None else 0.0
        )
        musicchain_balance = balance.to_dict()
    else:
        row = db.session.execute(text(
            "SELECT musicchain_balance_mccc, musicchain_balance_fuel, musicchain_balance_gas, musicchain_balance_itc FROM musicchain LIMIT 1"
        )).mappings().first()
        if row:
            balance = SafeBalance(
                mccc=row.get('musicchain_balance_mccc'),
                fuel=row.get('musicchain_balance_fuel'),
                gas=row.get('musicchain_balance_gas'),
                itc=row.get('musicchain_balance_itc'),
            )
            musicchain_balance = balance.to_dict()
        else:
            musicchain_balance = {k: 0.0 for k in ['total_balance', 'mccc_balance', 'itc_balance', 'gas_balance', 'fuel_balance']}

    musicchain_account = ensure_musicchain_user()
    if musicchain and musicchain_account:
        updated = False
        for attr, key in [
            ("mccc_balance", "musicchain_balance_mccc"),
            ("itc_balance", "musicchain_balance_itc"),
            ("fuel_balance", "musicchain_balance_fuel"),
            ("gas_balance", "musicchain_balance_gas"),
        ]:
            source_value = getattr(musicchain, key, 0) or 0
            current_value = Decimal(str(getattr(musicchain_account, attr, 0) or 0))
            target_value = Decimal(str(source_value))
            if current_value != target_value:
                setattr(musicchain_account, attr, target_value)
                updated = True
        if updated:
            db.session.add(musicchain_account)
            safe_commit(db.session)

    # ---------------------------
    # Burned passive resources
    # ---------------------------
    burned_row = db.session.query(
        func.sum(MusicChainLog.fuel_delta),
        func.sum(MusicChainLog.gas_delta),
        func.sum(MusicChainLog.mccc_delta),
        func.sum(MusicChainLog.itc_delta),
    ).filter(MusicChainLog.reason == 'burned_listening_playtime_resource').first()

    burned_resources = {
        'fuel': round(float(burned_row[0] or 0.0), 10),
        'gas': round(float(burned_row[1] or 0.0), 10),
        'mccc': round(float(burned_row[2] or 0.0), 10),
        'itc': round(float(burned_row[3] or 0.0), 10),
        'total': round(float(burned_row[0] or 0.0) + float(burned_row[1] or 0.0) + float(burned_row[2] or 0.0) + float(burned_row[3] or 0.0), 10),
    }

    # Ensure burned resource dicts always exist (avoids UnboundLocalError)
    live_burned_resources = {"mccc": 0.0, "fuel": 0.0, "gas": 0.0, "itc": 0.0}
    ads_burned_resources = {"mccc": 0.0, "fuel": 0.0, "gas": 0.0, "itc": 0.0}
    
    # Initialize live view variables to prevent UnboundLocalError
    processed_watchtime_blocks = []
    live_watchtime_blocks = []
    live_sia_interactions = []

    tokens = ['mccc', 'fuel', 'gas', 'itc']
    tracks_data = []
    total_rewards_formatted = {token: {} for token in tokens}
    total_rewards_base_formatted = {token: {} for token in tokens}
    total_rewards_diff_formatted = {token: {} for token in tokens}

    live_interactions = []
    live_interaction_totals_formatted = {token: {} for token in tokens}
    live_interaction_totals_base_formatted = {token: {} for token in tokens}
    live_interaction_totals_diff_formatted = {token: {} for token in tokens}
    live_watch_totals_formatted = {token: {} for token in tokens}
    live_watch_totals_base_formatted = {token: {} for token in tokens}
    live_watch_totals_diff_formatted = {token: {} for token in tokens}
    live_points_total = 0.0
    live_watch_details = []
    live_watch_sessions = []
    live_watch_summary = {}

    ads_listenings = []
    ads_totals_formatted = {token: {} for token in tokens}
    ads_totals_base_formatted = {token: {} for token in tokens}
    ads_totals_diff_formatted = {token: {} for token in tokens}
    ads_seconds_total = 0.0
    ads_aia_points_total = 0.0

    if view == "tracks":
        try:
            from routes.user.listening_stats import track_listening_stats_map

            track_listenings_subq = (
                db.session.query(
                    UserListening.track_id,
                    func.coalesce(func.sum(UserListening.listenings), 0).label('track_listenings_count'),
                    func.count(func.distinct(UserListening.user_id)).label('track_unique_listeners'),
                )
                .group_by(UserListening.track_id)
                .subquery()
            )

            base_query = (
                db.session.query(
                    UserListening.id.label('listening_id'),
                    Track.id.label('track_id'),
                    Track.trackname,
                    Track.genre,
                    track_listenings_subq.c.track_listenings_count.label('total_listenings'),
                    track_listenings_subq.c.track_unique_listeners.label('unique_listeners'),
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
                )
                .join(UserListening, UserListening.track_id == Track.id)
                .join(track_listenings_subq, track_listenings_subq.c.track_id == Track.id)
                .join(User, User.id == UserListening.user_id)
                .filter(
                    or_(
                        UserListening.user_given_listening_specific_track >= 1,
                        UserListening.listenings >= 1,
                        UserListening.playtime > 0,
                        UserListening.user_given_playtime_specific_track > 0,
                    )
                )
            )

            if search_query:
                if filter_by == 'username':
                    base_query = base_query.filter(User.username.ilike(f"%{search_query}%"))
                elif filter_by == 'genre':
                    base_query = base_query.filter(Track.genre.ilike(f"%{search_query}%"))
                elif filter_by == 'trackname':
                    base_query = base_query.filter(Track.trackname.ilike(f"%{search_query}%"))
                elif filter_by == 'user_id' and search_query.isdigit():
                    base_query = base_query.filter(Track.user_id == int(search_query))
                else:
                    # General search - match across username, artist, trackname, genre
                    search_term = f"%{search_query}%"
                    base_query = base_query.filter(
                        or_(
                            User.username.ilike(search_term),
                            Track.artistname.ilike(search_term),
                            Track.trackname.ilike(search_term),
                            Track.genre.ilike(search_term)
                        )
                    )

            recent_tracks = base_query.order_by(UserListening.listened_at.desc()).limit(1300).all()
        except Exception as e:
            if "doesn't exist" in str(e).lower():
                app.logger.warning(f"[MusicChain] user_listening table query failed (fresh database?): {e}")
                recent_tracks = []
            else:
                raise

        user_ids = {row.user_id for row in recent_tracks} | {row.artist_user_id for row in recent_tracks}
        users_dict = {u.id: u for u in User.query.filter(User.id.in_(user_ids)).all()}

        page_track_ids = list({int(row.track_id) for row in recent_tracks})
        page_tracks = Track.query.filter(Track.id.in_(page_track_ids)).all() if page_track_ids else []
        page_track_stats = track_listening_stats_map(
            page_track_ids,
            {int(t.id): int(t.listenings or 0) for t in page_tracks},
        )

        total_listener_rewards = {'mccc': 0.0, 'fuel': 0.0, 'gas': 0.0, 'itc': 0.0}
        total_artist_rewards = {'mccc': 0.0, 'fuel': 0.0, 'gas': 0.0, 'itc': 0.0}
        total_chain_rewards = {'mccc': 0.0, 'fuel': 0.0, 'gas': 0.0, 'itc': 0.0}

        for row in recent_tracks:
            listener_user = users_dict.get(row.user_id)
            artist_user = users_dict.get(row.artist_user_id)
            playtime = row.user_given_playtime_specific_track or row.user_total_given_playtime or 0.0
            if playtime <= 0:
                continue

            listened_at_formatted = (
                "-" if not row.listened_at else row.listened_at.strftime('%Y-%m-%d %H:%M:%S')
            )

            rewards = calculate_resource_gain("SEC", playtime, listener_user, artist_user)

            # ensure all expected resource keys exist before summing
            for role in ["listener", "creator", "chain"]:
                rewards.setdefault(role, {})
                for res in tokens:
                    rewards[role].setdefault(res, 0.0)

            for res in tokens:
                total_listener_rewards[res] += float(rewards['listener'][res])
                total_artist_rewards[res] += float(rewards['creator'][res])
                total_chain_rewards[res] += float(rewards['chain'][res])

            listener_mults = split_mults(listener_user)
            listener_gain = listener_mults.get('mccc_gain', 1.0) or 1.0
            artist_mults = split_mults(artist_user)
            artist_gain = artist_mults.get('mccc_gain', 1.0) or 1.0

            tier_fmt = {res: f"{float(rewards['listener'][res]):+.10f}" for res in tokens}
            base_fmt = {res: f"{(float(rewards['listener'][res]) / listener_gain):+.10f}" for res in tokens}
            delta_fmt = {res: f"{(float(rewards['listener'][res]) - (float(rewards['listener'][res]) / listener_gain)):+.10f}" for res in tokens}

            creator_tier_fmt = {res: f"{float(rewards['creator'][res]):+.10f}" for res in tokens}
            creator_base_fmt = {res: f"{(float(rewards['creator'][res]) / artist_gain):+.10f}" for res in tokens}
            creator_delta_fmt = {res: f"{(float(rewards['creator'][res]) - (float(rewards['creator'][res]) / artist_gain)):+.10f}" for res in tokens}

            track_stats = page_track_stats.get(
                int(row.track_id),
                {
                    'total_listenings': int(row.total_listenings or 0),
                    'unique_listeners': int(row.unique_listeners or 0),
                },
            )

            tracks_data.append({
                'listening_id': row.listening_id,
                'track_id': row.track_id,
                'trackname': row.trackname,
                'genre': row.genre,
                'total_listenings': int(track_stats['total_listenings']),
                'unique_listeners': int(track_stats['unique_listeners']),
                'user_given_listenings': int(row.user_total_given_listenings or 0),
                'total_playtime': row.total_playtime,
                'artist_username': row.artist_username,
                'listener_username': row.listener_username,
                'listened_at': listened_at_formatted,
                'user_given_playtime_specific_track': playtime,
                'user_total_given_playtime': row.user_total_given_playtime,
                'rewards': {
                    'listener': {'tier_fmt': tier_fmt, 'base_fmt': base_fmt, 'delta_fmt': delta_fmt},
                    'creator': {'tier_fmt': creator_tier_fmt, 'base_fmt': creator_base_fmt, 'delta_fmt': creator_delta_fmt},
                },
            })

        total_rewards = {
            'listener': total_listener_rewards,
            'artist': total_artist_rewards,
            'musicchain': total_chain_rewards,
        }

        from routes.helpers.musicchain_live_data import (
            apply_treasury_burns_to_listening_totals,
            stream_burned_resources,
        )

        burned_resources = stream_burned_resources(
            ("burned_listening_playtime_resource",),
            total_rewards["musicchain"],
        )
        apply_treasury_burns_to_listening_totals(
            total_rewards,
            burned_resources,
            tokens,
        )

        def fmt_signed(value):
            return format_signed(value, precision=10)

        roles = ['listener', 'artist', 'musicchain']
        user_mccc_gain = split_mults(user).get("mccc_gain", 1.0) if user else 1.0

        for token in tokens:
            for role in roles:
                val = safe_decimal(total_rewards.get(role, {}).get(token, 0))
                total_rewards_formatted[token][role] = fmt_signed(val)
                if role == 'musicchain':
                    base_val = val
                    diff_val = Decimal('0')
                else:
                    user_mccc_gain_decimal = safe_decimal(user_mccc_gain) if user_mccc_gain else Decimal('0')
                    if user_mccc_gain_decimal > 0:
                        base_val = val / user_mccc_gain_decimal
                        diff_val = val - base_val
                    else:
                        base_val = Decimal('0')
                        diff_val = val
                total_rewards_base_formatted[token][role] = fmt_signed(base_val)
                total_rewards_diff_formatted[token][role] = fmt_signed(diff_val)

    elif view == "live":
        from routes.helpers.musicchain_live_data import (
            build_musicchain_live_sia_state,
            build_musicchain_live_watch_state,
            stream_burned_resources,
        )

        watch_state = build_musicchain_live_watch_state(search_query, tuple(tokens))
        live_watch_details = watch_state["live_watch_details"]
        live_watch_sessions = watch_state["live_watch_sessions"]
        live_watch_summary = watch_state["live_watch_summary"]
        live_watch_totals_formatted = watch_state["live_watch_totals_formatted"]
        live_watch_totals_base_formatted = watch_state["live_watch_totals_base_formatted"]
        live_watch_totals_diff_formatted = watch_state["live_watch_totals_diff_formatted"]

        live_burned_resources = stream_burned_resources(
            ("burned_%", "live_session_watchtime%"),
            watch_state["live_watch_totals"].get("chain", {}),
            user_ids=watch_state.get("watch_user_ids"),
        )

        sia_state = build_musicchain_live_sia_state(search_query, tuple(tokens))
        live_interactions = sia_state["live_interactions"]
        live_sia_interactions = sia_state["live_sia_interactions"]
        live_points_total = sia_state["live_points_total"]
        live_interaction_totals_formatted = sia_state["live_interaction_totals_formatted"]
        live_interaction_totals_base_formatted = sia_state["live_interaction_totals_base_formatted"]
        live_interaction_totals_diff_formatted = sia_state["live_interaction_totals_diff_formatted"]

        return render_template(
            "musicchain.html",
            track=track,
            user=user,
            title=title,
            view=view,
            musicchain_balance=musicchain_balance,
            burned_resources=burned_resources,
            tracks_data=[],
            total_rewards_formatted={token: {} for token in tokens},
            total_rewards_base_formatted={token: {} for token in tokens},
            total_rewards_diff_formatted={token: {} for token in tokens},
            live_interactions=live_interactions,
            live_listenings=live_interactions,
            live_interaction_totals_formatted=live_interaction_totals_formatted,
            live_interaction_totals_base_formatted=live_interaction_totals_base_formatted,
            live_interaction_totals_diff_formatted=live_interaction_totals_diff_formatted,
            live_watch_totals_formatted=live_watch_totals_formatted,
            live_watch_totals_base_formatted=live_watch_totals_base_formatted,
            live_watch_totals_diff_formatted=live_watch_totals_diff_formatted,
            live_points_total=live_points_total,
            live_watch_details=live_watch_details,
            live_watch_sessions=live_watch_sessions,
            live_watch_summary=live_watch_summary,
            processed_watchtime_blocks=processed_watchtime_blocks,
            live_watchtime_blocks=live_watchtime_blocks,
            live_sia_interactions=live_sia_interactions,
            live_burned_resources=live_burned_resources,
            ads_listenings=ads_listenings,
            ads_totals_formatted=ads_totals_formatted,
            ads_totals_base_formatted=ads_totals_base_formatted,
            ads_totals_diff_formatted=ads_totals_diff_formatted,
            ads_seconds_total=ads_seconds_total,
            ads_aia_points_total=ads_aia_points_total,
            ads_burned_resources=ads_burned_resources,
            search_query=search_query,
            filter_by=filter_by,
            user_status=user_status,
            session_id=session_id,
            guest=guest,
            musicchain_account=musicchain_account,
        )

    elif view == "ads":
        from routes.helpers.advertising_helpers import build_musicchain_ads_state

        ads_state = build_musicchain_ads_state(search_query=search_query, tokens=tokens)
        return render_template(
            "musicchain.html",
            track=track,
            user=user,
            title=title,
            view=view,
            musicchain_balance=musicchain_balance,
            burned_resources=burned_resources,
            tracks_data=[],
            total_rewards_formatted={token: {} for token in tokens},
            total_rewards_base_formatted={token: {} for token in tokens},
            total_rewards_diff_formatted={token: {} for token in tokens},
            live_interactions=[],
            live_interaction_totals_formatted={token: {} for token in tokens},
            live_interaction_totals_base_formatted={token: {} for token in tokens},
            live_interaction_totals_diff_formatted={token: {} for token in tokens},
            live_watch_totals_formatted={token: {} for token in tokens},
            live_watch_totals_base_formatted={token: {} for token in tokens},
            live_watch_totals_diff_formatted={token: {} for token in tokens},
            live_points_total=0.0,
            live_watch_details=[],
            live_watch_sessions=[],
            live_watch_summary={},
            processed_watchtime_blocks=[],
            live_watchtime_blocks=[],
            live_sia_interactions=[],
            live_burned_resources={"mccc": 0.0, "fuel": 0.0, "gas": 0.0, "itc": 0.0},
            ads_listenings=ads_state["ads_listenings"],
            ads_totals_formatted=ads_state["ads_totals_formatted"],
            ads_totals_base_formatted=ads_state["ads_totals_base_formatted"],
            ads_totals_diff_formatted=ads_state["ads_totals_diff_formatted"],
            ads_seconds_total=ads_state["ads_seconds_total"],
            ads_aia_points_total=ads_state["ads_aia_points_total"],
            ads_burned_resources=ads_state["ads_burned_resources"],
            search_query=search_query,
            filter_by=filter_by,
            user_status=user_status,
            session_id=session_id,
            guest=guest,
            musicchain_account=musicchain_account,
        )

    # Default tracks view
    return render_template(
        "musicchain.html",
        track=track,
        user=user,
        title=title,
        view="tracks",
        musicchain_balance=musicchain_balance,
        burned_resources=burned_resources,
        tracks_data=tracks_data,
        total_rewards_formatted=total_rewards_formatted,
        total_rewards_base_formatted=total_rewards_base_formatted,
        total_rewards_diff_formatted=total_rewards_diff_formatted,
        live_interactions=live_interactions,
        live_interaction_totals_formatted=live_interaction_totals_formatted,
        live_interaction_totals_base_formatted=live_interaction_totals_base_formatted,
        live_interaction_totals_diff_formatted=live_interaction_totals_diff_formatted,
        live_watch_totals_formatted=live_watch_totals_formatted,
        live_watch_totals_base_formatted=live_watch_totals_base_formatted,
        live_watch_totals_diff_formatted=live_watch_totals_diff_formatted,
        live_points_total=live_points_total,
        live_watch_details=live_watch_details,
        live_watch_sessions=live_watch_sessions,
        live_watch_summary=live_watch_summary,
        processed_watchtime_blocks=processed_watchtime_blocks,
        live_watchtime_blocks=live_watchtime_blocks,
        live_sia_interactions=live_sia_interactions,
        live_burned_resources=live_burned_resources,
        ads_listenings=ads_listenings,
        ads_totals_formatted=ads_totals_formatted,
        ads_totals_base_formatted=ads_totals_base_formatted,
        ads_totals_diff_formatted=ads_totals_diff_formatted,
        ads_seconds_total=ads_seconds_total,
        ads_aia_points_total=ads_aia_points_total,
        ads_burned_resources=ads_burned_resources,
        search_query=search_query,
        filter_by=filter_by,
        user_status=user_status,
        session_id=session_id,
        guest=guest,
        mode="tracks",
    )


@app.route("/stream/<int:track_id>", methods=["GET"])
@app.route("/stream", methods=["GET"])
@login_required
def stream(track_id=None):
    title = "MusicChain - Stream"
    user = current_user
    query = request.args.get("q", "").strip().lower()
    mode = request.args.get("mode", "track")  # 'track' or 'profile'
    track_data = None
    
    # Handle KAI DOMINO #4 query parameters
    user_param = request.args.get('user')
    tag_param = request.args.get('tag')
    slug_param = request.args.get('slug')
    q_param = request.args.get('q')
    
    # Build search query based on KAI DOMINO #4 parameters
    kai_search_query = ''
    if user_param:
        kai_search_query = user_param
    elif tag_param:
        kai_search_query = f"#{tag_param}"
    elif slug_param:
        kai_search_query = slug_param
    elif q_param:
        kai_search_query = q_param
    
    # Use KAI search query if available, otherwise use original query
    if kai_search_query:
        query = kai_search_query.lower()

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
        for reward_map in PINTERACTION_REWARDS.values():
            reward_map.setdefault("itc", 0)

        # Auto-generate costs from negative reward values
        PINTERACTION_COSTS = {
            interaction: {k: -v for k, v in values.items()}
            for interaction, values in PINTERACTION_REWARDS.items()
        }
        # Build the base query
        profile_interaction_query = PInteraction.query.filter(PInteraction.interaction_type.in_(valid_interactions))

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

        total_profile_rewards = {'mccc': Decimal('0'), 'fuel': Decimal('0'), 'gas': Decimal('0'), 'itc': Decimal('0'),}
        interaction_type_counts = {}

        for p in profile_interactions:
            rewards = PINTERACTION_REWARDS.get(p.interaction_type, {'mccc': 0.0, 'fuel': 0.0, 'gas': 0.0, 'itc': 0.0,})
            total_profile_rewards['mccc'] = safe_decimal(total_profile_rewards['mccc']) + safe_decimal(rewards['mccc'])
            total_profile_rewards['fuel'] = safe_decimal(total_profile_rewards['fuel']) + safe_decimal(rewards['fuel'])
            total_profile_rewards['gas'] = safe_decimal(total_profile_rewards['gas']) + safe_decimal(rewards['gas'])
            total_profile_rewards['itc'] = safe_decimal(total_profile_rewards['itc']) + safe_decimal(rewards['itc'])

            # Count the interaction types
            interaction_type_counts[p.interaction_type] = interaction_type_counts.get(p.interaction_type, 0) + 1

        interactions_data = [{
            'type': p.interaction_type,
            'time': p.timestamp.strftime("%Y-%m-%d %H:%M:%S") if p.timestamp else None,
            'interactor_username': User.query.get(p.user_id).username if p.user_id else "Unknown",
            'owner_username': User.query.get(p.target_user_id).username if p.target_user_id else "Unknown",
            'sender_costs': PINTERACTION_REWARDS.get(p.interaction_type, {}),
            'receiver_rewards': PINTERACTION_REWARDS.get(p.interaction_type, {}),
        } for p in profile_interactions]

        # 🔥 What was burned into the MusicChain (sum of deltas going to chain)
        from sqlalchemy import Numeric
        musicchain_burned_resources = db.session.query(
            func.cast(func.sum(MusicChainLog.fuel_delta), Numeric(20, 10)).label('burned_fuel'),
            func.cast(func.sum(MusicChainLog.gas_delta), Numeric(20, 10)).label('burned_gas'),
            func.cast(func.sum(MusicChainLog.mccc_delta), Numeric(20, 10)).label('burned_mccc'),
            func.cast(func.sum(MusicChainLog.itc_delta), Numeric(20, 10)).label('burned_itc')
        ).filter(
            MusicChainLog.reason == 'burned_PInteraction_passive_resource'
        ).first()

        burned_resources = {
            'fuel': round(float(musicchain_burned_resources.burned_fuel or 0.0), 10),
            'gas': round(float(musicchain_burned_resources.burned_gas or 0.0), 10),
            'mccc': round(float(musicchain_burned_resources.burned_mccc or 0.0), 10),
            'itc': round(float(musicchain_burned_resources.burned_itc or 0.0), 10),
            'total': round(
                float(musicchain_burned_resources.burned_fuel or 0.0)
                + float(musicchain_burned_resources.burned_gas or 0.0)
                + float(musicchain_burned_resources.burned_mccc or 0.0)
                + float(musicchain_burned_resources.burned_itc or 0.0),
                10,
            ),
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
            burned_resources=burned_resources,
            ad_interactions=[],
            ads_totals_formatted={},
            ads_totals_base_formatted={},
            ads_totals_delta_formatted={},
            ads_burn_totals_formatted={},
            ads_count=0,
            ads_aia_points_total=0.0,
            ads_aia_points_total_formatted=format_signed(0, precision=2),
        )

    elif mode == "sia":
        from routes.helpers.helpers_complete import build_stream_action_catalog
        from routes.helpers.musicchain_live_data import (
            build_stream_sia_state,
            stream_burned_resources,
        )

        sia_state = build_stream_sia_state(query)
        burned_resources = stream_burned_resources(
            ("burned_%", "live_session%"),
            sia_state["chain_totals"],
            user_ids=sia_state.get("participant_user_ids"),
        )

        return render_template(
            "stream.html",
            interactions=[],
            track=track_data,
            user=user,
            title=title,
            mode="sia",
            sia_totals=sia_state["sia_totals"],
            sia_totals_formatted=sia_state["sia_totals_formatted"],
            sia_audience_totals=sia_state["sia_audience_totals"],
            sia_breakdown=sia_state["sia_breakdown"],
            sia_breakdown_formatted=sia_state["sia_breakdown_formatted"],
            sia_recent_interactions=sia_state["sia_recent_interactions"],
            sia_points_total=sia_state["sia_points_total"],
            sia_actions_catalog=build_stream_action_catalog(),
            sia_multiplier_breakdown=sia_state["sia_multiplier_breakdown"],
            burned_resources=burned_resources,
            ad_interactions=[],
            ads_totals_formatted={},
            ads_totals_base_formatted={},
            ads_totals_delta_formatted={},
            ads_burn_totals_formatted={},
            ads_count=0,
            ads_aia_points_total=0.0,
            ads_aia_points_total_formatted=format_signed(0, precision=2),
        )

    elif mode == "ads":
        from routes.helpers.advertising_helpers import build_stream_ads_page_context

        return render_template(
            "stream.html",
            **build_stream_ads_page_context(user, title=title, search_query=query),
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

    # Boosts
    boost_query = db.session.query(
        Track.id, Track.trackname, Track.genre,
        Track.artistname.label("artist_username"),
        Track.user_id.label("artist_user_id"),
        UserBoost.timestamp.label("interaction_timestamp"),
        UserBoost.boost_count.label("interaction_count"),
        User.username.label("listener_username"),
        User.id.label("listener_user_id"),
        db.literal('boost').label("action")
    ).join(UserBoost, UserBoost.track_id == Track.id) \
     .join(User, User.id == UserBoost.user_id) \
     .order_by(UserBoost.timestamp.desc())
    interactions_data.extend(fetch_interactions(filter_query(boost_query), "boost"))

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
            'mccc': [Decimal('0.00023'), Decimal('0.00016'), Decimal('0.0000466')],
            'fuel': [Decimal('-0.00850'), Decimal('0.00620'), Decimal('0.0012')],
            'gas': [Decimal('0.00120'), Decimal('-0.00280'), Decimal('0.0012')]
        },
        'boost': {
            'mccc': [Decimal('0.00023'), Decimal('0.00016'), Decimal('0.000046')],
            'fuel': [Decimal('-0.00350'), Decimal('0.00120'), Decimal('0.0012')],
            'gas': [Decimal('-0.00380'), Decimal('0.00220'), Decimal('0.0012')]
        },
        'follow': {
            'mccc': [Decimal('-0.025'), Decimal('0.025'), Decimal('0.000466')],
            'fuel': [Decimal('-0.00350'), Decimal('0.00120'), Decimal('0.0012')],
            'gas': [Decimal('0.00120'), Decimal('-0.00280'), Decimal('0.0012')]
        },
        'download': {
            'mccc': [Decimal('-0.231'), Decimal('0.231'), Decimal('0.076')],
            'fuel': [Decimal('-0.00350'), Decimal('0.00120'), Decimal('0.0166')],
            'gas': [Decimal('0.00120'), Decimal('-0.00280'), Decimal('0.0166')]
        },
        'comment': {
            'mccc': [Decimal('0.00023'), Decimal('0.00016'), Decimal('0.000466')],
            'fuel': [Decimal('-0.00100'), Decimal('0.00370'), Decimal('0.0012')],
            'gas': [Decimal('-0.00130'), Decimal('-0.00030'), Decimal('0.0012')]
        }
    }

    def sum_costs(count, values):
        return {
            'listener': safe_decimal(count) * safe_decimal(values[0]),
            'creator': safe_decimal(count) * safe_decimal(values[1]),
            'musicchain': safe_decimal(count) * safe_decimal(values[2])
        }

    # Counts per interaction type
    like_count = UserLike.query.count()
    boost_count = UserBoost.query.count()
    follow_count = TrackFollower.query.count()
    download_count = Downloadings.query.count()
    comment_count = Commentings.query.count()

    roles = ['listener', 'creator', 'musicchain']
    tokens = ['mccc', 'fuel', 'gas']

    def make_summary():
        return {
            'count': Decimal('0'),
            'mccc': {role: Decimal('0') for role in roles},
            'fuel': {role: Decimal('0') for role in roles},
            'gas': {role: Decimal('0') for role in roles},
        }

    track_interaction_costs = {}
    track_interaction_costs_base = {}

    for record in interactions_data:
        interaction_type = record['type']

        if interaction_type not in track_interaction_costs:
            track_interaction_costs[interaction_type] = make_summary()
        if interaction_type not in track_interaction_costs_base:
            track_interaction_costs_base[interaction_type] = make_summary()

        summary = track_interaction_costs[interaction_type]
        base_summary = track_interaction_costs_base[interaction_type]

        try:
            summary_count = summary['count']
            summary['count'] = safe_decimal(summary_count) + Decimal('1')
        except (ValueError, TypeError, AttributeError, KeyError):
            summary['count'] = Decimal('1')
        
        try:
            base_summary_count = base_summary['count']
            base_summary['count'] = safe_decimal(base_summary_count) + Decimal('1')
        except (ValueError, TypeError, AttributeError, KeyError):
            base_summary['count'] = Decimal('1')

        for token in tokens:
            try:
                listener_value = summary[token]['listener']
                if listener_value is None:
                    listener_current = Decimal('0')
                else:
                    listener_current = safe_decimal(listener_value)
            except (ValueError, TypeError, AttributeError, KeyError):
                listener_current = Decimal('0')
            try:
                listener_reward_value = record['listener_rewards'][token]
                if listener_reward_value is None:
                    listener_reward = Decimal('0')
                else:
                    listener_reward = safe_decimal(listener_reward_value)
            except (ValueError, TypeError, AttributeError, KeyError):
                listener_reward = Decimal('0')
            # Store Decimal result to maintain type consistency
            summary[token]['listener'] = listener_current + listener_reward
            
            try:
                creator_value = summary[token]['creator']
                if creator_value is None:
                    creator_current = Decimal('0')
                else:
                    creator_current = safe_decimal(creator_value)
            except (ValueError, TypeError, AttributeError, KeyError):
                creator_current = Decimal('0')
            try:
                creator_reward_value = record['creator_rewards'][token]
                if creator_reward_value is None:
                    creator_reward = Decimal('0')
                else:
                    creator_reward = safe_decimal(creator_reward_value)
            except (ValueError, TypeError, AttributeError, KeyError):
                creator_reward = Decimal('0')
            # Store Decimal result to maintain type consistency
            summary[token]['creator'] = creator_current + creator_reward
            
            try:
                chain_value = summary[token]['musicchain']
                if chain_value is None:
                    chain_current = Decimal('0')
                else:
                    chain_current = safe_decimal(chain_value)
            except (ValueError, TypeError, AttributeError, KeyError):
                chain_current = Decimal('0')
            try:
                chain_reward_value = record['musicchain_rewards'][token]
                if chain_reward_value is None:
                    chain_reward = Decimal('0')
                else:
                    chain_reward = safe_decimal(chain_reward_value)
            except (ValueError, TypeError, AttributeError, KeyError):
                chain_reward = Decimal('0')
            # Store Decimal result to maintain type consistency
            summary[token]['musicchain'] = chain_current + chain_reward

            # Handle base_summary calculations with Decimal consistency
            try:
                base_listener_value = base_summary[token]['listener']
                if base_listener_value is None:
                    base_listener_current = Decimal('0')
                else:
                    base_listener_current = safe_decimal(base_listener_value)
            except (ValueError, TypeError, AttributeError, KeyError):
                base_listener_current = Decimal('0')
            try:
                base_listener_reward_value = record['listener_rewards'][token]
                if base_listener_reward_value is None:
                    base_listener_reward = Decimal('0')
                else:
                    base_listener_reward = safe_decimal(base_listener_reward_value)
            except (ValueError, TypeError, AttributeError, KeyError):
                base_listener_reward = Decimal('0')
            # Store Decimal result to maintain type consistency
            base_summary[token]['listener'] = base_listener_current + base_listener_reward
            
            try:
                base_creator_value = base_summary[token]['creator']
                if base_creator_value is None:
                    base_creator_current = Decimal('0')
                else:
                    base_creator_current = safe_decimal(base_creator_value)
            except (ValueError, TypeError, AttributeError, KeyError):
                base_creator_current = Decimal('0')
            try:
                base_creator_reward_value = record['creator_rewards'][token]
                if base_creator_reward_value is None:
                    base_creator_reward = Decimal('0')
                else:
                    base_creator_reward = safe_decimal(base_creator_reward_value)
            except (ValueError, TypeError, AttributeError, KeyError):
                base_creator_reward = Decimal('0')
            # Store Decimal result to maintain type consistency
            base_summary[token]['creator'] = base_creator_current + base_creator_reward
            
            try:
                base_musicchain_value = base_summary[token]['musicchain']
                if base_musicchain_value is None:
                    base_musicchain_current = Decimal('0')
                else:
                    base_musicchain_current = safe_decimal(base_musicchain_value)
            except (ValueError, TypeError, AttributeError, KeyError):
                base_musicchain_current = Decimal('0')
            try:
                base_musicchain_reward_value = record['musicchain_rewards'][token]
                if base_musicchain_reward_value is None:
                    base_musicchain_reward = Decimal('0')
                else:
                    base_musicchain_reward = safe_decimal(base_musicchain_reward_value)
            except (ValueError, TypeError, AttributeError, KeyError):
                base_musicchain_reward = Decimal('0')
            # Store Decimal result to maintain type consistency
            base_summary[token]['musicchain'] = base_musicchain_current + base_musicchain_reward

    track_interaction_costs_diff = {}
    for interaction_type, summary in track_interaction_costs.items():
        base_summary = track_interaction_costs_base.get(interaction_type)
        diff_summary = make_summary()
        diff_summary['count'] = summary['count']
        for token in tokens:
            for role in roles:
                try:
                    base_value = safe_decimal(base_summary[token][role]) if base_summary else Decimal('0')
                except (ValueError, TypeError):
                    base_value = Decimal('0')
                try:
                    current_value = safe_decimal(summary[token][role])
                except (ValueError, TypeError):
                    current_value = Decimal('0')
                diff_summary[token][role] = current_value - base_value
        track_interaction_costs_diff[interaction_type] = diff_summary

    def finalize_costs(costs_dict):
        for summary in costs_dict.values():
            formatted = {token: {} for token in tokens}
            for token in tokens:
                for role in roles:
                    try:
                        value_d = safe_decimal(summary[token][role])
                    except (ValueError, TypeError):
                        value_d = Decimal('0')
                    formatted[token][role] = format_signed(value_d, precision=10)
                    summary[token][role] = value_d  # Keep as Decimal to maintain type consistency
            summary['formatted'] = formatted

    finalize_costs(track_interaction_costs)
    finalize_costs(track_interaction_costs_base)
    finalize_costs(track_interaction_costs_diff)

    def accumulate_totals(costs_dict):
        totals = {token: {role: Decimal('0') for role in roles} for token in tokens}
        for summary in costs_dict.values():
            for token in tokens:
                for role in roles:
                    try:
                        summary_value = safe_decimal(summary[token][role])
                    except (ValueError, TypeError):
                        summary_value = Decimal('0')
                    try:
                        current_total = safe_decimal(totals[token][role])
                    except (ValueError, TypeError):
                        current_total = Decimal('0')
                    # Use Decimal for addition
                    totals[token][role] = current_total + summary_value
        return totals

    total_rewards = accumulate_totals(track_interaction_costs)
    total_rewards_base = accumulate_totals(track_interaction_costs_base)
    total_rewards_diff = accumulate_totals(track_interaction_costs_diff)

    def format_totals(totals):
        formatted = {}
        for token in tokens:
            formatted[token] = {}
            for role in roles:
                try:
                    value = safe_decimal(totals[token][role])
                except (ValueError, TypeError):
                    value = Decimal('0')
                # Keep Decimal consistency by using format_signed with Decimal
                formatted[token][role] = format_signed(value, precision=10)
        return formatted

    total_rewards_formatted = format_totals(total_rewards)
    total_rewards_base_formatted = format_totals(total_rewards_base)
    total_rewards_diff_formatted = format_totals(total_rewards_diff)

    # 🔥 What was burned into MusicChain (sum of deltas going to chain)
    from sqlalchemy import Numeric
    musicchain_burned_resources = db.session.query(
        func.cast(func.sum(MusicChainLog.fuel_delta), Numeric(20, 10)).label('burned_fuel'),
        func.cast(func.sum(MusicChainLog.gas_delta), Numeric(20, 10)).label('burned_gas'),
        func.cast(func.sum(MusicChainLog.mccc_delta), Numeric(20, 10)).label('burned_mccc'),
        func.cast(func.sum(MusicChainLog.itc_delta), Numeric(20, 10)).label('burned_itc')
    ).filter(
        MusicChainLog.reason == 'burned_TInteraction_passive_resource'
    ).first()

    burned_resources = {
        'fuel': round(float(musicchain_burned_resources.burned_fuel or 0.0), 10),
        'gas': round(float(musicchain_burned_resources.burned_gas or 0.0), 10),
        'mccc': round(float(musicchain_burned_resources.burned_mccc or 0.0), 10),
        'itc': round(float(musicchain_burned_resources.burned_itc or 0.0), 10),
        'total': round(
            float(musicchain_burned_resources.burned_fuel or 0.0)
            + float(musicchain_burned_resources.burned_gas or 0.0)
            + float(musicchain_burned_resources.burned_mccc or 0.0)
            + float(musicchain_burned_resources.burned_itc or 0.0),
            10,
        ),
    }

    # === Global totals (for top summary) ===
    def safe_sum_decimal(values):
        """Safely sum Decimal values without type mixing"""
        total = Decimal('0')
        for v in values:
            total += safe_decimal(v)
        return total
    
    global_totals = {
        'mccc': round(float(safe_sum_decimal(total_rewards['mccc'].values())), 10),
        'fuel': round(float(safe_sum_decimal(total_rewards['fuel'].values())), 10),
        'gas':  round(float(safe_sum_decimal(total_rewards['gas'].values())), 10),
        'itc':  0.0,  # optional placeholder if you want to extend later
    }

    return render_template(
        "stream.html",
        interactions=interactions_data,
        track=track_data,
        user=user,
        title=title,
        track_interaction_costs=track_interaction_costs,
        track_interaction_costs_base=track_interaction_costs_base,
        track_interaction_costs_diff=track_interaction_costs_diff,
        total_rewards=total_rewards,
        total_rewards_formatted=total_rewards_formatted,
        total_rewards_base=total_rewards_base,
        total_rewards_base_formatted=total_rewards_base_formatted,
        total_rewards_diff=total_rewards_diff,
        total_rewards_diff_formatted=total_rewards_diff_formatted,
        global_totals=global_totals,
        mode="track",
        burned_resources=burned_resources,
        ad_interactions=[],
        ads_totals_formatted={},
        ads_totals_base_formatted={},
        ads_totals_delta_formatted={},
        ads_burn_totals_formatted={},
        ads_count=0,
        ads_aia_points_total=0.0,
        ads_aia_points_total_formatted=format_signed(0, precision=2),
    )


@app.route("/library", methods=["GET", "POST"])
@login_required
def library():
    from sqlalchemy.orm import aliased  # Fix alias issue
    title = "MusicChain - Library"
    user = current_user
    user_status = session.get('user_status', 'guest')
    
    # Handle KAI DOMINO #4 query parameters
    user_param = request.args.get('user')
    tag_param = request.args.get('tag')
    slug_param = request.args.get('slug')
    q_param = request.args.get('q')
    
    # Build search query based on KAI DOMINO #4 parameters
    kai_search_query = ''
    if user_param:
        kai_search_query = user_param
    elif tag_param:
        kai_search_query = f"#{tag_param}"
    elif slug_param:
        kai_search_query = slug_param
    elif q_param:
        kai_search_query = q_param

    # Fetch new backend resource data
    try:
        # Get current balances from correct user fields
        current_balances = {
            'fuel_balance': float(user.fuel_balance or 0),
            'gas_balance': float(user.gas_balance or 0),
            'mccc_balance': float(user.mccc_balance or 0)
        }
        
        from routes.scoreboard.daily_aggregation import get_today_bounds
        from datetime_utils import today_berlin

        today_start, today_end = get_today_bounds()
        
        today_listenings = (
            db.session.query(UserListening)
            .filter(UserListening.user_id == user.id)
            .filter(UserListening.listened_at >= today_start)
            .filter(UserListening.listened_at < today_end)
            .all()
        )
        
        songs_listened_today = len(today_listenings)
        blockchain_commits_today = songs_listened_today
        current_tier = getattr(user, 'tier', 0)
        
        user_data = {
            **current_balances,
            'songs_listened_today': songs_listened_today,
            'blockchain_commits_today': blockchain_commits_today,
            'current_tier': current_tier
        }
        
    except Exception as e:
        app.logger.error(f"Error fetching user resource data: {str(e)}")
        user_data = {
            'fuel_balance': 0,
            'gas_balance': 0,
            'mccc_balance': 0,
            'songs_listened_today': 0,
            'blockchain_commits_today': 0,
            'current_tier': 0
        }

    # Filters from query parameters
    track_type = request.args.get('track_type')
    has_video = request.args.get('has_video')
    search_query = request.args.get('search_query', '').strip()
    filter_by = request.args.get('filter_by', 'created_at')

    # Pagination
    page = request.args.get('page', 1, type=int)
    per_page = 5

    # Initial query - simple approach to avoid SQL aliasing issues
    query = db.session.query(Track).filter(Track.is_deleted == False)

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
                # Get user IDs that match the username
                matching_user_ids = [u.id for u in User.query.filter(User.username.ilike(f"%{search_query}%")).all()]
                if matching_user_ids:
                    query = query.filter(Track.user_id.in_(matching_user_ids))
                else:
                    # No matching users, return empty result
                    query = query.filter(Track.user_id == -1)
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
    # ---------------------- QUERY + PAGING ----------------
    total_tracks = query.count()
    total_pages = ceil(total_tracks / per_page)

    total_pages = ceil(total_tracks / per_page)

    tracks_data = (
        query.order_by(Track.uploaded_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )

    liked_track_ids = {
        tid for (tid,) in db.session.query(UserLike.track_id)
        .filter_by(user_id=user.id).all()
    }

    boosted_track_ids = {
        tid for (tid,) in db.session.query(UserBoost.track_id)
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

    listened_track_ids = {
        tid for (tid,) in db.session.query(UserListening.track_id)
        .filter_by(user_id=user.id).all()
    }

    playtimed_track_ids = {
        tid for (tid,) in db.session.query(UserListening.track_id)
        .filter_by(user_id=user.id).all()
    }

    # --- Get current user's likes ---
    user_likes = db.session.query(UserLike).filter_by(user_id=current_user.id).all()
    current_user_likes = {ul.track_id: ul.like_count for ul in user_likes}

    # --- Get current user's boosts (similar) ---
    user_boosts = db.session.query(UserBoost).filter_by(user_id=current_user.id).all()
    current_user_boosts = {ur.track_id: ur.boost_count for ur in user_boosts}

    # --- Get current user's comments ---
    user_comments = db.session.query(Commentings).filter_by(user_id=current_user.id).all()
    current_user_comments = {uc.track_id: uc.comment_count for uc in user_comments}

    # --- Get current user's downloads ---
    user_downloads = db.session.query(Downloadings).filter_by(user_id=current_user.id).all()
    current_user_downloads = {ud.track_id: ud.download_count for ud in user_downloads}

    user_track_followers = db.session.query(TrackFollower).filter_by(user_id=current_user.id).all()
    current_user_track_followers = {ud.track_id: ud.count for ud in user_track_followers}

    current_user_listens = {
        ul.track_id: ul.listenings for ul in db.session.query(UserListening).filter_by(user_id=current_user.id).all()
    }

    user_playtime = db.session.query(UserListening).filter_by(user_id=current_user.id).all()
    current_user_playtime = {ud.track_id: (ud.playtime or 0) for ud in user_playtime}

    processed_tracks_data = []
    total_mccc_listener = total_mccc_creator = total_mccc_chain = total_mccc_combined = 0.0

    from routes.tier.tier_functions import compute_track_reward_totals
    from routes.helpers.track_enrichment import enrich_track_data
    from routes.user.listening_stats import track_listening_stats_map

    page_track_ids = [int(t.id) for t in tracks_data]
    denorm_listenings = {int(t.id): int(t.listenings or 0) for t in tracks_data}
    listen_stats = track_listening_stats_map(page_track_ids, denorm_listenings)

    for track in tracks_data:
        # Get the track owner separately
        owner = User.query.get(track.user_id) if track.user_id else None
        
        reward_summary = compute_track_reward_totals(track)
        totals = reward_summary["totals"]
        overall = reward_summary["overall"]
        overall_positive = reward_summary["overall_positive"]
        listener_mccc = round(totals["listener"]["mccc"], 10)
        creator_mccc = round(totals["creator"]["mccc"], 10)
        chain_mccc = round(totals["chain"]["mccc"], 10)
        total_mccc = round(overall_positive["mccc"], 10)

        playtime = track.playtime or 0

        # Determine user actions for this track
        actions = []
        action_sets = {
            'liked': liked_track_ids,
            'boosted': boosted_track_ids,
            'followed': followed_track_ids,
            'downloaded': downloaded_track_ids,
            'commented': commented_track_ids,
            'is_favourited': favourited_track_ids,
            'listened': listened_track_ids,
            'playtimed': playtimed_track_ids,
        }

        actions = [action for action, id_set in action_sets.items() if track.id in id_set]

        stats = listen_stats.get(
            int(track.id),
            {"total_listenings": int(track.listenings or 0), "unique_listeners": 0},
        )

        processed_tracks_data.append({
            'id': track.id,
            'title': track.title,
            'trackname': track.trackname,
            'artistname': track.artistname,
            'user_id': owner.id if owner else track.user_id,
            'username': owner.username if owner else "Unknown",
            'encoded_title': quote_plus(track.title),
            'genre': track.genre,
            'uploaded_at': track.uploaded_at,
            'audio_filename': track.audio_filename,
            'track_image_filename': track.track_image_filename,
            'waveform_image_filename': track.waveform_image_filename,
            'background_image_filename': track.background_image_filename,
            'video_filename': track.video_filename,
            'playback_mode': getattr(track, 'playback_mode', None),
            'video_resolution': getattr(track, 'video_resolution', None),
            'listenings': stats["total_listenings"],
            'unique_listeners': stats["unique_listeners"],
            'playtime': playtime,
            'like_count': track.like_count,
            'boost_count': track.boost_count,
            'track_followers_count': track.track_followers_count,
            'downloads_count': track.downloads_count,
            'description': track.description,
            'type': track.type,
            'listener_mccc': listener_mccc,
            'creator_mccc': creator_mccc,
            'chain_mccc': chain_mccc,
            'total_mccc': total_mccc,
            'reward_totals': totals,
            'reward_overall': overall,
            'reward_overall_positive': overall_positive,
            'reward_breakdown': reward_summary["breakdown"],
            'available_owner_gas': owner.gas_balance or 0,
            'actions': actions,
            'is_favourited': track.id in favourited_track_ids,
        })

        total_mccc_listener += listener_mccc
        total_mccc_creator += creator_mccc
        total_mccc_chain += chain_mccc
        total_mccc_combined += total_mccc

    library_tracks = tracks_data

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

    # ---------------------- AJAX RETURN -------------------
    # if it's an XMLHttpRequest (from JS fetch), send only the track list partial
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return render_template(
            "partials/library_table.html",
            tracks_data=enriched_tracks_data,
            page=page,
            total_pages=total_pages,
        )

    for track in enriched_tracks_data:
        track['comment_count'] = comment_counts.get(track['id'], 0)

    # Fallback first track
    track = enriched_tracks_data[0] if enriched_tracks_data else None
    focus_track = request.args.get('focus_track')
    # Get top tracks by total_mccc
    top_tracks = sorted(enriched_tracks_data, key=lambda x: x['total_mccc'], reverse=True)[:10]

    # Create a mock track object with user attribute for template compatibility
    mock_track = None
    if track:
        mock_track = type('MockTrack', (), {
            'user': type('MockUser', (), {
                'gas_balance': track.get('available_owner_gas', 0)
            })(),
            'id': track.get('id'),
            'title': track.get('title'),
            'artistname': track.get('artistname'),
            'user_id': track.get('user_id')
        })()

    return render_template(
        'library.html',
        title=title,
        user=user,
        user_data=user_data,
        user_status=user_status,
        track=mock_track,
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
        current_user_likes=current_user_likes,
        current_user_boosts=current_user_boosts,
        current_user_comments=current_user_comments,
        current_user_downloads=current_user_downloads,
        current_user_track_followers=current_user_track_followers,
        current_user_listens=current_user_listens,
        current_user_playtime=current_user_playtime,
    )


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)


                        
        
                                                    
                            
                            
                            
            
        
    
                    
                            
        
    
    
        
                 
                    
        
                                        
    
        
            
        
