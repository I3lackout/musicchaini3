"""
313 Matrix Chronicle — temporal memory of the Live-313 Matrix.

Layer 0: live matrix (LiveResourceCache)
Layer 1: events (enter / leave / rank_change)
Layer 2: pages (full Top-313 snapshots)
Layer 3+: daily / weekly / monthly aggregation (computed on read)

Monthly Matrix score (dominance, not snapshot rank):

    exposure-weighted avg rank  →  lower is better
    stability                 →  1 / (1 + weighted_variance / 313²)
    momentum                  →  negative slope of rank over time (climbing)
    time in top N             →  weighted fraction in top 10 / 50 / 100

    monthly_score =
        0.35 * rank_quality
      + 0.30 * stability
      + 0.20 * momentum_norm
      + 0.15 * top50_exposure

    where rank_quality = 1 - (avg_rank - 1) / 312
"""

from __future__ import annotations

import hashlib
import json
import logging
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Sequence, Tuple

logger = logging.getLogger(__name__)

CHRONICLE_PAGE_INTERVAL_SEC = 3600
CHRONICLE_RANK_EVENT_MIN_DELTA = 5
MATRIX_SIZE = 313

_last_membership_key: Optional[str] = None
_last_page_mono: float = 0.0


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _membership_key(top_entries: Sequence[Dict[str, Any]]) -> str:
    ids = sorted(int(e['track_id']) for e in top_entries)
    return ','.join(str(i) for i in ids)


def _snapshot_hash(top_entries: Sequence[Dict[str, Any]]) -> str:
    payload = [
        {'t': int(e['track_id']), 'r': int(e['rank'])}
        for e in sorted(top_entries, key=lambda x: int(x['rank']))
    ]
    raw = json.dumps(payload, separators=(',', ':'))
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def _should_capture_page(
    top_entries: Sequence[Dict[str, Any]],
    now_mono: float,
    *,
    page_interval_sec: float = CHRONICLE_PAGE_INTERVAL_SEC,
) -> Tuple[bool, str]:
    global _last_membership_key, _last_page_mono

    if not top_entries:
        return False, 'empty'

    mem_key = _membership_key(top_entries)
    if _last_membership_key is None:
        return True, 'genesis'

    if mem_key != _last_membership_key:
        return True, 'membership_change'

    if _last_page_mono <= 0 or (now_mono - _last_page_mono) >= page_interval_sec:
        return True, 'interval'

    return False, 'skip'


def _next_page_number(session) -> int:
    from blockchain_models import MatrixChroniclePage
    from sqlalchemy import func

    current = session.query(func.max(MatrixChroniclePage.page_number)).scalar()
    return int(current or 0) + 1


def _get_or_create_passport(session, track_id: int):
    from blockchain_models import MatrixTrackPassport

    passport = session.get(MatrixTrackPassport, track_id)
    if passport is None:
        passport = MatrixTrackPassport(track_id=track_id)
        session.add(passport)
    return passport


def _diff_reasons(
    current: Dict[str, Any],
    previous: Optional[Dict[str, Any]],
) -> Dict[str, int]:
    if not previous:
        return {}
    reasons: Dict[str, int] = {}
    for key, label in (
        ('listenings', 'listens'),
        ('likes', 'likes'),
        ('boosts', 'boosts'),
        ('listeners', 'listeners'),
    ):
        delta = int(current.get(key) or 0) - int(previous.get(key) or 0)
        if delta:
            reasons[label] = delta
    return reasons


def _emit_event(
    session,
    *,
    event_type: str,
    track_id: int,
    event_at: datetime,
    page_id: Optional[int] = None,
    rank: Optional[int] = None,
    prev_rank: Optional[int] = None,
    payload: Optional[Dict[str, Any]] = None,
) -> None:
    from blockchain_models import MatrixChronicleEvent

    rank_delta = None
    if rank is not None and prev_rank is not None:
        rank_delta = int(prev_rank) - int(rank)

    session.add(MatrixChronicleEvent(
        event_at=event_at,
        event_type=event_type,
        track_id=track_id,
        page_id=page_id,
        rank=rank,
        prev_rank=prev_rank,
        rank_delta=rank_delta,
        payload=payload or {},
    ))


def _update_passport_on_page(
    session,
    track_id: int,
    rank: int,
    captured_at: datetime,
    page_id: int,
    *,
    entered: bool,
    left: bool,
    prev_rank: Optional[int],
) -> None:
    passport = _get_or_create_passport(session, track_id)
    day = captured_at.date()

    if entered:
        passport.entry_count = int(passport.entry_count or 0) + 1
        if passport.first_entered_at is None:
            passport.first_entered_at = captured_at

    if passport.highest_rank is None or rank < passport.highest_rank:
        passport.highest_rank = rank
    if passport.lowest_rank is None or rank > passport.lowest_rank:
        passport.lowest_rank = rank

    if prev_rank is not None and prev_rank != rank:
        climb = int(prev_rank) - int(rank)
        if climb > int(passport.fastest_climb or 0):
            passport.fastest_climb = climb
        drop = int(rank) - int(prev_rank)
        if drop > int(passport.largest_drop or 0):
            passport.largest_drop = drop

    passport.current_rank = rank
    passport.in_matrix = not left
    passport.last_seen_at = captured_at
    passport.last_page_id = page_id

    if passport.in_matrix:
        last_day = passport.last_seen_at.date() if passport.last_seen_at else None
        if last_day != day:
            passport.days_in_matrix = int(passport.days_in_matrix or 0) + 1

        if entered or passport.last_page_id is None:
            passport.current_streak_days = 1
        else:
            passport.current_streak_days = int(passport.current_streak_days or 0) + 1
        if passport.current_streak_days > int(passport.longest_streak_days or 0):
            passport.longest_streak_days = passport.current_streak_days
    else:
        passport.current_rank = None

    if prev_rank is not None:
        if rank < prev_rank:
            passport.current_trend = 'up'
        elif rank > prev_rank:
            passport.current_trend = 'down'
        else:
            passport.current_trend = 'flat'

    _ = day  # reserved for future streak-by-calendar-day logic


def _update_passport_trend_from_history(session, track_id: int) -> None:
    from blockchain_models import MatrixChronicleEntry, MatrixChroniclePage

    rows = (
        session.query(MatrixChronicleEntry.rank, MatrixChroniclePage.captured_at)
        .join(MatrixChroniclePage, MatrixChroniclePage.id == MatrixChronicleEntry.page_id)
        .filter(MatrixChronicleEntry.track_id == track_id)
        .order_by(MatrixChroniclePage.page_number.desc())
        .limit(4)
        .all()
    )
    if len(rows) < 2:
        return
    recent_avg = sum(r[0] for r in rows[:2]) / 2.0
    older_avg = sum(r[0] for r in rows[2:]) / max(1, len(rows[2:]))
    passport = _get_or_create_passport(session, track_id)
    if recent_avg < older_avg - 1:
        passport.current_trend = 'up'
    elif recent_avg > older_avg + 1:
        passport.current_trend = 'down'
    else:
        passport.current_trend = 'flat'


def maybe_record_matrix_chronicle(
    session,
    top_entries: Sequence[Dict[str, Any]],
    *,
    built_at_iso: Optional[str] = None,
    page_interval_sec: float = CHRONICLE_PAGE_INTERVAL_SEC,
) -> Optional[Dict[str, Any]]:
    """
    Record Chronicle page + events when membership changes or interval elapses.
    Safe to call every cache rebuild; no-ops most ticks.
    """
    import time

    global _last_membership_key, _last_page_mono

    if not top_entries:
        return None

    try:
        from blockchain_models import (
            MatrixChronicleEntry,
            MatrixChroniclePage,
        )

        now_mono = time.monotonic()
        should, reason = _should_capture_page(top_entries, now_mono, page_interval_sec=page_interval_sec)
        if not should:
            return None

        captured_at = _utcnow()
        page_number = _next_page_number(session)
        snap_hash = _snapshot_hash(top_entries)

        page = MatrixChroniclePage(
            page_number=page_number,
            captured_at=captured_at,
            built_at_iso=built_at_iso,
            entry_count=len(top_entries),
            snapshot_hash=snap_hash,
        )
        session.add(page)
        session.flush()

        prev_page_id = None
        if page_number > 1:
            prev_page = (
                session.query(MatrixChroniclePage)
                .filter(MatrixChroniclePage.page_number == page_number - 1)
                .first()
            )
            if prev_page:
                prev_page_id = prev_page.id

        prev_by_track: Dict[int, MatrixChronicleEntry] = {}
        if prev_page_id:
            prev_rows = session.query(MatrixChronicleEntry).filter_by(page_id=prev_page_id).all()
            prev_by_track = {int(r.track_id): r for r in prev_rows}

        current_ids = {int(e['track_id']) for e in top_entries}
        prev_ids = set(prev_by_track.keys())

        for entry in top_entries:
            tid = int(entry['track_id'])
            rank = int(entry['rank'])
            row = MatrixChronicleEntry(
                page_id=page.id,
                track_id=tid,
                rank=rank,
                weight_score=float(entry.get('weight_score') or 0),
                thermo_combo_score=float(entry.get('thermo_combo_score') or 0),
                listenings=int(entry.get('listenings') or 0),
                listeners=int(entry.get('listeners') or 0),
                likes=int(entry.get('likes') or 0),
                boosts=int(entry.get('boosts') or 0),
            )
            session.add(row)

            prev_row = prev_by_track.get(tid)
            prev_rank = int(prev_row.rank) if prev_row else None
            entered = tid not in prev_ids
            left = False

            if entered:
                _emit_event(
                    session,
                    event_type='enter',
                    track_id=tid,
                    event_at=captured_at,
                    page_id=page.id,
                    rank=rank,
                    payload={
                        'reason': reason,
                        'reasons': _diff_reasons(entry, prev_row.to_dict() if prev_row else None),
                    },
                )
            elif prev_rank is not None and abs(prev_rank - rank) >= CHRONICLE_RANK_EVENT_MIN_DELTA:
                _emit_event(
                    session,
                    event_type='rank_change',
                    track_id=tid,
                    event_at=captured_at,
                    page_id=page.id,
                    rank=rank,
                    prev_rank=prev_rank,
                    payload={
                        'reasons': _diff_reasons(entry, prev_row.to_dict() if prev_row else None),
                    },
                )

            _update_passport_on_page(
                session, tid, rank, captured_at, page.id,
                entered=entered, left=left, prev_rank=prev_rank,
            )
            _update_passport_trend_from_history(session, tid)

        for tid in prev_ids - current_ids:
            prev_row = prev_by_track[tid]
            _emit_event(
                session,
                event_type='leave',
                track_id=tid,
                event_at=captured_at,
                page_id=page.id,
                prev_rank=int(prev_row.rank),
                rank=MATRIX_SIZE + 1,
                payload={'previous_rank': int(prev_row.rank)},
            )
            passport = _get_or_create_passport(session, tid)
            passport.in_matrix = False
            passport.current_rank = None
            passport.current_streak_days = 0
            passport.last_seen_at = captured_at

        _last_membership_key = _membership_key(top_entries)
        _last_page_mono = now_mono

        return {
            'page_number': page_number,
            'page_id': page.id,
            'captured_at': captured_at.isoformat(),
            'reason': reason,
            'events_written': len(current_ids - prev_ids) + len(prev_ids - current_ids),
        }
    except Exception as exc:
        logger.warning('Matrix Chronicle capture failed: %s', exc)
        session.rollback()
        return None


def get_chronicle_pages(
    session,
    *,
    limit: int = 20,
    offset: int = 0,
) -> List[Dict[str, Any]]:
    from blockchain_models import MatrixChroniclePage

    rows = (
        session.query(MatrixChroniclePage)
        .order_by(MatrixChroniclePage.page_number.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [r.to_dict() for r in rows]


def get_chronicle_page_detail(session, page_number: int) -> Optional[Dict[str, Any]]:
    from blockchain_models import MatrixChronicleEntry, MatrixChroniclePage, Track

    page = session.query(MatrixChroniclePage).filter_by(page_number=page_number).first()
    if not page:
        return None

    entries = (
        session.query(MatrixChronicleEntry)
        .filter_by(page_id=page.id)
        .order_by(MatrixChronicleEntry.rank.asc())
        .all()
    )
    track_ids = [int(e.track_id) for e in entries]
    titles: Dict[int, str] = {}
    if track_ids:
        for t in session.query(Track.id, Track.title).filter(Track.id.in_(track_ids)).all():
            titles[int(t.id)] = (t.title or f'Track #{t.id}').upper()

    return {
        **page.to_dict(),
        'entries': [
            {
                **e.to_dict(),
                'title': titles.get(int(e.track_id), f'TRACK #{e.track_id}'),
            }
            for e in entries
        ],
    }


def get_track_chronicle_history(
    session,
    track_id: int,
    *,
    limit: int = 50,
) -> Dict[str, Any]:
    from blockchain_models import MatrixChronicleEntry, MatrixChroniclePage, MatrixTrackPassport, Track

    passport_row = session.get(MatrixTrackPassport, track_id)
    track = session.get(Track, track_id)
    title = (track.title if track else f'Track #{track_id}').upper()

    rows = (
        session.query(
            MatrixChroniclePage.page_number,
            MatrixChroniclePage.captured_at,
            MatrixChronicleEntry.rank,
        )
        .join(MatrixChronicleEntry, MatrixChronicleEntry.page_id == MatrixChroniclePage.id)
        .filter(MatrixChronicleEntry.track_id == track_id)
        .order_by(MatrixChroniclePage.page_number.desc())
        .limit(limit)
        .all()
    )

    history: List[Dict[str, Any]] = []
    prev_rank: Optional[int] = None
    for page_number, captured_at, rank in reversed(list(rows)):
        delta = None
        if prev_rank is not None:
            delta = int(prev_rank) - int(rank)
        history.append({
            'page_number': int(page_number),
            'captured_at': captured_at.isoformat() if captured_at else None,
            'rank': int(rank),
            'rank_delta': delta,
        })
        prev_rank = int(rank)

    return {
        'track_id': track_id,
        'title': title,
        'passport': passport_row.to_dict() if passport_row else None,
        'history': history,
    }


def get_chronicle_events(
    session,
    *,
    limit: int = 50,
    track_id: Optional[int] = None,
    event_type: Optional[str] = None,
) -> List[Dict[str, Any]]:
    from blockchain_models import MatrixChronicleEvent, Track

    q = session.query(MatrixChronicleEvent).order_by(MatrixChronicleEvent.event_at.desc())
    if track_id:
        q = q.filter(MatrixChronicleEvent.track_id == track_id)
    if event_type:
        q = q.filter(MatrixChronicleEvent.event_type == event_type)
    rows = q.limit(limit).all()

    track_ids = {int(r.track_id) for r in rows}
    titles: Dict[int, str] = {}
    if track_ids:
        for t in session.query(Track.id, Track.title).filter(Track.id.in_(track_ids)).all():
            titles[int(t.id)] = (t.title or f'Track #{t.id}').upper()

    out: List[Dict[str, Any]] = []
    for row in rows:
        d = row.to_dict()
        d['title'] = titles.get(int(row.track_id), f'TRACK #{row.track_id}')
        out.append(d)
    return out


def _weighted_rank_segments(
    session,
    start: datetime,
    end: datetime,
) -> Dict[int, List[Tuple[int, float]]]:
    """track_id -> [(rank, duration_hours), ...] between start and end."""
    from blockchain_models import MatrixChronicleEntry, MatrixChroniclePage

    pages = (
        session.query(MatrixChroniclePage)
        .filter(
            MatrixChroniclePage.captured_at >= start,
            MatrixChroniclePage.captured_at < end,
        )
        .order_by(MatrixChroniclePage.captured_at.asc())
        .all()
    )
    if len(pages) < 1:
        return {}

    segments: Dict[int, List[Tuple[int, float]]] = defaultdict(list)
    for i, page in enumerate(pages):
        if i + 1 < len(pages):
            dt_hours = max(
                1.0 / 60.0,
                (pages[i + 1].captured_at - page.captured_at).total_seconds() / 3600.0,
            )
        else:
            dt_hours = max(1.0, (end - page.captured_at).total_seconds() / 3600.0)

        entries = session.query(MatrixChronicleEntry).filter_by(page_id=page.id).all()
        for entry in entries:
            segments[int(entry.track_id)].append((int(entry.rank), dt_hours))

    return segments


def compute_track_monthly_dynamics(
  segments: List[Tuple[int, float]],
) -> Dict[str, float]:
    """Compute stability / momentum vector for one track in a month."""
    if not segments:
        return {
            'avg_rank': 0.0,
            'variance': 0.0,
            'stability': 0.0,
            'momentum': 0.0,
            'momentum_norm': 0.0,
            'top10_exposure': 0.0,
            'top50_exposure': 0.0,
            'top100_exposure': 0.0,
            'monthly_score': 0.0,
        }

    total_w = sum(w for _, w in segments)
    avg_rank = sum(r * w for r, w in segments) / total_w
    variance = sum(w * (r - avg_rank) ** 2 for r, w in segments) / total_w
    stability = 1.0 / (1.0 + variance / (MATRIX_SIZE ** 2))

    top10 = sum(w for r, w in segments if r <= 10) / total_w
    top50 = sum(w for r, w in segments if r <= 50) / total_w
    top100 = sum(w for r, w in segments if r <= 100) / total_w

    # momentum: rank slope (negative = climbing)
    if len(segments) >= 2:
        t0 = 0.0
        t_vals: List[float] = []
        r_vals: List[float] = []
        for rank, hours in segments:
            t_vals.append(t0)
            r_vals.append(float(rank))
            t0 += hours
        n = len(t_vals)
        t_mean = sum(t_vals) / n
        r_mean = sum(r_vals) / n
        num = sum((t_vals[i] - t_mean) * (r_vals[i] - r_mean) for i in range(n))
        den = sum((t_vals[i] - t_mean) ** 2 for i in range(n)) or 1.0
        slope = num / den
        momentum = -slope
    else:
        momentum = 0.0

    momentum_norm = max(0.0, min(1.0, (momentum + 50.0) / 100.0))
    rank_quality = max(0.0, min(1.0, 1.0 - (avg_rank - 1.0) / (MATRIX_SIZE - 1.0)))

    monthly_score = (
        0.35 * rank_quality
        + 0.30 * stability
        + 0.20 * momentum_norm
        + 0.15 * top50
    )

    return {
        'avg_rank': round(avg_rank, 2),
        'variance': round(variance, 2),
        'stability': round(stability, 4),
        'momentum': round(momentum, 4),
        'momentum_norm': round(momentum_norm, 4),
        'top10_exposure': round(top10, 4),
        'top50_exposure': round(top50, 4),
        'top100_exposure': round(top100, 4),
        'monthly_score': round(monthly_score, 6),
    }


def build_monthly_matrix(
    session,
    year: int,
    month: int,
    *,
    limit: int = MATRIX_SIZE,
) -> Dict[str, Any]:
    """Layer 4 — Monthly Matrix from Chronicle pages in [month start, month end)."""
    from blockchain_models import Track

    start = datetime(year, month, 1)
    if month == 12:
        end = datetime(year + 1, 1, 1)
    else:
        end = datetime(year, month + 1, 1)

    segments_by_track = _weighted_rank_segments(session, start, end)
    if not segments_by_track:
        return {
            'year': year,
            'month': month,
            'label': start.strftime('%B %Y'),
            'formula': 'monthly_score = 0.35*rank_quality + 0.30*stability + 0.20*momentum + 0.15*top50_exposure',
            'tracks': [],
            'drift': {'entered': [], 'exited': [], 're_emerged': []},
        }

    prev_start = datetime(year - 1, 12, 1) if month == 1 else datetime(year, month - 1, 1)
    prev_end = start
    prev_segments = _weighted_rank_segments(session, prev_start, prev_end)
    prev_ids = set(prev_segments.keys())
    curr_ids = set(segments_by_track.keys())

    scored: List[Dict[str, Any]] = []
    for track_id, segs in segments_by_track.items():
        dynamics = compute_track_monthly_dynamics(segs)
        scored.append({
            'track_id': track_id,
            'dynamics': dynamics,
            'monthly_score': dynamics['monthly_score'],
        })

    scored.sort(key=lambda x: (-x['monthly_score'], x['dynamics']['avg_rank']))
    track_ids = [s['track_id'] for s in scored[:limit]]
    titles: Dict[int, str] = {}
    if track_ids:
        for t in session.query(Track.id, Track.title).filter(Track.id.in_(track_ids)).all():
            titles[int(t.id)] = (t.title or f'Track #{t.id}').upper()

    tracks_out: List[Dict[str, Any]] = []
    for rank, item in enumerate(scored[:limit], start=1):
        tid = item['track_id']
        tracks_out.append({
            'rank': rank,
            'track_id': tid,
            'title': titles.get(tid, f'TRACK #{tid}'),
            **item['dynamics'],
        })

    entered = sorted(curr_ids - prev_ids)
    exited = sorted(prev_ids - curr_ids)
    re_emerged = sorted(curr_ids & prev_ids)

    return {
        'year': year,
        'month': month,
        'label': start.strftime('%B %Y'),
        'formula': 'monthly_score = 0.35*rank_quality + 0.30*stability + 0.20*momentum + 0.15*top50_exposure',
        'tracks': tracks_out,
        'drift': {
            'entered': entered,
            'exited': exited,
            're_emerged': re_emerged[:50],
        },
    }


def build_heatmap_data(
    session,
    *,
    days: int = 90,
    max_tracks: int = 313,
) -> Dict[str, Any]:
    """313×days rank heatmap from daily last-page snapshots."""
    from blockchain_models import MatrixChronicleEntry, MatrixChroniclePage, Track

    end = _utcnow()
    start = end - timedelta(days=days)

    pages = (
        session.query(MatrixChroniclePage)
        .filter(MatrixChroniclePage.captured_at >= start)
        .order_by(MatrixChroniclePage.captured_at.asc())
        .all()
    )
    if not pages:
        return {'days': days, 'columns': [], 'rows': []}

    by_day: Dict[str, int] = {}
    for page in pages:
        day_key = page.captured_at.strftime('%Y-%m-%d')
        by_day[day_key] = page.id

    day_keys = sorted(by_day.keys())
    page_ids = [by_day[k] for k in day_keys]

    entries = (
        session.query(MatrixChronicleEntry)
        .filter(MatrixChronicleEntry.page_id.in_(page_ids))
        .all()
    )
    by_page_track: Dict[Tuple[int, int], int] = {}
    track_set: set = set()
    for e in entries:
        by_page_track[(int(e.page_id), int(e.track_id))] = int(e.rank)
        track_set.add(int(e.track_id))

    track_ids = sorted(track_set)[:max_tracks]
    titles: Dict[int, str] = {}
    if track_ids:
        for t in session.query(Track.id, Track.title).filter(Track.id.in_(track_ids)).all():
            titles[int(t.id)] = (t.title or f'Track #{t.id}')[:40]

    rows: List[Dict[str, Any]] = []
    for tid in track_ids:
        ranks: List[Optional[int]] = []
        for pid in page_ids:
            ranks.append(by_page_track.get((pid, tid)))
        rows.append({
            'track_id': tid,
            'title': titles.get(tid, f'#{tid}'),
            'ranks': ranks,
        })

    return {
        'days': days,
        'columns': day_keys,
        'rows': rows,
        'matrix_size': MATRIX_SIZE,
    }


__all__ = [
    'CHRONICLE_PAGE_INTERVAL_SEC',
    'maybe_record_matrix_chronicle',
    'get_chronicle_pages',
    'get_chronicle_page_detail',
    'get_track_chronicle_history',
    'get_chronicle_events',
    'compute_track_monthly_dynamics',
    'build_monthly_matrix',
    'build_heatmap_data',
]
