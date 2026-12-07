"""
Scoreboard Routes
Handles daily scoreboard, in-depth scoreboard, and blockchain scoreboard functionality.
"""

from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from sqlalchemy import func
from datetime import datetime, timedelta, date
import json
import logging

from datetime_utils import today_berlin
from routes.scoreboard.daily_aggregation import bounds_for_calendar_day

# Import database models and utilities
import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '../..'))

# Import from current directory structure
try:
    from blockchain_models import (
        User, Track, UserListening, TInteraction, PInteraction,
        StreamInteraction, UserSession, ShopPurchase, TransactionModel
    )
    from routes.models.models import (
        ClaimHistory, MetricSnapshotSecond, MetricSnapshotMinute,
        MetricSnapshotHour
    )
    # These will be available when the routes are loaded in app.py context
    db = None
    safe_commit = None
except ImportError:
    # Fallback for testing
    User = None
    UserListening = None
    TInteraction = None
    PInteraction = None
    StreamInteraction = None
    UserSession = None
    ShopPurchase = None
    ClaimHistory = None
    MetricSnapshotSecond = None
    MetricSnapshotMinute = None
    MetricSnapshotHour = None
    
    # Create mock decorators for testing
    def login_required(f):
        return f
    
    db = None
    safe_commit = lambda session: None

from extensions import db


def format_playtime(seconds):
    seconds = float(seconds or 0)
    return f"{int(seconds // 3600)}h {int((seconds % 3600) // 60)}m {int(seconds % 60)}s"


if safe_commit is None:
    def safe_commit(session):
        session.commit()

# Create blueprint
scoreboard_bp = Blueprint('scoreboard', __name__)

logger = logging.getLogger(__name__)

# Resource rates for playtime calculations
RESOURCE_RATES = {
    'fuel': 0.00001,    # per second (10x visible)
    'gas': 0.000005,    # per second (10x visible)
    'mccc': 0.000002     # per second (10x visible)
}


@scoreboard_bp.route('/blockchain_scoreboard', methods=['GET', 'POST'])
@login_required
def blockchain_scoreboard():
    """
    Get scoreboard data from specific blockchain blocks or time ranges
    Accepts:
    - GET with query params: start_block_id, end_block_id, start_time, end_time, section
    - POST with JSON body containing the same parameters
    Section options:
    - 'musicchain_stream': Live Session MusicChain-Stream (no SIA chat messages)
    - 'musicchain': MusicChain only (watchtime blocks only)
    - 'stream': Stream only (3 SIA types: love, boost, tip)
    - 'scoreboard': Scoreboard (both watchtime and SIAs, no chat messages)
    """
    try:
        # Parse parameters
        start_block_id = None
        end_block_id = None
        start_time = None
        end_time = None
        section = request.args.get('section', 'scoreboard')  # Default to scoreboard
        
        if request.method == 'POST':
            data = request.get_json() or {}
            start_block_id = data.get('start_block_id')
            end_block_id = data.get('end_block_id')
            start_time_str = data.get('start_time')
            end_time_str = data.get('end_time')
            section = data.get('section', 'scoreboard')
        else:
            start_block_id = request.args.get('start_block_id')
            end_block_id = request.args.get('end_block_id')
            start_time_str = request.args.get('start_time')
            end_time_str = request.args.get('end_time')
            section = request.args.get('section', 'scoreboard')
        
        # Parse time strings if provided
        if start_time_str:
            try:
                start_time = datetime.fromisoformat(start_time_str.replace('Z', '+00:00'))
            except:
                start_time = None
        
        if end_time_str:
            try:
                end_time = datetime.fromisoformat(end_time_str.replace('Z', '+00:00'))
            except:
                end_time = None
        
        # Convert block IDs to integers if provided
        if start_block_id:
            try:
                start_block_id = int(start_block_id)
            except:
                start_block_id = None
        
        if end_block_id:
            try:
                end_block_id = int(end_block_id)
            except:
                end_block_id = None
        
        # Get blockchain data with section filtering
        try:
            from live_session_blockchain_filter import get_blockchain_scoreboard_data_filtered
            blockchain_data = get_blockchain_scoreboard_data_filtered(
                start_block_id=start_block_id,
                end_block_id=end_block_id,
                start_time=start_time,
                end_time=end_time,
                section=section
            )
        except ImportError:
            # Fallback if blockchain filter not available
            blockchain_data = {"error": "Blockchain filter not available"}
        
        # Add metadata
        response_data = {
            "success": True,
            "params": {
                "start_block_id": start_block_id,
                "end_block_id": end_block_id,
                "start_time": start_time.isoformat() if start_time else None,
                "end_time": end_time.isoformat() if end_time else None,
                "section": section
            },
            "scoreboard_data": blockchain_data,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        return jsonify(response_data)
        
    except Exception as e:
        logger.error(f"Error in blockchain_scoreboard: {str(e)}")
        return jsonify({
            "success": False,
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat()
        }), 500


@scoreboard_bp.route('/user_today_scoreboard', methods=['GET'])
@login_required
def get_user_today_scoreboard():
    """
    Get today's scoreboard data for the current user
    Returns playtime commitments and resource earnings for today
    """
    try:
        # Berlin calendar day bounds (stored timestamps are naive UTC)
        today = today_berlin()
        today_start, today_end = bounds_for_calendar_day(today)
        
        from routes.helpers.stats_helpers import count_listening_commits

        total_commitments = count_listening_commits(
            today_start, today_end, user_id=current_user.id
        )

        # Committed listen summaries are the source of truth for today's playtime.
        summary_rows = (
            db.session.query(
                TransactionModel.track_id,
                TransactionModel.data,
                TransactionModel.timestamp,
            )
            .filter(TransactionModel.tx_type == "listen_summary")
            .filter(TransactionModel.user_id == current_user.id)
            .filter(TransactionModel.timestamp >= today_start)
            .filter(TransactionModel.timestamp < today_end)
            .order_by(TransactionModel.timestamp.asc())
            .all()
        )

        today_listenings = []
        total_playtime = 0.0
        for track_id, payload, listened_at in summary_rows:
            try:
                data = json.loads(payload) if isinstance(payload, str) else (payload or {})
            except (TypeError, ValueError):
                data = {}
            seconds = float(
                data.get("delta_playtime")
                or data.get("playtime_seconds")
                or 0
            )
            total_playtime += seconds
            today_listenings.append({
                "track_id": track_id,
                "playtime": seconds,
                "listened_at": listened_at,
            })

        # Before the first mint, surface pending playtime from the listener row.
        if not summary_rows:
            pending_rows = (
                db.session.query(UserListening)
                .filter(UserListening.user_id == current_user.id)
                .filter(UserListening.last_listen_at >= today_start)
                .filter(UserListening.last_listen_at < today_end)
                .all()
            )
            for ul in pending_rows:
                seconds = float(ul.paused_pending_playtime or 0)
                if seconds <= 0:
                    continue
                total_playtime += seconds
                today_listenings.append({
                    "track_id": ul.track_id,
                    "playtime": seconds,
                    "listened_at": ul.last_listen_at,
                })

        # Calculate resource earnings based on playtime
        fuel_earned = total_playtime * RESOURCE_RATES['fuel']
        gas_earned = total_playtime * RESOURCE_RATES['gas']
        mccc_earned = total_playtime * RESOURCE_RATES['mccc']

        # Get detailed breakdown
        track_ids = {row["track_id"] for row in today_listenings if row.get("track_id")}
        tracks_by_id = {}
        if track_ids:
            tracks_by_id = {
                track.id: track
                for track in db.session.query(Track).filter(Track.id.in_(track_ids)).all()
            }

        listening_details = []
        for row in today_listenings:
            track = tracks_by_id.get(row["track_id"])
            seconds = float(row["playtime"] or 0)
            listening_details.append({
                "track_id": row["track_id"],
                "track_title": track.title if track else f"Track {row['track_id']}",
                "playtime": seconds,
                "listened_at": (
                    row["listened_at"].isoformat() if row["listened_at"] else None
                ),
                "fuel_earned": seconds * RESOURCE_RATES["fuel"],
                "gas_earned": seconds * RESOURCE_RATES["gas"],
                "mccc_earned": seconds * RESOURCE_RATES["mccc"],
            })
        
        # Get today's cash claims
        today_cash_claims = (
            db.session.query(ClaimHistory)
            .filter(ClaimHistory.user_id == current_user.id)
            .filter(ClaimHistory.claimed_at >= today_start)
            .all()
        )
        
        # Calculate cash claim totals by claim type
        def _claim_total(claims, kind):
            return sum((c.amount or 0) for c in claims if (c.type or '').lower() == kind)
        
        total_fuel_claims = _claim_total(today_cash_claims, 'fuel')
        total_gas_claims = _claim_total(today_cash_claims, 'gas')
        total_mccc_claims = _claim_total(today_cash_claims, 'mccc')
        
        # Get 3-day period claims
        three_days_ago = today_start - timedelta(days=3)
        three_day_cash_claims = (
            db.session.query(ClaimHistory)
            .filter(ClaimHistory.user_id == current_user.id)
            .filter(ClaimHistory.claimed_at >= three_days_ago)
            .all()
        )
        
        # Calculate 3-day claim totals
        total_fuel_3day = _claim_total(three_day_cash_claims, 'fuel')
        total_gas_3day = _claim_total(three_day_cash_claims, 'gas')
        total_mccc_3day = _claim_total(three_day_cash_claims, 'mccc')
        
        # Get today's TIA/PIA interactions from their canonical tables
        today_tia = (
            db.session.query(TInteraction)
            .filter(TInteraction.user_id == current_user.id)
            .filter(TInteraction.timestamp >= today_start)
            .all()
        )
        today_pia = (
            db.session.query(PInteraction)
            .filter(PInteraction.user_id == current_user.id)
            .filter(PInteraction.timestamp >= today_start)
            .all()
        )
        tia_count = len(today_tia)
        pia_count = len(today_pia)
        
        # Get today's SIA/AIA stream interactions
        today_sia_aia = (
            db.session.query(StreamInteraction)
            .filter(StreamInteraction.user_id == current_user.id)
            .filter(StreamInteraction.timestamp >= today_start)
            .all()
        )
        sia_count = len(today_sia_aia)
        aia_count = 0
        live_sia_count = sum(
            1 for si in today_sia_aia
            if (si.action or '').lower() in ('view', 'end_broadcast')
        )
        advertising_aia_count = 0
        
        # Get today's streaming data from user_sessions
        today_streaming = (
            db.session.query(UserSession)
            .filter(UserSession.user_id == current_user.id)
            .filter(UserSession.created_at >= today_start)
            .all()
        )
        total_streaming_time = 0
        for ss in today_streaming:
            if ss.created_at and ss.last_active:
                total_streaming_time += max(
                    0, (ss.last_active - ss.created_at).total_seconds()
                )
        streaming_sessions_count = len(today_streaming)
        
        # Get today's shop transactions
        today_shop = (
            db.session.query(ShopPurchase)
            .filter(ShopPurchase.user_id == current_user.id)
            .filter(ShopPurchase.timestamp >= today_start)
            .all()
        )
        shop_spent = sum(st.price or 0 for st in today_shop)
        shop_transactions_count = len(today_shop)
        
        scoreboard_data = {
            'date': today.isoformat(),
            'total_playtime_seconds': total_playtime,
            'total_playtime_formatted': format_playtime(total_playtime),
            'total_commitments': total_commitments,
            'resource_rates': RESOURCE_RATES,
            'resources_earned': {
                'fuel': round(fuel_earned + total_fuel_claims, 6),
                'gas': round(gas_earned + total_gas_claims, 6),
                'mccc': round(mccc_earned + total_mccc_claims, 6),
                'total': round(fuel_earned + gas_earned + mccc_earned + total_fuel_claims + total_gas_claims + total_mccc_claims, 6)
            },
            'listening_breakdown': listening_details,
            'summary': {
                'average_playtime_per_commit': total_playtime / total_commitments if total_commitments > 0 else 0,
                'unique_tracks_listened': len({row["track_id"] for row in today_listenings if row.get("track_id")}),
                'commit_frequency': 'high' if total_commitments >= 10 else 'medium' if total_commitments >= 5 else 'low'
            },
            'cash_claims': {
                'daily': {
                    'total_fuel_claims': round(total_fuel_claims, 6),
                    'total_gas_claims': round(total_gas_claims, 6),
                    'total_mccc_claims': round(total_mccc_claims, 6),
                    'total_cash_claims': round(total_fuel_claims + total_gas_claims + total_mccc_claims, 6),
                    'claim_count': len(today_cash_claims)
                },
                'three_day': {
                    'total_fuel_claims': round(total_fuel_3day, 6),
                    'total_gas_claims': round(total_gas_3day, 6),
                    'total_mccc_claims': round(total_mccc_3day, 6),
                    'total_cash_claims': round(total_fuel_3day + total_gas_3day + total_mccc_3day, 6),
                    'claim_count': len(three_day_cash_claims)
                }
            },
            'interactions': {
                'tia_count': tia_count,
                'pia_count': pia_count,
                'sia_count': sia_count,
                'aia_count': aia_count,
                'live_session_sia_count': live_sia_count,
                'advertising_aia_count': advertising_aia_count,
                'total_interactions': tia_count + pia_count + sia_count + aia_count + live_sia_count + advertising_aia_count
            },
            'streaming': {
                'total_streaming_time': total_streaming_time,
                'streaming_sessions_count': streaming_sessions_count,
                'average_session_duration': total_streaming_time / streaming_sessions_count if streaming_sessions_count > 0 else 0
            },
            'shop': {
                'total_spent': round(shop_spent, 6),
                'transaction_count': shop_transactions_count
            }
        }
        
        return jsonify(scoreboard_data)
        
    except Exception as e:
        logger.exception("Error fetching today's scoreboard")
        return jsonify({'error': 'Failed to fetch scoreboard data'}), 500


@scoreboard_bp.route('/live_metrics_current_hour', methods=['GET'])
@login_required
def get_live_metrics_current_hour():
    """
    Get live metrics for the current hour (aggregated from real-time data)
    Returns per-minute, per-hour, per-day stats including last minute, last hour, last day
    """
    try:
        now = datetime.now(timezone.utc)
        current_hour = now.replace(minute=0, second=0, microsecond=0)
        current_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
        
        logger.info(f"[LIVE_METRICS] Fetching current hour metrics for user {current_user.id} at {now.isoformat()}")
        
        # Get current minute stats (latest second-level snapshot)
        current_minute_snapshot = db.session.query(MetricSnapshotSecond)\
            .filter(MetricSnapshotSecond.user_id == current_user.id)\
            .order_by(MetricSnapshotSecond.timestamp.desc())\
            .first()
        
        # Get last minute stats (previous minute)
        last_minute_time = (now - timedelta(minutes=1)).replace(second=0, microsecond=0)
        last_minute_snapshot = db.session.query(MetricSnapshotMinute)\
            .filter(MetricSnapshotMinute.user_id == current_user.id)\
            .filter(MetricSnapshotMinute.timestamp == last_minute_time)\
            .first()
        
        # Get current hour stats (aggregated from minutes)
        current_hour_snapshot = db.session.query(MetricSnapshotHour)\
            .filter(MetricSnapshotHour.user_id == current_user.id)\
            .filter(MetricSnapshotHour.timestamp == current_hour)\
            .first()
        
        # Get current day stats (aggregated from hours)
        current_day_snapshot = db.session.query(MetricSnapshotHour)\
            .filter(MetricSnapshotHour.user_id == current_user.id)\
            .filter(MetricSnapshotHour.timestamp >= current_day)\
            .all()
        
        # Aggregate day stats
        day_fuel = sum(snapshot.fuel or 0 for snapshot in current_day_snapshot)
        day_gas = sum(snapshot.gas or 0 for snapshot in current_day_snapshot)
        day_mccc = sum(snapshot.mccc or 0 for snapshot in current_day_snapshot)
        day_interactions = sum(snapshot.interactions or 0 for snapshot in current_day_snapshot)
        
        metrics_data = {
            'timestamp': now.isoformat(),
            'current_minute': {
                'timestamp': current_minute_snapshot.timestamp.isoformat() if current_minute_snapshot else None,
                'fuel': current_minute_snapshot.fuel or 0 if current_minute_snapshot else 0,
                'gas': current_minute_snapshot.gas or 0 if current_minute_snapshot else 0,
                'mccc': current_minute_snapshot.mccc or 0 if current_minute_snapshot else 0,
                'interactions': current_minute_snapshot.interactions or 0 if current_minute_snapshot else 0
            },
            'last_minute': {
                'timestamp': last_minute_snapshot.timestamp.isoformat() if last_minute_snapshot else None,
                'fuel': last_minute_snapshot.fuel or 0 if last_minute_snapshot else 0,
                'gas': last_minute_snapshot.gas or 0 if last_minute_snapshot else 0,
                'mccc': last_minute_snapshot.mccc or 0 if last_minute_snapshot else 0,
                'interactions': last_minute_snapshot.interactions or 0 if last_minute_snapshot else 0
            },
            'current_hour': {
                'timestamp': current_hour_snapshot.timestamp.isoformat() if current_hour_snapshot else None,
                'fuel': current_hour_snapshot.fuel or 0 if current_hour_snapshot else 0,
                'gas': current_hour_snapshot.gas or 0 if current_hour_snapshot else 0,
                'mccc': current_hour_snapshot.mccc or 0 if current_hour_snapshot else 0,
                'interactions': current_hour_snapshot.interactions or 0 if current_hour_snapshot else 0
            },
            'current_day': {
                'fuel': day_fuel,
                'gas': day_gas,
                'mccc': day_mccc,
                'interactions': day_interactions,
                'total_hours': len(current_day_snapshot)
            }
        }
        
        return jsonify(metrics_data)
        
    except Exception as e:
        logger.error(f"Error fetching live metrics: {str(e)}")
        return jsonify({'error': 'Failed to fetch live metrics'}), 500


@scoreboard_bp.route('/in_depth_scoreboard', methods=['GET'])
@login_required
def get_in_depth_scoreboard():
    """
    Get comprehensive in-depth scoreboard data with detailed analytics
    Includes historical trends, comparisons, and advanced metrics
    """
    try:
        # Get time range parameters
        days_back = request.args.get('days_back', 7, type=int)
        include_comparisons = request.args.get('include_comparisons', 'true').lower() == 'true'
        
        # Calculate date ranges (Europe/Berlin calendar days)
        today = today_berlin()
        period_start_day = today - timedelta(days=days_back)
        period_start, _ = bounds_for_calendar_day(period_start_day)
        
        # Get historical data for trend analysis
        historical_data = []
        for i in range(days_back):
            day = today - timedelta(days=i)
            day_start, day_end = bounds_for_calendar_day(day)
            
            # Get day's listening data
            day_listenings = (
                db.session.query(UserListening)
                .filter(UserListening.user_id == current_user.id)
                .filter(UserListening.listened_at >= day_start)
                .filter(UserListening.listened_at < day_end)
                .all()
            )
            
            day_playtime = sum(ul.playtime or 0 for ul in day_listenings)
            day_commitments = len(day_listenings)
            
            # Get day's interactions
            day_interactions = (
                db.session.query(TInteraction)
                .filter(TInteraction.user_id == current_user.id)
                .filter(TInteraction.timestamp >= day_start)
                .filter(TInteraction.timestamp < day_end)
                .all()
            )
            
            # Calculate day's resource earnings
            day_fuel = day_playtime * RESOURCE_RATES['fuel']
            day_gas = day_playtime * RESOURCE_RATES['gas']
            day_mccc = day_playtime * RESOURCE_RATES['mccc']
            
            historical_data.append({
                'date': day_start.date().isoformat(),
                'playtime_seconds': day_playtime,
                'commitments': day_commitments,
                'interactions': len(day_interactions),
                'resources_earned': {
                    'fuel': round(day_fuel, 6),
                    'gas': round(day_gas, 6),
                    'mccc': round(day_mccc, 6),
                    'total': round(day_fuel + day_gas + day_mccc, 6)
                }
            })
        
        # Calculate trends and averages
        if historical_data:
            avg_playtime = sum(d['playtime_seconds'] for d in historical_data) / len(historical_data)
            avg_commitments = sum(d['commitments'] for d in historical_data) / len(historical_data)
            avg_interactions = sum(d['interactions'] for d in historical_data) / len(historical_data)
            
            # Calculate trend (comparing last 3 days to previous 3 days)
            recent_avg = sum(d['resources_earned']['total'] for d in historical_data[:3]) / 3
            previous_avg = sum(d['resources_earned']['total'] for d in historical_data[3:6]) / 3 if len(historical_data) > 6 else recent_avg
            trend = 'increasing' if recent_avg > previous_avg else 'decreasing' if recent_avg < previous_avg else 'stable'
        else:
            avg_playtime = avg_commitments = avg_interactions = 0
            trend = 'no_data'
        
        # Get user ranking information (if available)
        user_ranking = {
            'playtime_rank': None,
            'interaction_rank': None,
            'resource_rank': None,
            'total_users': User.query.count()
        }
        
        # Get performance metrics
        performance_metrics = {
            'consistency_score': min(100, (len([d for d in historical_data if d['commitments'] > 0]) / max(1, len(historical_data))) * 100),
            'engagement_rate': avg_interactions / max(1, avg_commitments) if avg_commitments > 0 else 0,
            'productivity_score': min(100, (avg_playtime / 3600) * 10)  # Hours * 10, max 100
        }
        
        # Get comparison data if requested
        comparison_data = None
        if include_comparisons:
            # Get top performers for comparison
            top_performers = db.session.query(
                User.username,
                func.sum(UserListening.playtime).label('total_playtime'),
                func.count(UserListening.id).label('total_commitments')
            ).join(UserListening).filter(
                UserListening.listened_at >= period_start
            ).group_by(User.id, User.username).order_by(
                func.sum(UserListening.playtime).desc()
            ).limit(10).all()
            
            comparison_data = {
                'top_performers': [
                    {
                        'username': perf.username,
                        'total_playtime': perf.total_playtime or 0,
                        'total_commitments': perf.total_commitments or 0
                    }
                    for perf in top_performers
                ],
                'user_position': next((i for i, perf in enumerate(top_performers) if perf.username == current_user.username), None)
            }
        
        in_depth_data = {
            'period': {
                'start_date': period_start_day.isoformat(),
                'end_date': today.isoformat(),
                'days_analyzed': days_back
            },
            'historical_data': historical_data,
            'averages': {
                'daily_playtime': avg_playtime,
                'daily_commitments': avg_commitments,
                'daily_interactions': avg_interactions
            },
            'trends': {
                'resource_trend': trend,
                'performance_trend': 'improving' if len(historical_data) > 1 and historical_data[0]['resources_earned']['total'] > historical_data[-1]['resources_earned']['total'] else 'stable'
            },
            'performance_metrics': performance_metrics,
            'user_ranking': user_ranking,
            'comparison_data': comparison_data,
            'insights': {
                'most_active_day': max(historical_data, key=lambda x: x['playtime_seconds'])['date'] if historical_data else None,
                'least_active_day': min(historical_data, key=lambda x: x['playtime_seconds'])['date'] if historical_data else None,
                'peak_performance_day': max(historical_data, key=lambda x: x['resources_earned']['total'])['date'] if historical_data else None
            }
        }
        
        return jsonify(in_depth_data)
        
    except Exception as e:
        logger.error(f"Error fetching in-depth scoreboard: {str(e)}")
        return jsonify({'error': 'Failed to fetch in-depth scoreboard data'}), 500


def register_scoreboard_routes(app):
    """Register scoreboard routes with the Flask app."""
    if scoreboard_bp.name in app.blueprints:
        return
    app.register_blueprint(scoreboard_bp, url_prefix='/scoreboard')
