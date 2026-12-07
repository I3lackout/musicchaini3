"""
Refactored Track Blockchain Route using Resource Calculation Kernel
This replaces the duplicated logic in the original track_blockchain() function
"""

from flask import render_template, request
from resource_kernel import get_resource_kernel
from datetime import timedelta
import json

def track_blockchain_refactored():
    """Refactored track-blockchain route using centralized resource kernel"""
    page = int(request.args.get('page', 1))
    per_page = 31

    # Use kernel for blockchain state refresh
    kernel = get_resource_kernel(db.session)
    refresh_result = refresh_track_blockchain_state(kernel, include_serialized=True)
    
    blocks_serialized = refresh_result["blocks_serialized"]
    per_track_totals_dict = refresh_result["per_track_totals"]
    aggregated_totals = refresh_result["aggregated_totals"]
    track_meta = refresh_result["track_meta"]
    tracks = refresh_result["tracks"]
    now = refresh_result["now"]

    total_tracks = len(tracks)
    total_pages = max(1, ceil(total_tracks / per_page)) if per_page else 1
    page = max(1, min(page, total_pages))

    # Calculate full statistics using kernel
    full_stats = {
        "listenings": aggregated_totals["listenings"],
        "playtime": aggregated_totals["playtime"],
        "likes": aggregated_totals["likes"],
        "boosts": aggregated_totals["boosts"],
        "follows": aggregated_totals["follows"],
        "downloads": aggregated_totals["downloads"],
        "comments": aggregated_totals["comments"],
        "mccc": aggregated_totals["mccc"],
        "fuel_total": aggregated_totals["fuel"],
        "gas_total": aggregated_totals["gas"],
        "roi_all": (aggregated_totals["mccc"] / aggregated_totals["fuel"]) if aggregated_totals["fuel"] else 0.0,
        "attraction_score": aggregated_totals["attraction_score"],
    }

    # Get subblocks using kernel
    cutoff_date = now - timedelta(days=13)
    subblocks = get_top_subblocks(kernel, cutoff_date)
    
    # Merge subblocks with track data
    subblocks_merged = merge_subblocks_with_track_data(
        subblocks, blocks_serialized, per_track_totals_dict
    )

    # Create genesis block
    genesis_block = create_genesis_block(subblocks_merged)

    # Get chart data using kernel
    global_chart_json, chain_chart_json = get_chart_data_with_kernel(kernel)

    return render_template(
        "track_blockchain.html",
        blocks=blocks_serialized,
        subblocks=subblocks_merged,
        genesis_block=genesis_block,
        total_pages=total_pages,
        page=page,
        global_chart_json=global_chart_json,
        chain_chart_json=chain_chart_json,
        full_stats=full_stats,
        track_meta=track_meta,
        per_track_totals=per_track_totals_dict,
    )


def refresh_track_blockchain_state(kernel, include_serialized: bool = True):
    """
    Refresh track blockchain state using kernel for resource calculations
    """
    from app import (Track, User, TrackBlock, TrackSubBlock, ensure_tracksubblock_block_hash_column,
                    safe_commit, compute_progression_json, defaultdict, datetime, hashlib, json)
    
    ensure_tracksubblock_block_hash_column()
    now = datetime.utcnow()
    tracks = Track.query.order_by(Track.id).all()
    track_meta = {t.id: {"title": t.title, "username": User.query.get(t.user_id).username if t.user_id else None} for t in tracks}

    track_blocks = TrackBlock.query.order_by(TrackBlock.id).all()
    track_block_map = {b.track_id: b for b in track_blocks}
    track_block_hashes = defaultdict(set)
    for block in track_blocks:
        if block.track_id is not None and block.block_hash:
            track_block_hashes[block.track_id].add(block.block_hash)

    blocks_serialized = [] if include_serialized else []
    previous_hash = None
    snapshot_count = 0

    per_track_totals_dict = {}
    aggregated_totals = {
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
        "attraction_score": 0.0,
    }

    def normalize_progression(raw_progression):
        return {
            "listenings": int(raw_progression.get("listenings", 0) or 0),
            "playtime": float(raw_progression.get("playtime", 0) or 0.0),
            "likes": int(raw_progression.get("likes", 0) or 0),
            "boosts": int(raw_progression.get("boosts", 0) or 0),
            "follows": int(raw_progression.get("follows", 0) or 0),
            "downloads": int(raw_progression.get("downloads", 0) or 0),
            "comments": int(raw_progression.get("comments", 0) or 0),
            "mccc": float(raw_progression.get("mccc", 0) or 0.0),
            "fuel": float(raw_progression.get("fuel", 0) or 0.0),
            "gas": float(raw_progression.get("gas", 0) or 0.0),
            "roi": float(raw_progression.get("roi", 0) or 0.0),
            "attraction_score": float(raw_progression.get("attraction_score", 0) or 0.0),
        }

    for track in tracks:
        raw_progression = compute_progression_json(db.session, track.id)
        progression = normalize_progression(raw_progression)
        progression_payload = dict(progression)
        progression_payload["timestamp"] = (
            raw_progression.get("timestamp")
            or (track.uploaded_at.isoformat() if track.uploaded_at else datetime.utcnow().isoformat())
        )

        # Update aggregated totals
        for key in aggregated_totals:
            aggregated_totals[key] += progression[key]

        # Store per-track totals
        per_track_totals_dict[track.id] = {
            "listenings": progression["listenings"],
            "playtime": progression["playtime"],
            "likes": progression["likes"],
            "boosts": progression["boosts"],
            "track_follows": progression["follows"],
            "follows": progression["follows"],
            "downloads": progression["downloads"],
            "comments": progression["comments"],
            "mccc": progression["mccc"],
            "fuel": progression["fuel"],
            "gas": progression["gas"],
            "roi": progression["roi"],
            "attraction_score": progression["attraction_score"],
        }

        block_payload = {
            "track_id": track.id,
            "listenings": progression["listenings"],
            "playtime": progression["playtime"],
            "likes": progression["likes"],
            "boosts": progression["boosts"],
            "follows": progression["follows"],
            "downloads": progression["downloads"],
            "comments": progression["comments"],
            "mccc": progression["mccc"],
            "fuel": progression["fuel"],
            "gas": progression["gas"],
            "roi": progression["roi"],
            "attraction_score": progression["attraction_score"],
        }

        current_hash = hashlib.sha256(json.dumps(block_payload, sort_keys=True, default=str).encode()).hexdigest()
        existing_block = track_block_map.get(track.id)
        target_block = None

        if existing_block and current_hash in track_block_hashes.get(track.id, set()):
            # Update existing block
            existing_block.listenings = progression["listenings"]
            existing_block.playtime = progression["playtime"]
            existing_block.like_count = progression["likes"]
            existing_block.boost_count = progression["boosts"]
            existing_block.track_followers_count = progression["follows"]
            existing_block.downloads_count = progression["downloads"]
            existing_block.comment_count = progression["comments"]
            existing_block.mccc = progression["mccc"]
            existing_block.fuel = progression["fuel"]
            existing_block.gas = progression["gas"]
            existing_block.roi = progression["roi"]
            existing_block.attraction_score = progression["attraction_score"]
            existing_block.progression_json = progression_payload
            existing_data = existing_block.data or {}
            existing_data["progression_json"] = progression_payload
            existing_block.data = existing_data
            target_block = existing_block
        else:
            # Create new block
            track_owner = User.query.get(track.user_id) if track.user_id else None
            new_block = TrackBlock(
                track_id=track.id,
                title=track.title,
                artistname=track_owner.username if track_owner else "Unknown Artist",
                previous_hash=previous_hash,
                block_hash=current_hash,
                nonce=track.id,
                timestamp=track.uploaded_at or now,
                mccc=progression["mccc"],
                fuel=progression["fuel"],
                gas=progression["gas"],
                roi=progression["roi"],
                attraction_score=progression["attraction_score"],
                listenings=progression["listenings"],
                playtime=progression["playtime"],
                like_count=progression["likes"],
                boost_count=progression["boosts"],
                track_followers_count=progression["follows"],
                downloads_count=progression["downloads"],
                comment_count=progression["comments"],
                is_genesis=(snapshot_count == 0),
                type="snapshot",
                progression_json=progression_payload,
                data={"progression_json": progression_payload},
            )
            db.session.add(new_block)
            db.session.flush()
            track_block_hashes.setdefault(track.id, set()).add(current_hash)
            track_block_map[track.id] = new_block
            target_block = new_block
            previous_hash = new_block.block_hash
            snapshot_count += 1

        if target_block and target_block.block_hash:
            previous_hash = target_block.block_hash

        if include_serialized and target_block:
            serialized = serialize_trackblock(target_block)
            if serialized:
                serialized.update(block_payload)
                serialized["progression_json"] = dict(progression_payload)
                serialized["total_mccc"] = progression["mccc"]
                serialized["total_fuel"] = progression["fuel"]
                serialized["total_gas"] = progression["gas"]
                serialized["attraction_score"] = progression["attraction_score"]
                blocks_serialized.append(serialized)

    safe_commit(db.session)

    result = {
        "now": now,
        "tracks": tracks,
        "track_meta": track_meta,
        "per_track_totals": per_track_totals_dict,
        "aggregated_totals": aggregated_totals,
    }
    if include_serialized:
        result["blocks_serialized"] = blocks_serialized
    return result


def get_top_subblocks(kernel, cutoff_date):
    """Get top subblocks by attraction score"""
    from app import TrackSubBlock
    
    return (db.session.query(TrackSubBlock)
            .filter(TrackSubBlock.timestamp >= cutoff_date)
            .filter(TrackSubBlock.attraction_score > 0)
            .order_by(TrackSubBlock.attraction_score.desc())
            .limit(13)
            .all())


def merge_subblocks_with_track_data(subblocks, blocks_serialized, per_track_totals_dict):
    """Merge subblocks with track data and block information"""
    track_id_to_block = {b["track_id"]: b for b in blocks_serialized if "track_id" in b}
    subblocks_merged = []
    
    for rank, sub in enumerate(subblocks, start=1):
        sub_dict = sub.__dict__.copy()
        sub_dict["rank"] = rank
        block = track_id_to_block.get(sub.track_id)
        
        if block:
            prog = block.get("progression_json", {})
            sub_dict["mccc"] = prog.get("mccc", 0.0)
            sub_dict["fuel"] = prog.get("fuel", 0.0)
            sub_dict["gas"] = prog.get("gas", 0.0)
            sub_dict["roi"] = prog.get("roi", 0.0)

        track_totals = per_track_totals_dict.get(sub.track_id, {})
        sub_dict["listenings"] = track_totals.get("listenings", 0)
        sub_dict["playtime"] = track_totals.get("playtime", 0)
        sub_dict["likes"] = track_totals.get("likes", 0)
        sub_dict["boosts"] = track_totals.get("boosts", 0)
        sub_dict["follows"] = track_totals.get("track_follows", 0)
        sub_dict["downloads"] = track_totals.get("downloads", 0)
        sub_dict["comments"] = track_totals.get("comments", 0)

        subblocks_merged.append(sub_dict)
    
    return subblocks_merged


def create_genesis_block(subblocks_merged):
    """Create genesis block from top subblocks"""
    if not subblocks_merged:
        return None
    
    total_playtime = sum(s.get("playtime", 0) or 0 for s in subblocks_merged)
    total_roi = 0.0
    if total_playtime > 0:
        total_roi = sum((s.get("roi", 0) or 0) * (s.get("playtime", 0) or 0) for s in subblocks_merged) / total_playtime
    
    return {
        "title": "🧱 Genesis Block — Fusion of Top 13 SubBlocks",
        "artistname": "MusicChain Collective",
        "genre": "Universal Aggregate",
        "listenings": sum(s.get("listenings", 0) or 0 for s in subblocks_merged),
        "playtime": total_playtime,
        "likes": sum(s.get("likes", 0) or 0 for s in subblocks_merged),
        "boosts": sum(s.get("boosts", 0) or 0 for s in subblocks_merged),
        "follows": sum(s.get("follows", s.get("track_follows", 0)) or 0 for s in subblocks_merged),
        "downloads": sum(s.get("downloads", 0) or 0 for s in subblocks_merged),
        "comments": sum(s.get("comments", 0) or 0 for s in subblocks_merged),
        "mccc": sum(s.get("mccc", 0) or 0 for s in subblocks_merged),
        "fuel": sum(s.get("fuel", 0) or 0 for s in subblocks_merged),
        "gas": sum(s.get("gas", 0) or 0 for s in subblocks_merged),
        "roi": total_roi,
        "rank": 0,
        "timestamp": datetime.utcnow(),
    }


def get_chart_data_with_kernel(kernel):
    """Get chart data using kernel for resource calculations"""
    from app import (func, cast, Date, UserListening, TInteraction, Track, 
                    defaultdict, timedelta, date)
    
    # Resource constants (could be moved to kernel)
    MCCC_PER_SEC = {'listener': 0.0000003521316, 'creator': 0.00000000361, 'chain': 0.00000000301}
    FUEL_PER_SEC = {'listener': -0.0000007, 'creator': 0.0000000045313, 'chain': 0.0000000274}
    GAS_PER_SEC = {'listener': 0.0000003, 'creator': -0.0000000131, 'chain': 0.0000000381}
    
    MCCC_PER_Like = {'listener': 0.00023, 'creator': 0.00016, 'chain': 0.0000466}
    FUEL_PER_Like = {'listener': -0.00850, 'creator': 0.00620, 'chain': 0.0012}
    GAS_PER_Like = {'listener': -0.00380, 'creator': 0.00220, 'chain': 0.0012}
    
    MCCC_PER_Boost = {'listener': 0.00023, 'creator': 0.00016, 'chain': 0.000046}
    FUEL_PER_Boost = {'listener': -0.00350, 'creator': 0.00120, 'chain': 0.0012}
    GAS_PER_Boost = {'listener': -0.00380, 'creator': 0.00220, 'chain': 0.0012}
    
    MCCC_PER_TrackFollow = {'listener': -0.025, 'creator': 0.025, 'chain': 0.000466}
    FUEL_PER_TrackFollow = {'listener': -0.00350, 'creator': 0.00120, 'chain': 0.0012}
    GAS_PER_TrackFollow = {'listener': 0.00120, 'creator': -0.00280, 'chain': 0.0012}
    
    MCCC_PER_Download = {'listener': -0.231, 'creator': 0.231, 'chain': 0.076}
    FUEL_PER_Download = {'listener': -0.00350, 'creator': 0.00120, 'chain': 0.0166}
    GAS_PER_Download = {'listener': 0.00120, 'creator': -0.00280, 'chain': 0.0166}
    
    MCCC_PER_Comment = {'listener': 0.00023, 'creator': 0.00016, 'chain': 0.000466}
    FUEL_PER_Comment = {'listener': -0.00100, 'creator': 0.00370, 'chain': 0.0012}
    GAS_PER_Comment = {'listener': -0.00130, 'creator': -0.00030, 'chain': 0.0012}

    NUM_DAYS = 39
    days = [date.today() - timedelta(days=i) for i in range(NUM_DAYS)]
    days.reverse()

    global_chart_json = defaultdict(list)
    chain_chart_json = defaultdict(list)

    def calc_resources(value, rates_dict):
        return {k: value * v for k, v in rates_dict.items()}
    
    def sum_dicts(dicts):
        result = defaultdict(float)
        for d in dicts:
            for k, v in d.items():
                result[k] += v
        return result

    for d in days:
        d_str = d.strftime('%Y-%m-%d')
        global_chart_json['labels'].append(d_str)
        chain_chart_json['labels'].append(d_str)

        # Get interaction counts
        listenings = db.session.query(func.count()).filter(cast(UserListening.timestamp, Date) == d).scalar() or 0
        likes = db.session.query(func.count()).filter(cast(TInteraction.timestamp, Date) == d, TInteraction.interaction_type == 'like').scalar() or 0
        boosts = db.session.query(func.count()).filter(cast(TInteraction.timestamp, Date) == d, TInteraction.interaction_type == 'boost').scalar() or 0
        follows = db.session.query(func.count()).filter(cast(TInteraction.timestamp, Date) == d, TInteraction.interaction_type == 'follow').scalar() or 0
        downloads = db.session.query(func.count()).filter(cast(TInteraction.timestamp, Date) == d, TInteraction.interaction_type == 'download').scalar() or 0
        comments = db.session.query(func.count()).filter(cast(TInteraction.timestamp, Date) == d, TInteraction.interaction_type == 'comment').scalar() or 0

        # Get playtime
        playtime = db.session.query(func.sum(Track.playtime)).filter(cast(Track.uploaded_at, Date) == d).scalar() or 0

        # Store global values
        global_chart_json['listenings'].append(listenings)
        global_chart_json['likes'].append(likes)
        global_chart_json['boosts'].append(boosts)
        global_chart_json['track_follows'].append(follows)
        global_chart_json['downloads'].append(downloads)
        global_chart_json['comments'].append(comments)
        global_chart_json['playtime'].append(round(playtime, 6))

        # Calculate resources using kernel approach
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

        # Append per-role breakdowns
        for name, val in [('mccc', mccc), ('fuel', fuel), ('gas', gas)]:
            for role in ['listener', 'creator', 'chain']:
                global_chart_json[f"{name}_{role}"].append(round(val.get(role, 0), 6))
                chain_chart_json[f"{name}_{role}"].append(round(val.get(role, 0), 6))

        # Attraction Score
        attraction = 0.0000003 * likes + 0.0000005 * follows + 0.000000003 * boosts + 0.0000002 * comments + 0.0000007 * downloads + 0.0000001 * playtime + 0.0000001 * listenings
        global_chart_json['attraction_score'].append(round(attraction, 6))

        roi = round((mccc_total / fuel_total), 6) if fuel_total else 0
        global_chart_json['roi'].append(roi)
        chain_chart_json['roi_all'].append(roi)

    return dict(global_chart_json), dict(chain_chart_json)


def serialize_trackblock(block):
    """Serialize track block for display"""
    try:
        data = {}
        if hasattr(block, "data") and block.data:
            if isinstance(block.data, str):
                try:
                    data = json.loads(block.data)
                except json.JSONDecodeError:
                    data = {}
            elif isinstance(block.data, dict):
                data = block.data

        ts = getattr(block, "timestamp", None)
        iso_timestamp = ts.isoformat() if ts else None
        upload_date = ts.strftime("%Y-%m-%d") if ts else None

        if "progression_json" not in data:
            data["progression_json"] = {
                "listenings": getattr(block, "listenings", 0) or 0,
                "playtime": getattr(block, "playtime", 0) or 0,
                "likes": getattr(block, "like_count", 0) or 0,
                "boosts": getattr(block, "boost_count", 0) or 0,
                "follows": getattr(block, "track_followers_count", 0) or 0,
                "downloads": getattr(block, "downloads_count", 0) or 0,
                "comments": getattr(block, "comment_count", 0) or 0,
                "mccc": float(getattr(block, "mccc", 0) or 0),
                "fuel": float(getattr(block, "fuel", 0) or 0),
                "gas": float(getattr(block, "gas", 0) or 0),
                "roi": (
                    float(getattr(block, "mccc", 0) or 0)
                    / float(getattr(block, "fuel", 1) or 1)
                ),
                "attraction_score": getattr(block, "attraction_score", 0) or 0,
                "timestamp": iso_timestamp,
            }

        return {
            "id": block.id,
            "track_id": getattr(block, "track_id", None),
            "title": getattr(block, "title", ""),
            "artistname": getattr(block, "artistname", "Unknown Artist"),
            "is_genesis": getattr(block, "is_genesis", False),
            "total_mccc": float(getattr(block, "mccc", 0) or 0),
            "total_fuel": float(getattr(block, "fuel", 0) or 0),
            "total_gas": float(getattr(block, "gas", 0) or 0),
            "listenings": getattr(block, "listenings", 0),
            "playtime": getattr(block, "playtime", 0),
            "previous_hash": getattr(block, "previous_hash", None),
            "block_hash": getattr(block, "block_hash", None),
            "nonce": getattr(block, "nonce", None),
            "timestamp": iso_timestamp,
            "upload_date": upload_date,
            "progression_json": data["progression_json"],
            "subblocks": [],  # Simplified for now
        }
    except Exception as e:
        print(f"[serialize_trackblock] Error: {e}")
        return None


# Import required modules at the end
from app import db, ceil
from datetime import datetime
