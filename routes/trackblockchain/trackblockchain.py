"""
Track-Blockchain Routes
Handles track blockchain operations, snapshots, metrics, and blockchain data management.
"""

from flask import Blueprint, request, jsonify, flash, redirect, url_for, render_template
from flask_login import login_required, current_user
from sqlalchemy import func, text
from datetime import datetime, timedelta, timezone, date
from math import ceil
import logging
import json
import hashlib
import time

from extensions import db
from datetime_utils import today_berlin
from blockchain_models import (
    TrackBlock,
    TrackChain,
    TrackSubBlock,
    User,
    Track,
    BlockModel,
    TransactionModel,
    UserListening,
)
from routes.constants.constants import MCCC_PER_SEC, FUEL_PER_SEC, GAS_PER_SEC
from routes.tier.tier_functions import (
    MCCC_PER_Like,
    FUEL_PER_Like,
    GAS_PER_Like,
    MCCC_PER_Boost,
    FUEL_PER_Boost,
    GAS_PER_Boost,
    MCCC_PER_TrackFollow,
    FUEL_PER_TrackFollow,
    GAS_PER_TrackFollow,
    MCCC_PER_Download,
    FUEL_PER_Download,
    GAS_PER_Download,
    MCCC_PER_Comment,
    FUEL_PER_Comment,
    GAS_PER_Comment,
)
from routes.helpers.helpers_complete import (
    compute_progression_json,
    batch_compute_progression_json,
    log_track_event,
)
from routes.trackblockchain.blockchain_ui_helpers import (
    build_network_snapshot_meta,
    build_top13_snapshot_rows,
    get_chart_data,
    refresh_track_blockchain_state,
    safe_overall_network_stats_for_day,
    compute_overall_network_stats_history_page,
    attach_network_reward_economics,
    NETWORK_STATS_HISTORY_PER_PAGE,
)
from musicchain.core.track_field_pressure_loader import (
    enrich_track_metrics_with_field_pressure,
    batch_enrich_track_metrics_with_field_pressure,
)


def safe_commit(session=None) -> bool:
    target = session or db.session
    try:
        target.commit()
        return True
    except Exception:
        target.rollback()
        return False

# Create blueprint
trackblockchain_bp = Blueprint('trackblockchain', __name__)

logger = logging.getLogger(__name__)


class TrackBlockchainService:
    """Service for managing track blockchain operations and snapshots."""
    
    def __init__(self, session=None):
        self.session = session or db.session

    def append_snapshot(self, reason="auto", top_n=13, commit=True):
        """
        Append a new TrackBlock snapshot and associated TrackChain entries.
        Ensures hashes are chained and each track keeps a pointer to its head entry.
        """
        logging.info("TrackBlockchainService: Creating snapshot...")
        
        try:
            # Get tracks with chain_head preloaded in one query
            all_tracks = (
                self.session.query(Track)
                .options(db.joinedload(Track.chain_head))
                .filter(Track.is_deleted == False)
                .all()
            )
            
            if not all_tracks:
                logging.warning("No tracks found for snapshot creation")
                return None
            
            timestamp = datetime.utcnow()
            previous_block = self.session.query(TrackBlock).order_by(TrackBlock.id.desc()).first()
            previous_hash = previous_block.block_hash if previous_block else "0" * 64
            
            # Build snapshots for all tracks in batch
            all_snapshots = self._batch_build_snapshots(all_tracks, timestamp)
            
            # Compute block totals
            block_totals = self._aggregate_block_totals(all_snapshots)
            
            # Create block hash
            block_payload = {
                "previous_hash": previous_hash,
                "totals": block_totals,
                "track_count": len(all_snapshots),
                "timestamp": timestamp.isoformat(),
                "reason": reason
            }
            block_hash = self._compute_block_hash(previous_hash, block_payload, timestamp)
            
            # Create TrackBlock
            block = TrackBlock(
                previous_hash=previous_hash,
                block_hash=block_hash,
                timestamp=timestamp,
                track_count=len(all_snapshots),
                mccc=block_totals["mccc"],
                fuel=block_totals["fuel"],
                gas=block_totals["gas"],
                roi=block_totals["roi"],
                attraction_score=block_totals["attraction_score"],
                type="snapshot",
                reason=reason
            )
            
            self.session.add(block)
            self.session.flush()  # Get block ID
            
            # Create TrackChain entries for all tracks
            for snapshot in all_snapshots:
                entry = self._create_chain_entry(block, snapshot, reason)
                self.session.add(entry)
            
            # Create TrackSubBlocks for top tracks
            ranked_snapshots = sorted(
                all_snapshots,
                key=lambda snap: snap["metrics"]["attraction_score"],
                reverse=True
            )[:top_n]

            top_track_ids = [s["track"].id for s in ranked_snapshots]
            top_user_ids = {s["track"].user_id for s in ranked_snapshots if s["track"].user_id}

            user_map = {}
            if top_user_ids:
                user_rows = self.session.query(User.id, User.username).filter(User.id.in_(top_user_ids)).all()
                user_map = {uid: uname for uid, uname in user_rows}

            prev_sub_hashes = {}
            if top_track_ids:
                subq = (
                    self.session.query(
                        TrackSubBlock.track_id,
                        func.max(TrackSubBlock.id).label("max_id")
                    )
                    .filter(TrackSubBlock.track_id.in_(top_track_ids))
                    .group_by(TrackSubBlock.track_id)
                    .subquery()
                )
                prev_subs = (
                    self.session.query(TrackSubBlock)
                    .join(subq, TrackSubBlock.id == subq.c.max_id)
                    .all()
                )
                for ps in prev_subs:
                    prev_sub_hashes[ps.track_id] = ps.block_hash
            
            for rank, snap in enumerate(ranked_snapshots, start=1):
                self._create_subblock(
                    block,
                    snap,
                    rank,
                    reason,
                    cached_prev_hash=prev_sub_hashes.get(snap["track"].id),
                    cached_artistname=user_map.get(snap["track"].user_id) if snap["track"].user_id else None,
                )
            
            if commit:
                safe_commit(self.session)
                logging.info(f"Track blockchain snapshot created: {block_hash[:12]}")
                
                log_track_event(
                    "trackblockchain.snapshot.created",
                    user_id=current_user.id if getattr(current_user, 'is_authenticated', False) else None,
                    block_id=block.id,
                    block_hash=block_hash,
                    track_count=len(all_snapshots),
                    reason=reason
                )
            
            return block
            
        except Exception as e:
            logging.error(f"Error creating track blockchain snapshot: {str(e)}")
            self.session.rollback()
            raise

    def _batch_build_snapshots(self, tracks, timestamp):
        """Batch build snapshot data for multiple tracks without N+1 queries."""
        if not tracks:
            return []

        track_ids = [t.id for t in tracks]
        try:
            raw_progressions = batch_compute_progression_json(self.session, track_ids)
        except Exception as exc:
            logging.warning("Batch progression failed: %s", exc)
            raw_progressions = {}

        raw_metrics_by_track = {
            t.id: self._raw_metrics_from_progression(raw_progressions.get(t.id, {}))
            for t in tracks
        }

        try:
            enriched_metrics = batch_enrich_track_metrics_with_field_pressure(
                self.session,
                raw_metrics_by_track,
                window_end=timestamp.date(),
            )
        except Exception as exc:
            logging.warning("Batch field pressure skipped: %s", exc)
            enriched_metrics = raw_metrics_by_track

        # Preload fallback chain heads if missing
        missing_ids = [t.id for t in tracks if not getattr(t, 'chain_head', None)]
        fallback_heads = {}
        if missing_ids:
            subq = (
                self.session.query(
                    TrackChain.track_id,
                    func.max(TrackChain.id).label("max_id")
                )
                .filter(TrackChain.track_id.in_(missing_ids))
                .group_by(TrackChain.track_id)
                .subquery()
            )
            entries = (
                self.session.query(TrackChain)
                .join(subq, TrackChain.id == subq.c.max_id)
                .all()
            )
            for e in entries:
                fallback_heads[e.track_id] = e.block_hash

        all_snapshots = []
        for track in tracks:
            metrics = enriched_metrics.get(track.id) or raw_metrics_by_track.get(track.id)
            prev_entry = getattr(track, 'chain_head', None)
            previous_hash = prev_entry.block_hash if prev_entry else fallback_heads.get(track.id)
            nonce = f"{track.id}:{int(timestamp.timestamp())}"
            metadata = {
                "track_id": track.id,
                "title": track.title,
                "artistname": track.artistname,
                "genre": track.genre,
                "user_id": track.user_id,
                "uploaded_at": track.uploaded_at.isoformat() if track.uploaded_at else None,
            }
            all_snapshots.append({
                "track": track,
                "metrics": metrics,
                "metadata": metadata,
                "previous_hash": previous_hash,
                "nonce": nonce,
                "timestamp": timestamp,
            })
        return all_snapshots

    def _build_snapshot(self, track, timestamp):
        """Build snapshot data for a single track."""
        metrics = self._collect_metrics(track, window_end=timestamp.date())
        previous_entry = track.chain_head or (
            self.session.query(TrackChain)
            .filter(TrackChain.track_id == track.id)
            .order_by(TrackChain.timestamp.desc())
            .first()
        )
        previous_hash = previous_entry.block_hash if previous_entry else None
        nonce = f"{track.id}:{int(timestamp.timestamp())}"

        metadata = {
            "track_id": track.id,
            "title": track.title,
            "artistname": track.artistname,
            "genre": track.genre,
            "user_id": track.user_id,
            "uploaded_at": track.uploaded_at.isoformat() if track.uploaded_at else None,
        }

        return {
            "track": track,
            "metrics": metrics,
            "metadata": metadata,
            "previous_hash": previous_hash,
            "nonce": nonce,
            "timestamp": timestamp,
        }

    def _raw_metrics_from_progression(self, progression):
        """Calculate raw metrics dict from progression metrics in memory."""
        listenings = int(progression.get("listenings") or 0)
        playtime = float(progression.get("playtime") or 0.0)
        likes = int(progression.get("likes") or 0)
        boosts = int(progression.get("boosts") or 0)
        follows = int(progression.get("follows") or 0)
        downloads = int(progression.get("downloads") or 0)
        comments = int(progression.get("comments") or 0)

        def calc(role):
            mccc = (
                playtime * float(MCCC_PER_SEC[role]) +
                likes * float(MCCC_PER_Like[role]) +
                boosts * float(MCCC_PER_Boost[role]) +
                follows * float(MCCC_PER_TrackFollow[role]) +
                downloads * float(MCCC_PER_Download[role]) +
                comments * float(MCCC_PER_Comment[role])
            )
            fuel = (
                playtime * float(FUEL_PER_SEC[role]) +
                likes * float(FUEL_PER_Like[role]) +
                boosts * float(FUEL_PER_Boost[role]) +
                follows * float(FUEL_PER_TrackFollow[role]) +
                downloads * float(FUEL_PER_Download[role]) +
                comments * float(FUEL_PER_Comment[role])
            )
            gas = (
                playtime * float(GAS_PER_SEC[role]) +
                likes * float(GAS_PER_Like[role]) +
                boosts * float(GAS_PER_Boost[role]) +
                follows * float(GAS_PER_TrackFollow[role]) +
                downloads * float(GAS_PER_Download[role]) +
                comments * float(GAS_PER_Comment[role])
            )
            return {"mccc": float(mccc or 0.0), "fuel": float(fuel or 0.0), "gas": float(gas or 0.0)}

        listener = calc("listener")
        creator = calc("creator")
        chain = calc("chain")

        totals = {
            "mccc": listener["mccc"] + creator["mccc"] + chain["mccc"],
            "fuel": listener["fuel"] + creator["fuel"] + chain["fuel"],
            "gas": listener["gas"] + creator["gas"] + chain["gas"],
        }
        roi = totals["mccc"] * 3 - (totals["fuel"] + totals["gas"])
        attraction_score = likes * 2 + boosts * 2 + follows * 3 + downloads * 5 + comments * 2

        return {
            "listenings": listenings,
            "playtime": playtime,
            "likes": likes,
            "boosts": boosts,
            "track_follows": follows,
            "downloads": downloads,
            "comments": comments,
            "roles": {"listener": listener, "creator": creator, "chain": chain},
            "totals": totals,
            "roi": float(roi or 0.0),
            "attraction_score": float(attraction_score or 0.0),
            "progression": progression,
        }

    def _collect_metrics(self, track, window_end=None):
        """Collect comprehensive metrics for a track."""
        progression = compute_progression_json(self.session, track.id)
        metrics = self._raw_metrics_from_progression(progression)
        try:
            return enrich_track_metrics_with_field_pressure(
                self.session,
                track.id,
                metrics,
                window_end=window_end,
            )
        except Exception as exc:
            logging.warning(
                "Field pressure skipped for track_id=%s: %s",
                track.id,
                exc,
            )
            return metrics

    def _aggregate_block_totals(self, snapshots):
        """Aggregate totals across all track snapshots."""
        totals = {
            "listenings": 0,
            "playtime": 0.0,
            "likes": 0,
            "boosts": 0,
            "track_follows": 0,
            "downloads": 0,
            "comments": 0,
            "mccc": 0.0,
            "fuel": 0.0,
            "gas": 0.0,
            "roi": 0.0,
            "attraction_score": 0.0,
        }
        for snap in snapshots:
            metrics = snap["metrics"]
            totals["listenings"] += metrics["listenings"]
            totals["playtime"] += metrics["playtime"]
            totals["likes"] += metrics["likes"]
            totals["boosts"] += metrics["boosts"]
            totals["track_follows"] += metrics["track_follows"]
            totals["downloads"] += metrics["downloads"]
            totals["comments"] += metrics["comments"]
            totals["mccc"] += metrics["totals"]["mccc"]
            totals["fuel"] += metrics["totals"]["fuel"]
            totals["gas"] += metrics["totals"]["gas"]
            totals["roi"] += metrics["roi"]
            totals["attraction_score"] += metrics["attraction_score"]
        return totals

    def _compute_block_hash(self, previous_hash, payload, timestamp):
        """Compute SHA256 hash for block."""
        payload_str = json.dumps(payload, sort_keys=True, default=float)
        raw = f"{previous_hash}|{payload_str}|{timestamp.isoformat()}"
        return hashlib.sha256(raw.encode()).hexdigest()

    def _create_chain_entry(self, block, snapshot, reason):
        """Create TrackChain entry for a track snapshot."""
        metrics = snapshot["metrics"]
        roles = metrics["roles"]
        totals = metrics["totals"]

        entry = TrackChain(
            block_id=block.id,
            track_id=snapshot["track"].id,
            reason=reason,
            timestamp=snapshot["timestamp"],
            listenings=metrics["listenings"],
            playtime=int(round(metrics["playtime"])),
            likes=metrics["likes"],
            boosts=metrics["boosts"],
            track_follows=metrics["track_follows"],
            downloads=metrics["downloads"],
            comments=metrics["comments"],
            mccc=totals["mccc"],
            fuel=totals["fuel"],
            gas=totals["gas"],
            mccc_burn=0.0,
            fuel_burn=0.0,
            gas_burn=0.0,
            mccc_listener=roles["listener"]["mccc"],
            fuel_listener=roles["listener"]["fuel"],
            gas_listener=roles["listener"]["gas"],
            mccc_creator=roles["creator"]["mccc"],
            fuel_creator=roles["creator"]["fuel"],
            gas_creator=roles["creator"]["gas"],
            total_mccc=totals["mccc"],
            total_fuel=totals["fuel"],
            total_gas=totals["gas"],
            roi=metrics["roi"],
            attraction_score=metrics["attraction_score"],
            track_metadata_snapshot=snapshot["metadata"],
            breakdown_json=roles,
            previous_hash=snapshot["previous_hash"],
            nonce=snapshot["nonce"],
            progression_json=None,
        )
        entry.block_hash = entry.compute_hash()
        return entry

    def _create_subblock(self, block, snapshot, rank, reason, cached_prev_hash=None, cached_artistname=None):
        """Create TrackSubBlock for top-ranked tracks."""
        track = snapshot["track"]
        metrics = snapshot["metrics"]
        progression = metrics.get("progression")
        if not progression:
            try:
                progression = compute_progression_json(self.session, track.id)
            except Exception:
                progression = {}

        if cached_prev_hash is not None:
            previous_hash = cached_prev_hash
        else:
            previous_subblock = self.session.query(TrackSubBlock).filter_by(track_id=track.id).order_by(TrackSubBlock.id.desc()).first()
            previous_hash = previous_subblock.block_hash if previous_subblock else "0" * 64

        artistname = track.artistname or cached_artistname
        if not artistname:
            artistname = User.query.get(track.user_id).username if track.user_id else "Unknown"

        subblock = TrackSubBlock(
            block_id=block.id,
            track_id=track.id,
            title=track.title,
            genre=track.genre,
            artistname=artistname,
            rank=rank,
            listenings=metrics["listenings"],
            playtime=metrics["playtime"],
            likes=metrics["likes"],
            boosts=metrics["boosts"],
            track_follows=metrics["track_follows"],
            downloads=metrics["downloads"],
            comments=metrics["comments"],
            mccc=metrics["totals"]["mccc"],
            fuel=metrics["totals"]["fuel"],
            gas=metrics["totals"]["gas"],
            roi=metrics["roi"],
            attraction_score=metrics["attraction_score"],
            total_mccc=metrics["totals"]["mccc"],
            total_fuel=metrics["totals"]["fuel"],
            total_gas=metrics["totals"]["gas"],
            previous_hash=previous_hash,
            progression_json=progression,
            timestamp=block.timestamp,
        )
        self.session.add(subblock)


_PAGE_SOUL_CACHE: dict = {}


@trackblockchain_bp.route('/', methods=['GET'], endpoint='track_blockchain', strict_slashes=False)
def track_blockchain():
    """Track-blockchain HTML explorer."""
    page = request.args.get('page', 1, type=int)
    per_page = 31

    refresh_result = refresh_track_blockchain_state(include_serialized=True)
    blocks_serialized = refresh_result["blocks_serialized"]
    per_track_totals_dict = refresh_result["per_track_totals"]
    aggregated_totals = refresh_result["aggregated_totals"]
    track_meta = refresh_result["track_meta"]
    tracks = refresh_result["tracks"]
    now = refresh_result["now"]

    total_tracks = len(tracks)
    total_pages = max(1, ceil(total_tracks / per_page)) if per_page else 1
    page = max(1, min(page, total_pages))
    page_blocks = blocks_serialized[(page - 1) * per_page : page * per_page]

    fp_values = [
        v.get("field_pressure")
        for v in per_track_totals_dict.values()
        if v.get("field_pressure")
    ]
    tfps_summary = {}
    if fp_values:
        hottest = max(fp_values, key=lambda fp: float(fp.get("pressure_final") or 0))
        tfps_summary = {
            "avg_final": sum(float(fp.get("pressure_final") or 0) for fp in fp_values) / len(fp_values),
            "avg_current": sum(float(fp.get("pressure_current") or 0) for fp in fp_values) / len(fp_values),
            "avg_resonance": sum(float(fp.get("pressure_resonance") or 0) for fp in fp_values) / len(fp_values),
            "heat_badge": hottest.get("heat_badge", ""),
            "field_state_label": hottest.get("field_state_label", ""),
            "as_of": fp_values[0].get("as_of") or fp_values[0].get("day_label"),
            "track_count": len(fp_values),
        }

    full_stats = attach_network_reward_economics({
        "listenings": aggregated_totals["listenings"],
        "playtime": aggregated_totals["playtime"],
        "likes": aggregated_totals["likes"],
        "boosts": aggregated_totals["boosts"],
        "follows": aggregated_totals["follows"],
        "downloads": aggregated_totals["downloads"],
        "comments": aggregated_totals["comments"],
        "mccc": aggregated_totals["mccc"],
        "fuel_total": aggregated_totals["base_fuel"],
        "gas_total": aggregated_totals["base_gas"],
        "roi_all": (
            aggregated_totals["mccc"] / aggregated_totals["base_fuel"]
        ) if aggregated_totals["base_fuel"] else 0.0,
        "attraction_score": aggregated_totals["attraction_score"],
        "tfps": tfps_summary,
    })

    try:
        today = today_berlin()
        overall_network_stats_this_day = safe_overall_network_stats_for_day(today)
        overall_network_stats_last_day = safe_overall_network_stats_for_day(today - timedelta(days=1))
    except Exception as exc:
        logger.exception("Failed to build daily network stats panels: %s", exc)
        today = today_berlin()
        overall_network_stats_this_day = safe_overall_network_stats_for_day(today)
        overall_network_stats_last_day = safe_overall_network_stats_for_day(today - timedelta(days=1))

    top_13_snapshot, anchor_block = build_top13_snapshot_rows(
        db.session,
        blocks_serialized=blocks_serialized,
        per_track_totals=per_track_totals_dict,
    )
    snapshot_block = build_network_snapshot_meta(
        db.session,
        anchor_block=anchor_block,
        top13_rows=top_13_snapshot,
        aggregated_totals={
            **aggregated_totals,
            "roi_all": (
                aggregated_totals["mccc"] / aggregated_totals["base_fuel"]
            ) if aggregated_totals.get("base_fuel") else 0.0,
        },
        now=now,
    )

    track_id_to_block = {b["track_id"]: b for b in blocks_serialized if "track_id" in b}
    for row in top_13_snapshot:
        tid = int(row.get("track_id") or 0)
        block = track_id_to_block.get(tid)
        if block and row.get("live_ranked"):
            prog = block.get("progression_json", {})
            row["mccc"] = prog.get("mccc", row.get("mccc", 0))
            row["fuel"] = prog.get("fuel", row.get("fuel", 0))
            row["gas"] = prog.get("gas", row.get("gas", 0))
            row["roi"] = prog.get("roi", row.get("roi", 0))

    try:
        global_chart_json, chain_chart_json = get_chart_data()
    except Exception as exc:
        logger.exception("Failed to build track-blockchain chart data: %s", exc)
        global_chart_json, chain_chart_json = {}, {}

    soul_by_track = {}
    soul_present_by_track = {}
    energy_proof_by_track = {}
    replay_soul = request.args.get("replay", "").lower() in ("1", "true", "yes")
    soul_theme = request.args.get("soul_theme", "emoji")
    extra_projection_ids = set(
        int(r.get("track_id") or 0) for r in top_13_snapshot if r.get("track_id")
    )
    soul_states = {}
    now_ts = time.time()
    cache_key = (page, soul_theme)
    if not replay_soul and cache_key in _PAGE_SOUL_CACHE:
        c_ts, c_sbt, c_spbt, c_epbt, c_ss = _PAGE_SOUL_CACHE[cache_key]
        if now_ts - c_ts < 30.0:
            soul_by_track, soul_present_by_track, energy_proof_by_track, soul_states = c_sbt, c_spbt, c_epbt, c_ss

    if not soul_by_track:
        try:
            from routes.trackblockchain.blockchain_ui_helpers import (
                build_soul_projections_for_trackblocks,
            )

            soul_by_track, soul_present_by_track, energy_proof_by_track = (
                build_soul_projections_for_trackblocks(
                    page_blocks,
                    per_track_totals_dict,
                    replay_soul=replay_soul,
                    soul_theme=soul_theme,
                    extra_track_ids=extra_projection_ids,
                    soul_states_out=soul_states,
                )
            )
            if not replay_soul:
                _PAGE_SOUL_CACHE[cache_key] = (now_ts, soul_by_track, soul_present_by_track, energy_proof_by_track, soul_states)
        except Exception as exc:
            logger.exception("Failed to build track soul projections: %s", exc)

    try:
        for row in top_13_snapshot:
            tid = int(row.get("track_id") or 0)
            state = soul_states.get(tid)
            if not state:
                continue
            from musicchain.presentation.energy_bundle import resolve_economy_display

            ec = state.economy.to_dict()
            display = resolve_economy_display(ec)
            ix = state.interaction.to_dict()
            row["mccc"] = display["mccc"]
            row["fuel"] = display["fuel"]
            row["gas"] = display["gas"]
            row["roi"] = display["roi"]
            row["rank"] = row.get("rank") or 0
            row["listenings"] = ix.get("listenings", row.get("listenings", 0))
            row["playtime"] = ix.get("playtime", row.get("playtime", 0))
            row["likes"] = ix.get("likes", row.get("likes", 0))
            row["boosts"] = ix.get("boosts", row.get("boosts", 0))
            row["follows"] = ix.get("follows", row.get("follows", 0))
            row["downloads"] = ix.get("downloads", row.get("downloads", 0))
            row["comments"] = ix.get("comments", row.get("comments", 0))
            row["field_pressure"] = state.tfps.to_dict()
    except Exception as exc:
        logger.exception("Failed to attach soul economy to top13: %s", exc)

    return render_template(
        "track_blockchain.html",
        blocks=page_blocks,
        top_13_snapshot=top_13_snapshot,
        snapshot_block=snapshot_block,
        total_pages=total_pages,
        page=page,
        global_chart_json=global_chart_json,
        chain_chart_json=chain_chart_json,
        full_stats=full_stats,
        overall_network_stats_this_day=overall_network_stats_this_day,
        overall_network_stats_last_day=overall_network_stats_last_day,
        track_meta=track_meta,
        per_track_totals=per_track_totals_dict,
        soul_by_track=soul_by_track,
        soul_present_by_track=soul_present_by_track,
        energy_proof_by_track=energy_proof_by_track,
    )


@trackblockchain_bp.route('/history', methods=['GET'], endpoint='track_blockchain_history', strict_slashes=False)
def track_blockchain_history():
    """Paginated archive of daily Overall Network Stats (older than yesterday)."""
    page = request.args.get('page', 1, type=int)
    day_stats, total_pages, page = compute_overall_network_stats_history_page(page)

    return render_template(
        'track_blockchain_history.html',
        day_stats=day_stats,
        page=page,
        total_pages=total_pages,
        per_page=NETWORK_STATS_HISTORY_PER_PAGE,
    )


@trackblockchain_bp.route('/overview', methods=['GET'])
@login_required
def blockchain_overview():
    """Overview page for blockchain statistics and management."""
    if not current_user.is_admin:
        flash("You are not authorized to view this page.", "danger")
        return redirect(url_for("index"))
    
    title = "MusicChain - Blockchain Overview"
    
    # Get blockchain statistics
    total_blocks = db.session.query(func.count(TrackBlock.id)).scalar() or 0
    total_chain_entries = db.session.query(func.count(TrackChain.id)).scalar() or 0
    total_subblocks = db.session.query(func.count(TrackSubBlock.id)).scalar() or 0
    
    # Get recent blocks
    recent_blocks = db.session.query(TrackBlock).order_by(TrackBlock.timestamp.desc()).limit(10).all()
    
    # Get top tracks by blockchain metrics
    top_tracks = db.session.query(Track).filter(
        Track.is_deleted == False
    ).order_by(Track.attraction_score.desc()).limit(10).all()
    
    return render_template(
        'blockchain_overview.html',
        title=title,
        total_blocks=total_blocks,
        total_chain_entries=total_chain_entries,
        total_subblocks=total_subblocks,
        recent_blocks=recent_blocks,
        top_tracks=top_tracks
    )


@trackblockchain_bp.route('/data', methods=['GET'])
def track_blockchain_data():
    """Chart data for track-blockchain visualizations (also legacy /track-blockchain-data)."""
    try:
        global_chart_json, chain_chart_json = get_chart_data()
        return jsonify({
            "global_chart_json": global_chart_json,
            "chain_chart_json": chain_chart_json,
            "blocks": [],
        })
    except Exception as e:
        logger.error(f"Error getting blockchain chart data: {str(e)}")
        return jsonify({"error": str(e)}), 500


@trackblockchain_bp.route('/api/create-snapshot', methods=['POST'])
@login_required
def create_blockchain_snapshot():
    """Create a new blockchain snapshot."""
    if not current_user.is_admin:
        return jsonify({"error": "Admin access required"}), 403
    
    try:
        reason = request.json.get('reason', 'manual')
        top_n = request.json.get('top_n', 13)
        
        service = TrackBlockchainService()
        block = service.append_snapshot(reason=reason, top_n=top_n)
        
        if block:
            return jsonify({
                'success': True,
                'message': f'Blockchain snapshot created successfully',
                'block': {
                    'id': block.id,
                    'block_hash': block.block_hash,
                    'timestamp': block.timestamp.isoformat(),
                    'track_count': block.track_count
                }
            })
        else:
            return jsonify({
                'success': False,
                'error': 'Failed to create blockchain snapshot'
            }), 500
            
    except Exception as e:
        logger.error(f"Error creating blockchain snapshot: {str(e)}")
        return jsonify({"error": str(e)}), 500


@trackblockchain_bp.route('/api/track-metrics/<int:track_id>', methods=['GET'])
@login_required
def get_track_blockchain_metrics(track_id):
    """Get comprehensive blockchain metrics for a specific track."""
    try:
        track = db.session.query(Track).filter_by(id=track_id).first()
        if not track:
            return jsonify({"error": "Track not found"}), 404
        
        service = TrackBlockchainService()
        snapshot = service._build_snapshot(track, datetime.utcnow())
        
        return jsonify({
            'track_id': track.id,
            'title': track.title,
            'artistname': track.artistname,
            'metrics': snapshot['metrics'],
            'blockchain_data': {
                'previous_hash': snapshot['previous_hash'],
                'nonce': snapshot['nonce'],
                'timestamp': snapshot['timestamp'].isoformat()
            }
        })
        
    except Exception as e:
        logger.error(f"Error getting track blockchain metrics: {str(e)}")
        return jsonify({"error": str(e)}), 500


@trackblockchain_bp.route('/api/blockchain-stats', methods=['GET'])
@login_required
def get_blockchain_statistics():
    """Get comprehensive blockchain statistics."""
    try:
        # Basic counts
        total_blocks = db.session.query(func.count(TrackBlock.id)).scalar() or 0
        total_chain_entries = db.session.query(func.count(TrackChain.id)).scalar() or 0
        total_subblocks = db.session.query(func.count(TrackSubBlock.id)).scalar() or 0
        
        # Resource totals
        resource_totals = db.session.query(
            func.sum(TrackBlock.mccc).label('total_mccc'),
            func.sum(TrackBlock.fuel).label('total_fuel'),
            func.sum(TrackBlock.gas).label('total_gas'),
            func.sum(TrackBlock.roi).label('total_roi'),
            func.sum(TrackBlock.attraction_score).label('total_attraction')
        ).first()
        
        # Recent activity
        recent_blocks = db.session.query(TrackBlock).filter(
            TrackBlock.timestamp >= datetime.utcnow() - timedelta(days=7)
        ).count()
        
        # Top tracks
        top_tracks = db.session.query(Track).filter(
            Track.is_deleted == False
        ).order_by(Track.attraction_score.desc()).limit(5).all()
        
        return jsonify({
            'statistics': {
                'total_blocks': total_blocks,
                'total_chain_entries': total_chain_entries,
                'total_subblocks': total_subblocks,
                'recent_blocks_7_days': recent_blocks
            },
            'resource_totals': {
                'total_mccc': float(resource_totals.total_mccc or 0),
                'total_fuel': float(resource_totals.total_fuel or 0),
                'total_gas': float(resource_totals.total_gas or 0),
                'total_roi': float(resource_totals.total_roi or 0),
                'total_attraction': float(resource_totals.total_attraction or 0)
            },
            'top_tracks': [
                {
                    'id': track.id,
                    'title': track.title,
                    'artistname': track.artistname,
                    'attraction_score': float(track.attraction_score or 0)
                }
                for track in top_tracks
            ]
        })
        
    except Exception as e:
        logger.error(f"Error getting blockchain statistics: {str(e)}")
        return jsonify({"error": str(e)}), 500


@trackblockchain_bp.route('/api/validate-chain', methods=['POST'])
@login_required
def validate_blockchain():
    """Validate blockchain integrity and consistency."""
    if not current_user.is_admin:
        return jsonify({"error": "Admin access required"}), 403
    
    try:
        validation_results = {
            'is_valid': True,
            'errors': [],
            'warnings': [],
            'statistics': {}
        }
        
        # Check for missing previous hashes
        blocks = db.session.query(TrackBlock).order_by(TrackBlock.timestamp.asc()).all()
        for i, block in enumerate(blocks):
            if i > 0:
                expected_previous = blocks[i-1].block_hash
                if block.previous_hash != expected_previous:
                    validation_results['is_valid'] = False
                    validation_results['errors'].append(
                        f"Block {block.id} has incorrect previous hash"
                    )
        
        # Check for orphaned chain entries
        orphaned_entries = db.session.query(TrackChain).filter(
            ~TrackChain.block_id.in_([b.id for b in blocks])
        ).count()
        
        if orphaned_entries > 0:
            validation_results['warnings'].append(
                f"Found {orphaned_entries} orphaned chain entries"
            )
        
        validation_results['statistics'] = {
            'total_blocks_checked': len(blocks),
            'orphaned_chain_entries': orphaned_entries,
            'validation_timestamp': datetime.utcnow().isoformat()
        }
        
        return jsonify(validation_results)
        
    except Exception as e:
        logger.error(f"Error validating blockchain: {str(e)}")
        return jsonify({"error": str(e)}), 500


def register_trackblockchain_routes(app):
    """Register track-blockchain routes with Flask app."""
    if trackblockchain_bp.name not in app.blueprints:
        app.register_blueprint(trackblockchain_bp, url_prefix='/trackblockchain')

    # Ensure both /track-blockchain and /trackblockchain work seamlessly
    if 'track_blockchain' not in app.view_functions:
        app.add_url_rule(
            '/track-blockchain',
            endpoint='track_blockchain',
            view_func=track_blockchain,
            methods=['GET'],
            strict_slashes=False,
        )
    else:
        app.view_functions['track_blockchain'] = track_blockchain

    if 'track_blockchain_hyphen' not in app.view_functions:
        app.add_url_rule(
            '/track-blockchain',
            endpoint='track_blockchain_hyphen',
            view_func=track_blockchain,
            methods=['GET'],
            strict_slashes=False,
        )

    if 'track_blockchain_chart_data' not in app.view_functions:
        app.add_url_rule(
            '/track-blockchain-data',
            endpoint='track_blockchain_chart_data',
            view_func=track_blockchain_data,
            methods=['GET'],
        )
    else:
        app.view_functions['track_blockchain_chart_data'] = track_blockchain_data
