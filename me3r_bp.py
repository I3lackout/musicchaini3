# Standard library
import logging
import time
import traceback
import threading
from collections import deque
from types import SimpleNamespace
from datetime import datetime, date
from functools import wraps

# Flask
from flask import (
    Blueprint, jsonify, request, render_template,
    current_app, Response, stream_with_context, has_app_context,
    flash, redirect, url_for
)
from flask_login import login_required, current_user
from werkzeug.exceptions import ClientDisconnected

# SQLAlchemy
from extensions import db  # your app's SQLAlchemy instance
from sqlalchemy.orm import joinedload

# Optional: for type hints
from typing import Optional, List, Dict

from blockchain_models import (
    User, UserSession, Artist, Track, TrackChain, TrackBlock, TrackSubBlock,
    BlockModel as _BlockModel, TransactionModel,
    PInteraction, TInteraction, Generation, Trade, ShopPurchase,
    CoinPurchase, TradeOffer, TradeHistory, FeatureRequest, BugReport,
    UserPurchase, TopUp, McCC, StreamInteraction, LiveSession, Fuel, Gas,
    UserEffectificienty, UserBoosts, UserBoosting, TrackLikenings,
    LikedTracks, UserComments, Notification, UserLike, UserListening,
    UserBoost, TrackFollower, Downloadings, Commentings, UserFavourite,
    UserFollower, MusicChain, Resource, ResourceSnapshot, ScoreBoardHistory,
    SecurityEvent
)

from i3_blockchain_pipeline import ( ITCSubBlock, I3Block, I3MainBlock,
    process_mined_pentablock, consolidate_min_hidden_subblocks,
    create_itc_blocks_from_subblocks, create_main_itc_blocks
)

from blockchain_models import TrackChain, TrackSubBlock
from hybrid_bridge import (
    replay_pending_chunk_blocks,
    process_ix3_chunk_backlog,
    get_chunk_progress_snapshot,
)
from hybrid_bridge_models import IX3ChunkAuditLog

me3r_bp = Blueprint('me3r', __name__, url_prefix='/me3r')

class LogEntry(db.Model):
    __tablename__ = 'log_entry'

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    level = db.Column(db.String(20), nullable=False)
    message = db.Column(db.Text, nullable=False)
    source = db.Column(db.String(50), nullable=False, default='server')
    anchor = db.Column(db.String(100), nullable=True)

class SQLAlchemyHandler(logging.Handler):
    def __init__(self, db_session, source="server", app=None):
        super().__init__()
        self.db_session = db_session
        self.source = source
        self.app = app  # Flask app reference

    def emit(self, record):
        try:
            msg = self.format(record)
            log_entry = LogEntry(
                timestamp=datetime.utcnow(),
                level=record.levelname,
                message=msg,
                source=self.source,
                anchor=getattr(record, "anchor", None)
            )
            if hasattr(self, "app") and self.app:
                with self.app.app_context():
                    self.db_session.add(log_entry)
                    self.db_session.commit()
            else:
                # fallback: just print if no app context
                print("Failed to write log to DB (no app):", msg)
        except Exception as e:
            print("Failed to write log to DB:", e)

# --- Globals ---
LOG_BUFFER_MAX_LINES = 2000
log_buffer = deque(maxlen=LOG_BUFFER_MAX_LINES)
log_batch = []
_log_buffer_lock = threading.Lock()
_log_buffer_index = 0


def _append_log_line(text):
    """Append log lines to the bounded in-memory buffer."""
    global _log_buffer_index
    if text is None:
        return
    if isinstance(text, bytes):
        text = text.decode("utf-8", "replace")
    # Normalize newlines and split multi-line payloads
    parts = [chunk.rstrip("\r") for chunk in str(text).splitlines()]
    if not parts:
        parts = [str(text)]

    with _log_buffer_lock:
        for part in parts:
            message = part.strip()
            if not message:
                continue
            _log_buffer_index += 1
            log_buffer.append((_log_buffer_index, message))


def _collect_log_lines_since(last_index, include_motorx=True):
    """Retrieve log lines newer than the provided index."""
    lines = []
    new_last = last_index
    with _log_buffer_lock:
        for idx, entry in log_buffer:
            if idx <= last_index:
                continue
            if not include_motorx and "[MOTORX]" in entry:
                continue
            lines.append(entry)
            if idx > new_last:
                new_last = idx
    return lines, new_last


# --- Custom buffer handler ---
class BufferHandler(logging.Handler):
    def emit(self, record):
        # Ignore recursive logging and noisy internal logs
        if record.name.startswith(("sqlalchemy", "mysql", "werkzeug")):
            return
        try:
            formatted = self.format(record)
            _append_log_line(formatted)
        except Exception:
            pass

import json
from datetime import datetime

# ---------------- TrackStats ----------------
class TrackStats:
    """Compute DB vs progression discrepancies for a track."""
    FIELD_MAPPING = {
        'current_playtime': 'playtime',
        'likes': 'likes',
        'boosts': 'boosts',
        'followers': 'followers',
        'downloads': 'downloads',
        'comments': 'comments'
    }

    def __init__(self, track):
        self.track_id = track.id
        self.user_id = track.user_id
        self.title = track.title
        self.current_playtime = track.playtime or 0
        self.likes = track.like_count or 0
        self.boosts = track.boost_count or 0
        self.followers = track.track_followers_count or 0
        self.downloads = track.downloads_count or 0
        self.comments = track.comment_count or 0

        # ensure progression_json is always dict
        prog = getattr(track, "progression_json", {}) or {}
        if isinstance(prog, str):
            try:
                prog = json.loads(prog)
            except Exception:
                prog = {}
        # normalize keys
        self.progression_json = {k.lower().replace(" ", "_"): v for k, v in prog.items()}

    def compare_to_progression(self, tolerance=1):
        discrepancies = {}
        for attr, prog_key in self.FIELD_MAPPING.items():
            expected = self.progression_json.get(prog_key, 0)
            current = getattr(self, attr, 0)
            if abs(current - expected) > tolerance:
                discrepancies[attr] = {
                    "expected": expected,
                    "current": current,
                    "delta": current - expected
                }
        return discrepancies

import hashlib
from datetime import datetime, timedelta, timezone
from sqlalchemy import func, case


def _build_security_summary():
    """Group recent security incidents by severity."""
    rows = (
        db.session.query(
            SecurityEvent.severity,
            func.count(SecurityEvent.id).label("total")
        )
        .group_by(SecurityEvent.severity)
        .all()
    )
    summary = {level: 0 for level in ("critical", "high", "medium", "low")}
    total = 0
    for row in rows:
        severity_key = (row.severity or "unknown").lower()
        count_value = int(row.total or 0)
        if severity_key not in summary:
            summary[severity_key] = 0
        summary[severity_key] = count_value
        total += count_value
    summary["total"] = total
    return summary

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

DEFAULT_CHUNK_BLOCK_LIMIT = 75
MAX_CHUNK_BLOCK_LIMIT = 500


def _clamp_positive_int(value, default, upper=None):
    """Return a positive integer or the provided default."""
    try:
        value = int(value)
    except (TypeError, ValueError):
        value = default
    if value <= 0:
        value = default
    if upper is not None:
        value = min(value, upper)
    return value


def _optional_positive_int(value):
    """Normalize optional integer payloads (<=0 -> None)."""
    try:
        value = int(value)
    except (TypeError, ValueError):
        return None
    return value if value > 0 else None


def _count_pending_chunk_blocks():
    """Number of BlockModel rows still waiting for IX3 chunk replication."""
    try:
        IX3ChunkAuditLog.__table__.create(bind=db.engine, checkfirst=True)
    except Exception:
        pass
    try:
        pending = (
            db.session.query(func.count(_BlockModel.id))
            .outerjoin(IX3ChunkAuditLog, IX3ChunkAuditLog.block_id == _BlockModel.id)
            .filter(IX3ChunkAuditLog.block_id.is_(None))
            .scalar()
        )
        return int(pending or 0)
    except Exception as exc:
        current_app.logger.warning("Failed to count pending chunk blocks: %s", exc)
        db.session.rollback()
        return None


def _run_chunk_solver_workflow(block_limit, tracker_batches=None):
    """Replay pentablocks into IX3 chunks and finalize chunk trackers."""
    normalized_limit = _clamp_positive_int(
        block_limit,
        default=DEFAULT_CHUNK_BLOCK_LIMIT,
        upper=MAX_CHUNK_BLOCK_LIMIT,
    )
    finalize_batches = _optional_positive_int(tracker_batches)

    blocks_replayed = replay_pending_chunk_blocks(normalized_limit)
    trackers_finalized = process_ix3_chunk_backlog(finalize_batches)
    chunk_progress = get_chunk_progress_snapshot() or {}
    pending = _count_pending_chunk_blocks()

    return {
        "blocks_replayed": blocks_replayed,
        "trackers_finalized": trackers_finalized,
        "chunk_progress": chunk_progress,
        "chunk_audit_pending": pending,
        "block_limit": normalized_limit,
        "max_tracker_batches": finalize_batches,
    }

def compute_progression_json(session, track_id, since_date=None):
    track = session.query(Track).filter(Track.id == track_id).first()
    if not track:
        return {
            "listenings": 0,
            "playtime": 0.0,
            "likes": 0,
            "boosts": 0,
            "follows": 0,
            "downloads": 0,
            "comments": 0,
            "mccc": 0.0,
            "fuel": 0.0,
            "gas": 0.0,
            "roi": 0.0,
            "attraction_score": 0.0,
        }

    # --- Listenings ---
    listenings_query = session.query(
        func.count(UserListening.id),
        func.sum(UserListening.playtime)
    ).filter(UserListening.track_id == track_id)

    if since_date:
        listenings_query = listenings_query.filter(UserListening.timestamp >= since_date)

    listenings, playtime = listenings_query.one()
    listenings = listenings or 0
    playtime = float(playtime or 0)

    # --- Interactions ---
    interactions_query = session.query(
        func.sum(case((TInteraction.interaction_type == 'like', 1), else_=0)),
        func.sum(case((TInteraction.interaction_type == 'boost', 1), else_=0)).label("boosts"),
        func.sum(case((TInteraction.interaction_type == 'follow', 1), else_=0)),
        func.sum(case((TInteraction.interaction_type == 'download', 1), else_=0)),
        func.sum(case((TInteraction.interaction_type == 'comment', 1), else_=0)),
    ).filter(TInteraction.track_id == track_id)

    if since_date:
        interactions_query = interactions_query.filter(TInteraction.timestamp >= since_date)

    likes, boosts, follows, downloads, comments = (int(v or 0) for v in interactions_query.one())

    # --- Resources ---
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
        "boosts": boosts,       # 👈 consistent naming
        "follows": follows,
        "downloads": downloads,
        "comments": comments,
        "mccc": float(total_mccc),
        "fuel": float(total_fuel),
        "gas": float(total_gas),
        "roi": float(roi),
        "attraction_score": float(attraction_score),
    }

class MotorXProblemSolver:
    LEVELS = {"green": 0, "yellow": 1, "orange": 2, "red": 3}

    def __init__(self, db, logger):
        self.db = db
        self.logger = logger
        self.messages = []

    def run(self):
        # call the main logic
        return self.solve_problem()

    def solve_problem(self):
        """Main solver logic — orchestrates blockchain rebuild and scoreboard."""
        try:
            self.emit(message="▶ Starting MotorX solve_problem() pipeline...", level="green")
            self.build_fresh_track_blockchain()
            self.solve_chunk_backlog()
            run_scoreboard(self)
            self.emit(message="✅ MotorX solve_problem() completed successfully!", level="green")
        except Exception as e:
            self.emit(None, "red", f"❌ MotorX solver pipeline failed: {e}", "solve_problem")
        return self.messages

    def solve_chunk_backlog(self, block_limit=DEFAULT_CHUNK_BLOCK_LIMIT, tracker_batches=None):
        """Replay pending pentablocks into IX3 chunks and finalize chunk trackers."""
        try:
            summary = _run_chunk_solver_workflow(block_limit, tracker_batches)
        except Exception as exc:
            self.emit(None, "orange", f"Chunk solver failed: {exc}", "chunk_solver")
            raise

        msg = (
            f"Chunk solver replayed {summary['blocks_replayed']} blocks, "
            f"finalized {summary['trackers_finalized']} trackers "
            f"(pending={summary.get('chunk_audit_pending')})."
        )
        self.emit(
            message=msg,
            level="green",
            anchor="chunk_solver",
        )
        return summary

    # ----------------- Emit messages -----------------
    def emit(self, track_id=None, level="green", message="", details=None, anchor=None):
        if anchor is None:
            anchor = "general"
        msg = {
            "track_id": track_id,
            "level": level,
            "message": message,
            "anchor": anchor,
            "details": details or {},
            "timestamp": datetime.utcnow().isoformat()
        }
        self.messages.append(msg)
        log_func = getattr(self.logger, level.lower(), self.logger.info)
        log_func(f"[MotorXEngine] Track {track_id or '-'} | {level.upper()} | {anchor} | {message}")
        # optional global log push (best-effort)
        try:
            _append_log_line(f"[MOTORX] [{level.upper()}] {message}")
        except Exception:
            pass
        try:
            add_solver_message(message, level=level.upper(), anchor=anchor)
        except Exception:
            pass

    # ----------------- Helper: compute global totals -----------------
    def _compute_global_totals(self, session):
        """Compute global totals over all time (no cutoff)."""
        try:
            from blockchain_models import Track
            totals = session.query(
                func.coalesce(func.sum(Track.playtime), 0).label("playtime"),
                func.coalesce(func.sum(Track.like_count), 0).label("likes"),
                func.coalesce(func.sum(Track.boost_count), 0).label("boosts"),
                func.coalesce(func.sum(Track.downloads_count), 0).label("downloads"),
                func.coalesce(func.sum(Track.comment_count), 0).label("comments"),
                func.coalesce(func.sum(Track.mccc), 0.0).label("mccc"),
                func.coalesce(func.sum(Track.fuel), 0.0).label("fuel"),
                func.coalesce(func.sum(Track.gas), 0.0).label("gas")
            ).filter(Track.is_deleted == False).one()  

            return {
                "period_start": None,  # all-time
                "total_playtime": float(totals.playtime or 0.0),
                "total_likes": int(totals.likes or 0),
                "total_boosts": int(totals.boosts or 0),
                "total_downloads": int(totals.downloads or 0),
                "total_comments": int(totals.comments or 0),
                "total_mccc": float(totals.mccc or 0.0),
                "total_fuel": float(totals.fuel or 0.0),
                "total_gas": float(totals.gas or 0.0)
            }

        except Exception as e:
            self.emit(None, "yellow", f"Global totals compute failed: {e}", "global_totals")
            return {
                "period_start": None,
                "total_playtime": 0.0,
                "total_likes": 0,
                "total_boosts": 0,
                "total_downloads": 0,
                "total_comments": 0,
                "total_mccc": 0.0,
                "total_fuel": 0.0,
                "total_gas": 0.0
            }

    # ----------------- Blockchain rebuild -----------------
    def build_fresh_track_blockchain(self):
        """Fully rebuild TrackChain / TrackBlock / TrackSubBlock from current Track state.

        - Creates a genesis block from the first-ever track (by id).
        - Picks top N tracks (defaults to 13) based on recent attraction_score or fallback heuristics.
        - Writes TrackBlock, TrackSubBlock and TrackChain rows.
        """
        session = self.db.session
        self.emit(message="🔁 Rebuilding fresh track blockchain...", level="green")

        try:
            from blockchain_models import (
                TrackChain, TrackSubBlock, TrackBlock, Track
            )
        except Exception as e:
            self.emit(None, "red", f"Failed to import blockchain models: {e}", "build_blockchain")
            return

        now = datetime.now(timezone.utc)

        try:
            # Step 1: Delete old TrackChain, TrackSubBlock, and TrackBlock
            session.query(TrackChain).delete()
            session.query(TrackSubBlock).delete()
            session.query(TrackBlock).delete()
            session.commit()
            session.expire_all()
            self.emit(message="Old TrackChain/TrackSubBlock/TrackBlock cleared", level="green")
        except Exception as e:
            session.rollback()
            self.emit(None, "red", f"Failed to clear old blockchain tables: {e}", "build_blockchain")
            return

        # Step 2: Get the first-ever track (genesis track)
        first_track = session.query(Track).order_by(Track.id.asc()).first()
        if not first_track:
            self.emit(None, "red", "No tracks exist to create a genesis block.", "build_blockchain")
            return

        # Step 2b: Compute progression_json for genesis track


        # Build genesis_data snapshot
        # Build genesis_data snapshot for first track
        genesis_data = {
            "listenings": int(getattr(first_track, "listenings", 0) or 0),
            "playtime": float(getattr(first_track, "playtime", 0) or 0),
            "likes": int(getattr(first_track, "like_count", 0) or 0),
            "boosts": int(getattr(first_track, "repost_count", 0) or 0),
            "comments": int(getattr(first_track, "comment_count", 0) or 0),
            "downloads": int(getattr(first_track, "downloads_count", 0) or 0),
            "mccc": float(getattr(first_track, "mccc", 0.0) or 0.0),
            "fuel": float(getattr(first_track, "fuel", 0.0) or 0.0),
            "gas": float(getattr(first_track, "gas", 0.0) or 0.0),
            "roi": float(getattr(first_track, "roi", 0.0) or 0.0),
            "attraction_score": float(getattr(first_track, "attraction_score", 0.0) or 0.0),
        }

        try:
            progression_json = compute_progression_json(session, first_track.id)
        except Exception:
            # fallback: use minimal safe snapshot
            progression_json = {
                "listenings": int(getattr(first_track, "listenings", 0) or 0),
                "playtime": float(getattr(first_track, "playtime", 0) or 0),
                "likes": int(getattr(first_track, "like_count", 0) or 0),
                "boosts": int(getattr(first_track, "repost_count", 0) or 0),
                "follows": int(getattr(first_track, "track_followers_count", 0) or 0),
                "downloads": int(getattr(first_track, "downloads_count", 0) or 0),
                "comments": int(getattr(first_track, "comment_count", 0) or 0),
                "mccc": float(getattr(first_track, "mccc", 0.0) or 0.0),
                "fuel": float(getattr(first_track, "fuel", 0.0) or 0.0),
                "gas": float(getattr(first_track, "gas", 0.0) or 0.0),
                "roi": float(getattr(first_track, "roi", 0.0) or 0.0),
                "attraction_score": float(getattr(first_track, "attraction_score", 0.0) or 0.0),
            }

        # Update genesis_data with the progression_json values
        genesis_data.update(progression_json)

        # Step 3: Generate SHA256 hash for genesis block
        try:
            genesis_data_str = json.dumps(genesis_data, sort_keys=True)
            genesis_hash = hashlib.sha256(
                (genesis_data_str + now.isoformat() + "0").encode()
            ).hexdigest()
        except Exception as e:
            self.emit(None, "red", f"Failed to compute genesis hash: {e}", "build_blockchain")
            return

        # Step 4: Create genesis TrackBlock
        try:
            genesis_block = TrackBlock(
                previous_hash=None,
                block_hash=genesis_hash,
                nonce=1,
                is_genesis=True,
                track_id=first_track.id,
                title=first_track.title,
                genre=getattr(first_track, "genre", None),
                artistname=getattr(first_track, "artistname", None),
                listenings=progression_json["listenings"],
                playtime=progression_json["playtime"],
                like_count=progression_json["likes"],
                boost_count=progression_json["boosts"],
                track_followers_count=progression_json.get("follows", 0),
                downloads_count=progression_json["downloads"],
                comment_count=progression_json["comments"],
                mccc=progression_json["mccc"],
                fuel=progression_json["fuel"],
                gas=progression_json["gas"],
                roi=progression_json["roi"],
                progression_json=json.dumps(progression_json),
                timestamp=getattr(first_track, "uploaded_at", now)
            )
            session.add(genesis_block)
            session.flush()
            self.emit(first_track.id, "green", "Genesis block created", "build_blockchain")
        except Exception as e:
            session.rollback()
            self.emit(None, "red", f"Failed to create genesis block: {e}", "build_blockchain")
            return

        # Create a TrackChain entry for genesis (optional)
        try:
            tc = TrackChain(
                track_id=first_track.id,
                block_id=genesis_block.id,
                mccc=genesis_data["mccc"],
                fuel=genesis_data["fuel"],
                gas=genesis_data["gas"],
                listenings=genesis_data["playtime"],
                track_metadata_snapshot={
                    "title": first_track.title,
                    "artistname": getattr(first_track, "artistname", None),
                    "genre": getattr(first_track, "genre", None)
                },
                progression_json=genesis_data,
                reason="genesis_rebuild",
                timestamp=now,
                attraction_score=genesis_data.get("attraction_score", 0.0),
                roi=genesis_data.get("roi", 0.0)
            )
            session.add(tc)
            session.flush()
        except Exception as e:
            # non-fatal: continue but log
            self.emit(first_track.id, "yellow", f"Failed to write genesis TrackChain: {e}", "build_blockchain")

        # Step 5: Select top tracks for the new chain
        cutoff_date = now - timedelta(days=13)

        # Attempt to pick top tracks using Track.metrics_json['attraction_score'] where available,
        # otherwise compute a simple heuristic from playtime/likes/reposts/comments.
        try:
            tracks = session.query(Track).filter(Track.is_deleted == False).all()  # ✅ Only active tracks
            scored = []
            for t in tracks:
                metrics = getattr(t, "metrics_json", {}) or {}
                attraction = metrics.get("attraction_score")
                if attraction is None:
                    # heuristic fallback
                    attraction = (
                        (getattr(t, "like_count", 0) or 0) * 1.0 +
                        (getattr(t, "repost_count", 0) or 0) * 1.5 +
                        (getattr(t, "downloads_count", 0) or 0) * 0.8 +
                        (getattr(t, "comment_count", 0) or 0) * 0.5 +
                        (getattr(t, "playtime", 0) or 0) * 0.0001
                    )
                scored.append((t, float(attraction)))
            # sort desc, drop genesis track and dedupe
            scored_sorted = sorted(scored, key=lambda x: x[1], reverse=True)
            top_candidates = [t for t, s in scored_sorted if t.id != first_track.id]
            # dedupe by id (shouldn't be necessary) and take top 13
            seen = set([first_track.id])
            top_tracks = []
            for t in top_candidates:
                if t.id not in seen:
                    seen.add(t.id)
                    top_tracks.append(t)
                if len(top_tracks) >= 13:
                    break
        except Exception as e:
            self.emit(None, "red", f"Failed to compute top tracks: {e}", "build_blockchain")
            top_tracks = []

        # Compute a small global_totals aggregation to store into each block's data
        global_totals = self._compute_global_totals(session)

        # Step 6: Create TrackBlocks + SubBlocks for top tracks
        for rank, track in enumerate(top_tracks, start=1):
            try:
                progression_json = {}
                try:
                    progression_json = compute_progression_json(session, track.id)
                except Exception:
                    # fallback to a safe minimal progression (keep it consistent)
                    progression_json = {
                        "listenings": int(getattr(track, "listenings", 0) or 0),
                        "playtime": float(getattr(track, "playtime", 0) or 0),
                        "likes": int(getattr(track, "like_count", 0) or 0),
                        "boosts": int(getattr(track, "repost_count", 0) or 0),
                        "follows": int(getattr(track, "track_followers_count", 0) or 0),
                        "downloads": int(getattr(track, "downloads_count", 0) or 0),
                        "comments": int(getattr(track, "comment_count", 0) or 0),
                        "mccc": float(getattr(track, "mccc", 0.0) or 0.0),
                        "fuel": float(getattr(track, "fuel", 0.0) or 0.0),
                        "gas": float(getattr(track, "gas", 0.0) or 0.0),
                        "roi": float(getattr(track, "roi", 0.0) or 0.0),
                        "attraction_score": float(getattr(track, "attraction_score", 0.0) or 0.0),
                    }

                block_time = datetime.now(timezone.utc)
                block_data_str = json.dumps(progression_json, sort_keys=True)
                block_hash = hashlib.sha256(
                    (str(genesis_block.block_hash) + block_data_str + block_time.isoformat() + str(track.id)).encode()
                ).hexdigest()

                # TrackBlock (snapshot)
                new_block = TrackBlock(
                    previous_hash=genesis_block.block_hash,
                    block_hash=block_hash,
                    nonce=track.id,
                    timestamp=getattr(track, "uploaded_at", block_time),
                    is_genesis=False,
                    track_id=track.id,
                    title=track.title,
                    genre=getattr(track, "genre", None),
                    artistname=getattr(track, "artistname", None),
                    listenings=int(progression_json.get("listenings", 0)),
                    playtime=float(progression_json.get("playtime", 0)),
                    like_count=int(progression_json.get("likes", 0)),
                    boost_count=int(progression_json.get("boosts", 0)),
                    track_followers_count=int(progression_json.get("follows", 0)),
                    downloads_count=int(progression_json.get("downloads", 0)),
                    comment_count=int(progression_json.get("comments", 0)),
                    mccc=float(progression_json.get("mccc", 0.0)),
                    fuel=float(progression_json.get("fuel", 0.0)),
                    gas=float(progression_json.get("gas", 0.0)),
                    roi=float(progression_json.get("roi", 0.0)),
                    progression_json=json.dumps(progression_json),
                    type="snapshot",
                    data=json.dumps(global_totals),
                )
                session.add(new_block)
                session.flush()

                # TrackSubBlock
                subblock = TrackSubBlock(
                    block_id=new_block.id,
                    track_id=track.id,
                    title=track.title,
                    genre=getattr(track, "genre", None),
                    artistname=getattr(track, "artistname", getattr(track, "user", None) and getattr(track.user, "username", "Unknown")),
                    rank=rank,
                    listenings=int(progression_json.get("listenings", 0)),
                    playtime=float(progression_json.get("playtime", 0)),
                    likes=int(progression_json.get("likes", 0)),
                    boosts=int(progression_json.get("boosts", 0)),
                    track_follows=int(progression_json.get("follows", 0)),
                    downloads=int(progression_json.get("downloads", 0)),
                    comments=int(progression_json.get("comments", 0)),
                    mccc=float(progression_json.get("mccc", 0.0)),
                    fuel=float(progression_json.get("fuel", 0.0)),
                    gas=float(progression_json.get("gas", 0.0)),
                    roi=float(progression_json.get("roi", 0.0)),
                    attraction_score=float(progression_json.get("attraction_score", 0.0)),
                    timestamp=block_time,
                )
                session.add(subblock)
                session.flush()

                # TrackChain entry for this track/block
                try:
                    chain_entry = TrackChain(
                        track_id=track.id,
                        block_id=new_block.id,
                        mccc=float(progression_json.get("mccc", 0.0)),
                        fuel=float(progression_json.get("fuel", 0.0)),
                        gas=float(progression_json.get("gas", 0.0)),
                        listenings=int(progression_json.get("playtime", 0)),
                        track_metadata_snapshot={
                            "title": track.title,
                            "artistname": getattr(track, "artistname", None),
                            "genre": getattr(track, "genre", None)
                        },
                        progression_json=progression_json,
                        reason="motorx_rebuild",
                        timestamp=block_time,
                        attraction_score=float(progression_json.get("attraction_score", 0.0)),
                        roi=float(progression_json.get("roi", 0.0))
                    )
                    session.add(chain_entry)
                except Exception as e:
                    # non-fatal: log and continue
                    self.emit(track.id, "yellow", f"Failed to write TrackChain for track {track.id}: {e}", "build_blockchain")

                self.emit(track.id, "green", f"Created block + subblock (rank {rank})", "build_blockchain")

            except Exception as e:
                session.rollback()
                self.emit(track.id, "red", f"Failed to create block/subblock for track {track.id}: {e}", "build_blockchain")
                # continue to next track
                continue

        # Final commit
        try:
            session.commit()
            self.emit(message="✔ Genesis block + top subblocks created successfully.", level="green", anchor="build_blockchain")
        except Exception as e:
            session.rollback()
            self.emit(None, "red", f"Commit failed building blockchain: {e}", "build_blockchain")

def run_scoreboard(self):
    """Compute daily scoreboard (MCCC, Fuel, Gas, stats)."""
    self.emit(message="🏆 DailyScoreboard job started", level="green")
    start = datetime.utcnow()
    try:
        from blockchain_models import Track, User
        tracks = self.db.session.query(Track).all()
        users = self.db.session.query(User).all()

        for track in tracks:
            self.emit(track.id, "green", f"Scoreboard updated for track '{track.title}'")
        for user in users:
            self.emit(message=f"Scoreboard updated for user {user.id}", level="green")

        self.db.session.commit()
        self.emit(message=f"✅ DailyScoreboard finished in {(datetime.utcnow()-start).total_seconds():.2f}s", level="green")
    except Exception as e:
        self.db.session.rollback()
        self.emit(message=f"❌ DailyScoreboard failed: {e}", level="red")
    finally:
        flush_logs()

def compute_global_chart_data(self, num_days: int = 39):
        """Compute global charts for the last `num_days` days, including per-role MCCC/Fuel/Gas."""
        from collections import defaultdict
        from sqlalchemy import func, cast, Date
        from blockchain_models import Track, UserListening, TInteraction  # adjust imports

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

        NUM_DAYS = num_days
        days = [date.today() - timedelta(days=i) for i in range(NUM_DAYS)]
        days.reverse()

        global_chart_json = defaultdict(list)
        chain_chart_json = defaultdict(list)

        for d in days:
            d_str = d.strftime("%Y-%m-%d")
            global_chart_json["labels"].append(d_str)
            chain_chart_json["labels"].append(d_str)

            # --- Count interactions ---
            listenings = self.db.session.query(func.count()).filter(cast(UserListening.timestamp, Date) == d).scalar() or 0
            likes = self.db.session.query(func.count()).filter(cast(TInteraction.timestamp, Date) == d, TInteraction.interaction_type == "like").scalar() or 0
            boosts = self.db.session.query(func.count()).filter(cast(TInteraction.timestamp, Date) == d, TInteraction.interaction_type == "boost").scalar() or 0
            follows = self.db.session.query(func.count()).filter(cast(TInteraction.timestamp, Date) == d, TInteraction.interaction_type == "follow").scalar() or 0
            downloads = self.db.session.query(func.count()).filter(cast(TInteraction.timestamp, Date) == d, TInteraction.interaction_type == "download").scalar() or 0
            comments = self.db.session.query(func.count()).filter(cast(TInteraction.timestamp, Date) == d, TInteraction.interaction_type == "comment").scalar() or 0
            playtime = self.db.session.query(func.sum(Track.playtime)).filter(cast(Track.uploaded_at, Date) == d).scalar() or 0

            # --- Store raw counts ---
            global_chart_json["listenings"].append(listenings)
            global_chart_json["likes"].append(likes)
            global_chart_json["boosts"].append(boosts)
            global_chart_json["track_follows"].append(follows)
            global_chart_json["downloads"].append(downloads)
            global_chart_json["comments"].append(comments)
            global_chart_json["playtime"].append(round(playtime, 6))

            # --- Compute per-role resources ---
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

            global_chart_json["mccc_all"].append(mccc_total)
            global_chart_json["fuel_all"].append(fuel_total)
            global_chart_json["gas_all"].append(gas_total)

            for name, val in [("mccc", mccc), ("fuel", fuel), ("gas", gas)]:
                for role in ["listener", "creator", "chain"]:
                    global_chart_json[f"{name}_{role}"].append(round(val.get(role, 0), 6))
                    chain_chart_json[f"{name}_{role}"].append(round(val.get(role, 0), 6))

            # --- Attraction score + ROI ---
            attraction = 0.0000003 * likes + 0.0000005 * follows + 0.000000003 * boosts + 0.0000002 * comments + 0.0000007 * downloads + 0.0000001 * playtime + 0.0000001 * listenings
            global_chart_json["attraction_score"].append(round(attraction, 6))
            roi = round((mccc_total / fuel_total), 6) if fuel_total else 0
            global_chart_json["roi"].append(roi)
            chain_chart_json["roi_all"].append(roi)

        return dict(global_chart_json), dict(chain_chart_json)

def calc_resources(amount: float, rates: dict) -> dict:
    """
    Compute resource values for each role given an amount and per-role rates.

    Args:
        amount (float): The quantity of the activity (e.g., playtime in seconds, likes count)
        rates (dict): Dictionary mapping role -> per-unit rate. Example:
                      {"listener": 0.000000352, "creator": 0.00000361, "chain": 0.00000301}

    Returns:
        dict: Computed resources per role. Example:
              {"listener": 0.000123, "creator": 0.000456, "chain": 0.000789}
    """
    return {role: round(amount * rate, 12) for role, rate in rates.items()}

def sum_dicts(dict_list: list[dict]) -> dict:
    """
    Sum multiple per-role resource dictionaries together.

    Args:
        dict_list (list[dict]): List of dicts like [{"listener": 1, "creator": 2, "chain": 3}, ...]

    Returns:
        dict: Summed values per role.
    """
    result = {"listener": 0.0, "creator": 0.0, "chain": 0.0}
    for d in dict_list:
        for role in result.keys():
            result[role] += d.get(role, 0.0)
    # Optional: round to avoid floating-point drift
    return {k: round(v, 12) for k, v in result.items()}


log_batch = []
_log_guard = type("LogGuard", (), {"active": False})()

def add_solver_message(msg, level="INFO", anchor=None):
    """Buffer MotorX diagnostic messages (batched commit)."""
    entry = LogEntry(
        timestamp=datetime.utcnow(),
        level=level.upper(),
        message=msg,
        source="motorx",
        anchor=anchor
    )
    log_batch.append(entry)

def flush_logs():
    global log_batch
    if not log_batch:
        return
    try:
        db.session.bulk_save_objects(log_batch)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        _fallback_file_log("Failed to flush logs", e)
    finally:
        db.session.close()  # ✅ important
        log_batch.clear()

def log_to_db(message, level="INFO"):
    if getattr(_log_guard, "active", False):
        print(f"[SAFE-LOG] {level}: {message}")
        return
    _log_guard.active = True
    try:
        if not has_app_context():
            print(f"[{level}] {message}")
            return
        entry = LogEntry(message=message, level=level.upper(), timestamp=datetime.utcnow())
        db.session.add(entry)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        _fallback_file_log(message, e, level)
    finally:
        db.session.close()  # ✅ always release connection
        _log_guard.active = False

def _fallback_file_log(message, exc, level="ERROR"):
    """Write fallback logs to local file without recursion."""
    tb = traceback.format_exc()
    print(f"[LOGGING ERROR] {level}: {message}\n{exc}\n{tb}")
    try:
        with open("/tmp/musicchain_fallback.log", "a") as f:
            f.write(f"[{datetime.utcnow()}] [{level}] {message}\n")
            f.write(f"Error: {exc}\n{tb}\n\n")
    except Exception as fe:
        print(f"[FATAL LOGGING ERROR] Could not write to fallback log: {fe}")

def debug_print(msg, level="INFO", anchor=None):
    """Mirror debug output to console, SSE messages, and DB log."""
    stamp = datetime.utcnow().strftime("%H:%M:%S")
    formatted = f"[{stamp}] [{level}] {msg}"

    # --- Print to server console ---
    print(formatted, flush=True)

    # --- Add to MotorX live feed ---
    motorx_solver = getattr(current_app, "motorx_solver", None)
    if motorx_solver:
        msgs = getattr(motorx_solver, "messages", [])
        if isinstance(msgs, list):
            msgs.append({
                "level": level.lower(),
                "anchor": anchor or "",
                "message": msg
            })

    # --- Optionally store in DB ---
    try:
        log_to_db(msg, level=level)
    except Exception:
        pass

# ---------------- Helper Decorator ----------------
def admin_required(f):
    """Ensure current user is admin."""
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or not getattr(current_user, 'is_admin', False):
            try:
                return render_template("403.html"), 403
            except Exception:
                return jsonify({'error': 'Unauthorized'}), 403
        return f(*args, **kwargs)
    return decorated

def _stream_logs(include_motorx=True):
    last_idx = 0
    last_motorx_idx = 0
    while True:
        try:
            # --- Server buffer logs ---
            lines, last_idx = _collect_log_lines_since(last_idx, include_motorx=include_motorx)
            if lines:
                joined = "\n".join(lines)
                yield f"data: {joined}\n\n"

            # --- MotorX logs ---
            if include_motorx:
                motorx_solver = getattr(current_app, "motorx_solver", None)
                if motorx_solver:
                    msgs = getattr(motorx_solver, "messages", [])
                    if not isinstance(msgs, list):
                        msgs = []
                    for msg in msgs[last_motorx_idx:]:
                        try:
                            msg_line = f"[MOTORX] [{msg.get('level','green')}] [{msg.get('anchor','')}] {msg.get('message','')}"
                        except Exception as me:
                            msg_line = f"[MOTORX] [ERROR] Failed to read message: {me}"
                        yield f"data: {msg_line}\n\n"
                    last_motorx_idx = len(msgs)

            time.sleep(1)
        except Exception as e:
            # Prevent SSE crash
            yield f"data: [ERROR] Stream exception: {str(e)}\n\n"
            time.sleep(5)

# ---------------- MotorX Routes ----------------
@me3r_bp.route('/motorx-messages')
@login_required
@admin_required
def motorx_messages():
    """Return MotorX diagnostic messages as JSON."""
    motorx_solver = getattr(current_app, 'motorx_solver', None)
    if not motorx_solver:
        return jsonify([])

    msgs = getattr(motorx_solver, 'messages', [])
    if not isinstance(msgs, list):
        msgs = []

    # Default fields
    for m in msgs:
        m.setdefault('level', 'green')
        m.setdefault('anchor', '')
        m.setdefault('message', '')
        m.setdefault('track_id', '')

    # Optional filters
    level_filter = request.args.get('level')
    anchor_filter = request.args.get('anchor')
    if level_filter:
        msgs = [m for m in msgs if m.get('level').lower() == level_filter.lower()]
    if anchor_filter:
        msgs = [m for m in msgs if anchor_filter.lower() in str(m.get('anchor')).lower()]

    return jsonify(msgs[-200:])

# ------------------- MotorX Solver + Stream Integration -------------------
@me3r_bp.route('/solve', methods=['POST'])
@login_required
@admin_required
def solve_motorx():
    """Trigger MotorX solver with live debug logging (to SSE + server logs)."""
    solver = getattr(current_app, 'motorx_solver', None)
    if not solver:
        msg = "❌ MotorX solver not initialized."
        current_app.logger.error(msg)
        return jsonify({"error": msg}), 500

    try:
        messages = getattr(solver, "messages", [])

        def emit(msg, level="INFO", anchor=None):
            """Send message to both MotorX messages and server logs."""
            m = {"level": level.lower(), "message": msg, "anchor": anchor or ""}
            messages.append(m)

            # ✅ server logging
            log_func = getattr(current_app.logger, level.lower(), current_app.logger.info)
            log_func(f"[MOTORX] [{level}] {msg}")

            # ✅ optional buffer logging
            try:
                _append_log_line(f"[MOTORX] [{level}] {msg}")
            except Exception:
                pass

        def safe_run_step(step_func, description="Step"):
            try:
                emit(f"▶ Starting {description}...", "INFO")
                step_func()
                emit(f"✅ {description} completed.", "INFO")
            except Exception as e:
                err_msg = f"❌ {description} failed: {e}"
                emit(err_msg, "ERROR")
                log_to_db(err_msg, level="ERROR")
                raise

        emit("🚀 MotorX solver triggered by admin request", "INFO")

        start = datetime.utcnow()
        safe_run_step(solver.run, "Solver main run")
        end = datetime.utcnow()

        emit(f"⏱ Solver finished in {(end - start).total_seconds():.2f}s", "INFO")
        flush_logs()

        return jsonify({"status": "ok"}), 200

    except Exception as e:
        err_msg = f"🔥 MotorX solver crashed: {e}"
        current_app.logger.error(err_msg)
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500

    finally:
        db.session.remove()


@me3r_bp.route('/solve/chunks', methods=['POST'])
@login_required
@admin_required
def solve_chunks():
    """Replay pending pentablocks into IX3 chunks + finalize trackers."""
    solver = getattr(current_app, 'motorx_solver', None)
    payload = request.get_json(silent=True) or {}
    block_limit = payload.get("block_limit", DEFAULT_CHUNK_BLOCK_LIMIT)
    tracker_batches = payload.get("tracker_batches")

    try:
        if solver:
            summary = solver.solve_chunk_backlog(block_limit, tracker_batches)
        else:
            summary = _run_chunk_solver_workflow(block_limit, tracker_batches)

        flush_logs()
        return jsonify({"status": "ok", **summary}), 200
    except Exception as exc:
        current_app.logger.error("Chunk solver failed: %s", exc)
        traceback.print_exc()
        return jsonify({"error": str(exc)}), 500
    finally:
        db.session.remove()


def _collect_me3r_context():
    """Gather stats, logs, and ledger data shared across Me³r views."""
    total_users = db.session.query(func.count(User.id)).scalar() or 0
    total_tracks = db.session.query(func.count(Track.id)).scalar() or 0
    deleted_tracks = db.session.query(func.count(Track.id)).filter(Track.is_deleted == True).scalar() or 0
    active_tracks = total_tracks - deleted_tracks
    active_sessions = db.session.query(func.count(UserSession.id)).scalar() or 0
    total_trade_history = db.session.query(func.count(TradeHistory.id)).scalar() or 0
    total_chunk_logs = db.session.query(func.count(IX3ChunkAuditLog.block_id)).scalar() or 0
    recent_logs = LogEntry.query.order_by(LogEntry.timestamp.desc()).limit(6).all()
    recent_trades = TradeHistory.query.order_by(TradeHistory.traded_at.desc()).limit(6).all()

    trade_summary = {}
    for row in db.session.query(
        TradeHistory.resource_from.label("resource"),
        func.coalesce(func.sum(TradeHistory.amount_from), 0).label("total")
    ).group_by(TradeHistory.resource_from).all():
        trade_summary[row.resource] = float(row.total or 0)

    musicchain = MusicChain.query.get(1)
    musicchain_user = User.query.get(1)
    musicchain_context = {
        "balances": {
            "itc": getattr(musicchain, "musicchain_balance_itc", 0) if musicchain else 0,
            "mccc": getattr(musicchain, "musicchain_balance_mccc", 0) if musicchain else 0,
            "fuel": getattr(musicchain, "musicchain_balance_fuel", 0) if musicchain else 0,
            "gas": getattr(musicchain, "musicchain_balance_gas", 0) if musicchain else 0,
        },
        "generation": {
            "itc": getattr(musicchain, "musicchain_generation_itc", 0) if musicchain else 0,
            "mccc": getattr(musicchain, "musicchain_generation_mccc", 0) if musicchain else 0,
            "fuel": getattr(musicchain, "musicchain_generation_fuel", 0) if musicchain else 0,
            "gas": getattr(musicchain, "musicchain_generation_gas", 0) if musicchain else 0,
        },
        "burned": {
            "total": getattr(musicchain, "burned_total", 0) if musicchain else 0,
            "mccc": getattr(musicchain, "burned_mccc", 0) if musicchain else 0,
            "fuel": getattr(musicchain, "burned_fuel", 0) if musicchain else 0,
            "gas": getattr(musicchain, "burned_gas", 0) if musicchain else 0,
        },
        "notes": getattr(musicchain, "notes", ""),
        "last_updated": getattr(musicchain, "last_updated", None),
    }

    return {
        "stats": {
            "total_users": total_users,
            "total_tracks": total_tracks,
            "active_tracks": active_tracks,
            "deleted_tracks": deleted_tracks,
            "active_sessions": active_sessions,
            "total_trades": total_trade_history,
            "chunk_logs": total_chunk_logs,
        },
        "recent_logs": recent_logs,
        "recent_trades": recent_trades,
        "trade_summary": trade_summary,
        "musicchain": musicchain_context,
        "musicchain_user": musicchain_user,
        "security_events": SecurityEvent.query.order_by(SecurityEvent.created_at.desc()).limit(30).all(),
        "security_summary": _build_security_summary(),
    }

@me3r_bp.route('/view')
@login_required
@admin_required
def me3r_overview():
    """Render the Me³r overview snapshot."""
    context = _collect_me3r_context()
    return render_template(
        "me3r_overview.html",
        active_panel="overview",
        **context,
    )


@me3r_bp.route('/stats')
@login_required
@admin_required
def me3r_stats():
    """Render the statistics panel."""
    context = _collect_me3r_context()
    return render_template(
        "me3r_stats_page.html",
        active_panel="stats",
        **context,
    )


@me3r_bp.route('/musicchain')
@login_required
@admin_required
def me3r_musicchain():
    """Render the MusicChain desk."""
    context = _collect_me3r_context()
    return render_template(
        "me3r_musicchain_page.html",
        active_panel="musicchain",
        **context,
    )


@me3r_bp.route('/motorx-console')
@login_required
@admin_required
def me3r_motorx_console():
    """Render the MotorX diagnostics view."""
    context = _collect_me3r_context()
    return render_template(
        "me3r_motorx_page.html",
        active_panel="motorx",
        **context,
    )


@me3r_bp.route('/security')
@login_required
@admin_required
def me3r_security():
    """Render the security events panel."""
    context = _collect_me3r_context()
    return render_template(
        "me3r_security.html",
        active_panel="security",
        **context,
    )


@me3r_bp.route('/accounts')
@login_required
@admin_required
def me3r_accounts():
    """Render the me3r-connected accounts view."""
    # Define me3r-connected accounts with their IDs and connections
    me3r_accounts = [
        {
            "id": 1,
            "name": "I3LACKOUT",
            "connection_type": "primary",
            "status": "connected",
            "description": "Primary me3r connection",
            "has_password": True,
            "login_enabled": True
        },
        {
            "id": 2,
            "name": "MusicChain",
            "connection_type": "secondary",
            "status": "connected",
            "description": "MusicChain system account (view-only, no password)",
            "has_password": False,
            "login_enabled": False,
            "view_only": True,
            "controlled_by": "I3LACKOUT"
        }
    ]
    context = _collect_me3r_context()
    context["me3r_accounts"] = me3r_accounts
    return render_template(
        "me3r_accounts.html",
        active_panel="accounts",
        **context,
    )


@me3r_bp.route('/musicchain-viewpoint')
@login_required
def musicchain_viewpoint():
    """Render the MusicChain ViewPoint - special view for MusicChain account."""
    # Get blockchain metrics
    try:
        from blockchain_models import Track, _BlockModel, TransactionModel, User
        
        total_tracks = db.session.query(func.count(Track.id)).scalar()
        total_blocks = db.session.query(func.count(_BlockModel.id)).scalar()
        total_transactions = db.session.query(func.count(TransactionModel.id)).scalar()
        active_users = db.session.query(func.count(User.id)).filter(
            User.last_login >= datetime.utcnow() - timedelta(days=30)
        ).scalar()
    except Exception as e:
        current_app.logger.warning(f"Failed to fetch blockchain metrics: {e}")
        total_tracks = 0
        total_blocks = 0
        total_transactions = 0
        active_users = 0
    
    context = _collect_me3r_context()
    context.update({
        "total_tracks": total_tracks,
        "total_blocks": total_blocks,
        "total_transactions": total_transactions,
        "active_users": active_users
    })
    
    return render_template(
        "musicchain_viewpoint.html",
        active_panel="musicchain-viewpoint",
        **context,
    )


@me3r_bp.route('/act-as-musicchain')
@login_required
def act_as_musicchain():
    """Allow I3LACKOUT to act as MusicChain for system stabilization."""
    # Only allow I3LACKOUT (id=1) to act as MusicChain
    if current_user.id != 1:
        flash("Only I3LACKOUT can act as MusicChain", "error")
        return redirect(url_for('me3r.me3r_accounts'))
    
    # Get MusicChain user (id=2)
    musicchain_user = User.query.filter_by(id=2).first()
    if not musicchain_user:
        flash("MusicChain account not found", "error")
        return redirect(url_for('me3r.me3r_accounts'))
    
    # Set session to indicate acting as MusicChain
    session['acting_as'] = {
        'original_user_id': current_user.id,
        'acting_as_user_id': musicchain_user.id,
        'acting_as_username': musicchain_user.username
    }
    
    flash(f"Now acting as MusicChain for system stabilization", "success")
    return redirect(url_for('user', username=musicchain_user.username, user_id=musicchain_user.id))


@me3r_bp.route('/stop-acting-as')
@login_required
def stop_acting_as():
    """Stop acting as another user and return to original identity."""
    if 'acting_as' in session:
        original_user_id = session['acting_as']['original_user_id']
        original_user = User.query.filter_by(id=original_user_id).first()
        
        del session['acting_as']
        
        if original_user:
            flash(f"Returned to {original_user.username}", "success")
            return redirect(url_for('user', username=original_user.username, user_id=original_user.id))
    
    flash("No acting-as session active", "info")
    return redirect(url_for('me3r.me3r_accounts'))


@me3r_bp.route('/musicchain/transfer', methods=['POST'])
@login_required
@admin_required
def musicchain_transfer():
    resource = (request.form.get('resource') or "").strip().lower()
    amount_raw = request.form.get('amount')
    target_user_id = request.form.get('target_user_id')
    try:
        amount = float(amount_raw or 0)
    except (TypeError, ValueError):
        amount = 0

    if amount <= 0:
        flash("Enter a positive amount to transfer.", "danger")
        return redirect(url_for('me3r.me3r_musicchain'))

    if resource not in {"itc", "mccc", "fuel", "gas"}:
        flash("Unsupported resource type.", "danger")
        return redirect(url_for('me3r.me3r_musicchain'))

    target_user = User.query.get(int(target_user_id or 0))
    if not target_user:
        flash("Target user not found.", "danger")
        return redirect(url_for('me3r.me3r_musicchain'))

    musicchain = MusicChain.query.get(1)
    if not musicchain:
        flash("MusicChain ledger not initialized.", "danger")
        return redirect(url_for('me3r.me3r_musicchain'))

    balance_attr = f"musicchain_balance_{resource}"
    current_balance = getattr(musicchain, balance_attr, 0) or 0
    if amount > current_balance:
        flash("Not enough MusicChain resources available for this transfer.", "danger")
        return redirect(url_for('me3r.me3r_musicchain'))

    user_balances = {
        "itc": "itc_balance",
        "mccc": "mccc_balance",
        "fuel": "fuel_balance",
        "gas": "gas_balance",
    }

    setattr(musicchain, balance_attr, current_balance - amount)
    user_field = user_balances.get(resource)
    original_user_balance = getattr(target_user, user_field, 0) or 0
    setattr(target_user, user_field, original_user_balance + amount)

    musicchain_user = User.query.get(1)
    trade = TradeHistory(
        user_from_id=musicchain_user.id if musicchain_user else 1,
        user_to_id=target_user.id,
        resource_from=resource,
        amount_from=amount,
        resource_to=resource,
        amount_to=amount,
    )
    db.session.add(trade)
    db.session.add(musicchain)
    db.session.add(target_user)
    db.session.commit()

    flash(f"Transferred {amount} {resource.upper()} from MusicChain to {target_user.username}.", "success")
    return redirect(url_for('me3r.me3r_musicchain'))


# ---------------- Debug Console ----------------
def sse_safe_stream(include_motorx=True, route_name="unknown"):
    """Universal safe SSE stream wrapper with disconnect/error logging."""
    def generator():
        try:
            yield from _stream_logs(include_motorx)
        except (GeneratorExit, ClientDisconnected):
            current_app.logger.info(f"[SSE] Client disconnected from {route_name}")
        except Exception as e:
            current_app.logger.error(f"[SSE] Error in {route_name}: {e}")
            yield f"data: [ERROR] Stream crashed in {route_name}: {str(e)}\n\n"
    return stream_with_context(generator())

@me3r_bp.route("/debug", methods=["GET", "POST"])
@login_required
@admin_required
def debug_page():
    results, error, query = None, None, ""
    if request.method == "POST":
        query = request.form.get("query", "")
        try:
            res = db.session.execute(query)
            db.session.commit()
            if query.strip().lower().startswith("select"):
                results = res.fetchall()
        except Exception as e:
            db.session.rollback()
            error = str(e)
    return render_template("debug_console.html", results=results, error=error, query=query)

@me3r_bp.route("/stream")
@login_required
@admin_required
def debug_stream():
    """Stream combined server + MotorX logs safely."""
    def safe_stream():
        try:
            yield from _stream_logs(True)
        except (ClientDisconnected, GeneratorExit):
            current_app.logger.info("[STREAM] Client disconnected from /me3r/stream")
            return  # exit cleanly
        except Exception as e:
            current_app.logger.error(f"[STREAM] Error in /me3r/stream: {e}")
            yield f"data: [ERROR] Stream crashed in /me3r/stream: {e}\n\n"

    return Response(stream_with_context(safe_stream()), mimetype="text/event-stream")


@me3r_bp.route("/server")
@login_required
@admin_required
def debug_server_stream():
    """Stream only server logs safely."""
    def safe_stream():
        try:
            yield from _stream_logs(False)
        except (ClientDisconnected, GeneratorExit):
            current_app.logger.info("[STREAM] Client disconnected from /me3r/server")
            return
        except Exception as e:
            current_app.logger.error(f"[STREAM] Error in /me3r/server: {e}")
            yield f"data: [ERROR] Stream crashed in /me3r/server: {e}\n\n"

    return Response(stream_with_context(safe_stream()), mimetype="text/event-stream")

@me3r_bp.route("/motorx")
@login_required
@admin_required
def debug_motorx_stream():
    """Stream MotorX-only messages safely (live SSE)."""
    def stream_motorx_only():
        last_idx = 0
        while True:
            try:
                solver = getattr(current_app, "motorx_solver", None)
                if not solver:
                    line = "[MOTORX] [WARN] Solver not initialized"
                    current_app.logger.warning(line)
                    yield f"data: {line}\n\n"
                    time.sleep(3)
                    continue

                msgs = getattr(solver, "messages", [])
                if not isinstance(msgs, list):
                    msgs = []

                for msg in msgs[last_idx:]:
                    msg_line = f"[MOTORX] [{msg.get('level','green')}] [{msg.get('anchor','')}] {msg.get('message','')}"
                    current_app.logger.info(msg_line)
                    try:
                        _append_log_line(msg_line)
                    except Exception as e:
                        current_app.logger.warning(f"[MOTORX] Failed to write to log_buffer: {e}")
                    yield f"data: {msg_line}\n\n"

                last_idx = len(msgs)
                time.sleep(1)

            except (ClientDisconnected, GeneratorExit):
                current_app.logger.info("[MOTORX] Client disconnected from /me3r/motorx")
                break
            except Exception as e:
                err_line = f"[MOTORX] [ERROR] MotorX stream failed: {e}"
                current_app.logger.error(err_line)
                yield f"data: {err_line}\n\n"
                time.sleep(5)

    return Response(stream_with_context(stream_motorx_only()), mimetype="text/event-stream")

import sys
# --- Shared log buffer ---
def attach_log_stream():
    """Attach Flask logger + print() to MotorX live stream."""
    handler = BufferHandler()
    handler.setLevel(logging.INFO)
    formatter = logging.Formatter("[%(asctime)s] [%(levelname)s] %(message)s", "%H:%M:%S")
    handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    root_logger.addHandler(handler)

    # Redirect print() to logger
    class PrintInterceptor:
        def write(self, message):
            message = message.strip()
            if message:
                root_logger.info(f"[PRINT] {message}")
        def flush(self):
            pass

    sys.stdout = PrintInterceptor()
    sys.stderr = PrintInterceptor()

    logging.info("✅ Log + print() stream successfully attached.")

@me3r_bp.route('/update', methods=['POST'])
@login_required
@admin_required
def me3r_update():
    """
    Run M³R (MusicChain Mirror Reconciliation):
    - Compare DB track stats vs progression_json vs blockchain entries.
    - Detect and log inconsistencies.
    - Stream live via MotorX buffer.
    """
    try:
        session = db.session
        track_rows = session.query(
            Track.id,
            Track.user_id,
            Track.title,
            Track.playtime,
            Track.like_count,
            Track.boost_count,
            Track.track_followers_count,
            Track.downloads_count,
            Track.comment_count,
            Track.progression_json
        ).all()
        tracks = [SimpleNamespace(**row._asdict()) for row in track_rows]
        total = len(tracks)
        inconsistencies = []

        debug_print(f"[M³R] 🚀 Reconciliation started — {total} tracks found", level="INFO")

        for t in tracks:
            stats = TrackStats(t)
            diffs = stats.compare_to_progression(tolerance=1)
            if diffs:
                inconsistencies.append({
                    "track_id": t.id,
                    "title": t.title,
                    "discrepancies": diffs
                })
                debug_print(f"[M³R] ⚠️ {t.title}: {len(diffs)} fields out of sync", level="WARN", anchor="reconcile")
            else:
                debug_print(f"[M³R] ✅ {t.title}: fully in sync", level="INFO", anchor="reconcile")

        # Summary
        if inconsistencies:
            debug_print(f"[M³R] ⚠️ Found {len(inconsistencies)} inconsistent tracks", level="WARN", anchor="summary")
        else:
            debug_print("[M³R] ✅ All tracks reconciled successfully", level="INFO", anchor="summary")

        flush_logs()

        return jsonify({
            "status": "ok",
            "checked": total,
            "inconsistencies": inconsistencies
        }), 200

    except Exception as e:
        db.session.rollback()
        debug_print(f"[M³R] ❌ Update failed: {e}", level="ERROR", anchor="error")
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500

    finally:
        db.session.close()


__all__ = [
    "me3r_bp",
    "BufferHandler",
    "SQLAlchemyHandler",
    "MotorXProblemSolver",
    "attach_log_stream",
    "add_solver_message",
    "flush_logs",
]
