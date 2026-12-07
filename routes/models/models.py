"""ORM model fragments for metrics and auxiliary tables."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from extensions import db


class EnhancedJSONEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, datetime):
            return obj.isoformat()
        return super().default(obj)

class ClaimHistory(db.Model):
    __table_args__ = {'extend_existing': True}  # ✅ allow re-definition
    id = db.Column(db.BigInteger, primary_key=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    track_id = db.Column(db.BigInteger, db.ForeignKey('track.id'), nullable=True)  # optional
    type = db.Column(db.String(20))  # e.g., "track_passive", "profile_bonus"
    amount = db.Column(db.Float)
    claimed_at = db.Column(db.DateTime, default=datetime.now(timezone.utc))

class ITCConversion(db.Model):
    __table_args__ = {'extend_existing': True}  # ✅ allow re-definition
    id = db.Column(db.BigInteger, primary_key=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
    mccc_spent = db.Column(db.Float)
    itc_earned = db.Column(db.Float)
    converted_at = db.Column(db.DateTime, default=datetime.now(timezone.utc))

# Additional imports for metrics functionality

class LogEntry(db.Model):
    __tablename__ = 'log_entry'
    __table_args__ = {'extend_existing': True}  # ✅ allow re-definition

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    user_id = db.Column(db.BigInteger)
    level = db.Column(db.String(20), nullable=False)
    message = db.Column(db.Text, nullable=False)
    source = db.Column(db.String(50), nullable=False, default='server')
    anchor = db.Column(db.String(100), nullable=True)
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=True)  # Add missing user_id field


# ==============================================================
# 📊 Live Metricz - Real-time Tracking Models
# ==============================================================

class MetricSnapshotSecond(db.Model):
    __tablename__ = 'metric_snapshot_second'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    timestamp = db.Column(db.DateTime, default=datetime.now(timezone.utc), nullable=False, index=True)
    
    # Global Listeners
    active_listeners = db.Column(db.Integer, default=0)
    current_sessions = db.Column(db.Integer, default=0)
    active_tracks = db.Column(db.Integer, default=0)
    global_mccc_per_min = db.Column(db.Numeric(20, 10), default=0)
    
    # User Resources (current user specific)
    user_mccc_flow = db.Column(db.Numeric(20, 10), default=0)
    user_fuel_flow = db.Column(db.Numeric(20, 10), default=0)
    user_gas_flow = db.Column(db.Numeric(20, 10), default=0)
    user_net_resources = db.Column(db.Numeric(20, 10), default=0)
    
    # Listenings (current user specific)
    your_current_listeners = db.Column(db.Integer, default=0)
    your_mccc_per_min = db.Column(db.Numeric(20, 10), default=0)
    your_gas_per_min = db.Column(db.Numeric(20, 10), default=0)
    your_fuel_per_min = db.Column(db.Numeric(20, 10), default=0)
    
    # TIAS
    live_interactions_per_min = db.Column(db.Integer, default=0)
    live_likes_per_min = db.Column(db.Integer, default=0)
    live_boosts_per_min = db.Column(db.Integer, default=0)
    live_follows_per_min = db.Column(db.Integer, default=0)
    live_downloads_per_min = db.Column(db.Integer, default=0)
    live_comments_per_min = db.Column(db.Integer, default=0)
    
    # PIAS
    playlist_likes_per_min = db.Column(db.Integer, default=0)
    playlist_follows_per_min = db.Column(db.Integer, default=0)
    playlist_favourites_per_min = db.Column(db.Integer, default=0)
    playlist_boosts_per_min = db.Column(db.Integer, default=0)
    
    # SIAS
    system_interactions_per_min = db.Column(db.Integer, default=0)
    blockchain_writes_per_min = db.Column(db.Integer, default=0)
    resource_updates_per_min = db.Column(db.Integer, default=0)
    
    # System Calls
    api_calls_per_min = db.Column(db.Integer, default=0)
    db_queries_per_min = db.Column(db.Integer, default=0)
    blockchain_writes_sys_per_min = db.Column(db.Integer, default=0)
    resource_updates_sys_per_min = db.Column(db.Integer, default=0)
    
    # Ads & AIAS
    ad_clicks_per_min = db.Column(db.Integer, default=0)
    ad_impressions_per_min = db.Column(db.Integer, default=0)
    ad_revenue_per_min = db.Column(db.Numeric(20, 10), default=0)
    blockchain_fuel_per_min = db.Column(db.Numeric(20, 10), default=0)
    blockchain_gas_per_min = db.Column(db.Numeric(20, 10), default=0)
    blockchain_interactions_per_min = db.Column(db.Integer, default=0)
    blockchain_mccc_per_min = db.Column(db.Numeric(20, 10), default=0)
    
    # Blockchain validation fields
    blockchain_validated = db.Column(db.Boolean, default=False)
    validation_timestamp = db.Column(db.DateTime, nullable=True)
    
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=True, index=True)


class MetricSnapshotMinute(db.Model):
    __tablename__ = 'metric_snapshot_minute'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    timestamp = db.Column(db.DateTime, default=datetime.now(timezone.utc), nullable=False, index=True)
    user_id = db.Column(db.BigInteger)
    
    # Global Listeners
    active_listeners = db.Column(db.Integer, default=0)
    current_sessions = db.Column(db.Integer, default=0)
    active_tracks = db.Column(db.Integer, default=0)
    global_mccc_per_min = db.Column(db.Numeric(20, 10), default=0)
    
    # User Resources (current user specific)
    user_mccc_flow = db.Column(db.Numeric(20, 10), default=0)
    user_fuel_flow = db.Column(db.Numeric(20, 10), default=0)
    user_gas_flow = db.Column(db.Numeric(20, 10), default=0)
    user_net_resources = db.Column(db.Numeric(20, 10), default=0)
    
    # Listenings (current user specific)
    your_current_listeners = db.Column(db.Integer, default=0)
    your_mccc_per_min = db.Column(db.Numeric(20, 10), default=0)
    your_gas_per_min = db.Column(db.Numeric(20, 10), default=0)
    your_fuel_per_min = db.Column(db.Numeric(20, 10), default=0)
    
    # TIAS
    live_interactions_per_min = db.Column(db.Integer, default=0)
    live_likes_per_min = db.Column(db.Integer, default=0)
    live_boosts_per_min = db.Column(db.Integer, default=0)
    live_follows_per_min = db.Column(db.Integer, default=0)
    live_downloads_per_min = db.Column(db.Integer, default=0)
    live_comments_per_min = db.Column(db.Integer, default=0)
    
    # PIAS
    playlist_likes_per_min = db.Column(db.Integer, default=0)
    playlist_follows_per_min = db.Column(db.Integer, default=0)
    playlist_favourites_per_min = db.Column(db.Integer, default=0)
    playlist_boosts_per_min = db.Column(db.Integer, default=0)
    
    # SIAS
    system_interactions_per_min = db.Column(db.Integer, default=0)
    blockchain_writes_per_min = db.Column(db.Integer, default=0)
    resource_updates_per_min = db.Column(db.Integer, default=0)
    
    # System Calls
    api_calls_per_min = db.Column(db.Integer, default=0)
    db_queries_per_min = db.Column(db.Integer, default=0)
    blockchain_writes_sys_per_min = db.Column(db.Integer, default=0)
    resource_updates_sys_per_min = db.Column(db.Integer, default=0)
    
    # Ads & AIAS
    ad_clicks_per_min = db.Column(db.Integer, default=0)
    ad_impressions_per_min = db.Column(db.Integer, default=0)
    ad_revenue_per_min = db.Column(db.Numeric(20, 10), default=0)
    blockchain_fuel_per_min = db.Column(db.Numeric(20, 10), default=0)
    blockchain_gas_per_min = db.Column(db.Numeric(20, 10), default=0)
    blockchain_interactions_per_min = db.Column(db.Integer, default=0)
    blockchain_mccc_per_min = db.Column(db.Numeric(20, 10), default=0)
    ad_impressions_per_min = db.Column(db.Integer, default=0)
    ad_impressions_per_min = db.Column(db.Integer, default=0)
    ad_clicks_per_min = db.Column(db.Integer, default=0)
    ad_revenue_per_min = db.Column(db.Numeric(20, 10), default=0)
    
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=True, index=True)


class MetricSnapshotHour(db.Model):
    __tablename__ = 'metric_snapshot_hour'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    timestamp = db.Column(db.DateTime, default=datetime.now(timezone.utc), nullable=False, index=True)
    user_id = db.Column(db.BigInteger)
    
    # Global Listeners
    active_listeners = db.Column(db.Integer, default=0)
    current_sessions = db.Column(db.Integer, default=0)
    active_tracks = db.Column(db.Integer, default=0)
    global_mccc_per_hour = db.Column(db.Numeric(20, 10), default=0)
    
    # User Resources (current user specific)
    user_mccc_flow = db.Column(db.Numeric(20, 10), default=0)
    user_fuel_flow = db.Column(db.Numeric(20, 10), default=0)
    user_gas_flow = db.Column(db.Numeric(20, 10), default=0)
    user_net_resources = db.Column(db.Numeric(20, 10), default=0)
    
    # Listenings (current user specific)
    your_current_listeners = db.Column(db.Integer, default=0)
    your_mccc_per_hour = db.Column(db.Numeric(20, 10), default=0)
    your_gas_per_hour = db.Column(db.Numeric(20, 10), default=0)
    your_fuel_per_hour = db.Column(db.Numeric(20, 10), default=0)
    
    # TIAS
    live_interactions_per_min = db.Column(db.Integer, default=0)
    live_likes_per_hour = db.Column(db.Integer, default=0)
    live_boosts_per_hour = db.Column(db.Integer, default=0)
    live_follows_per_hour = db.Column(db.Integer, default=0)
    live_downloads_per_hour = db.Column(db.Integer, default=0)
    live_comments_per_hour = db.Column(db.Integer, default=0)
    
    # PIAS
    playlist_likes_per_hour = db.Column(db.Integer, default=0)
    playlist_follows_per_hour = db.Column(db.Integer, default=0)
    playlist_favourites_per_hour = db.Column(db.Integer, default=0)
    playlist_boosts_per_hour = db.Column(db.Integer, default=0)
    
    # SIAS
    system_interactions_per_hour = db.Column(db.Integer, default=0)
    blockchain_writes_per_hour = db.Column(db.Integer, default=0)
    resource_updates_per_hour = db.Column(db.Integer, default=0)
    
    # System Calls
    api_calls_per_hour = db.Column(db.Integer, default=0)
    db_queries_per_hour = db.Column(db.Integer, default=0)
    blockchain_writes_sys_per_hour = db.Column(db.Integer, default=0)
    resource_updates_sys_per_hour = db.Column(db.Integer, default=0)
    
    # Ads & AIAS
    ad_clicks_per_min = db.Column(db.Integer, default=0)
    ad_impressions_per_min = db.Column(db.Integer, default=0)
    ad_revenue_per_min = db.Column(db.Numeric(20, 10), default=0)
    blockchain_fuel_per_min = db.Column(db.Numeric(20, 10), default=0)
    blockchain_gas_per_min = db.Column(db.Numeric(20, 10), default=0)
    blockchain_interactions_per_min = db.Column(db.Integer, default=0)
    blockchain_mccc_per_min = db.Column(db.Numeric(20, 10), default=0)
    ad_impressions_per_min = db.Column(db.Integer, default=0)
    ad_impressions_per_hour = db.Column(db.Integer, default=0)
    ad_clicks_per_hour = db.Column(db.Integer, default=0)
    ad_revenue_per_hour = db.Column(db.Numeric(20, 10), default=0)
    
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=True, index=True)


class MetricSnapshotDay(db.Model):
    __tablename__ = 'metric_snapshot_day'
    __table_args__ = {'extend_existing': True}
    
    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    timestamp = db.Column(db.DateTime, default=datetime.now(timezone.utc), nullable=False, index=True)
    user_id = db.Column(db.BigInteger)
    
    # Global Listeners
    active_listeners = db.Column(db.Integer, default=0)
    current_sessions = db.Column(db.Integer, default=0)
    active_tracks = db.Column(db.Integer, default=0)
    global_mccc_per_day = db.Column(db.Numeric(20, 10), default=0)
    
    # User Resources (current user specific)
    user_mccc_flow = db.Column(db.Numeric(20, 10), default=0)
    user_fuel_flow = db.Column(db.Numeric(20, 10), default=0)
    user_gas_flow = db.Column(db.Numeric(20, 10), default=0)
    user_net_resources = db.Column(db.Numeric(20, 10), default=0)
    
    # Listenings (current user specific)
    your_current_listeners = db.Column(db.Integer, default=0)
    your_mccc_per_day = db.Column(db.Numeric(20, 10), default=0)
    your_gas_per_day = db.Column(db.Numeric(20, 10), default=0)
    your_fuel_per_day = db.Column(db.Numeric(20, 10), default=0)
    
    # TIAS
    live_interactions_per_min = db.Column(db.Integer, default=0)
    live_likes_per_day = db.Column(db.Integer, default=0)
    live_boosts_per_day = db.Column(db.Integer, default=0)
    live_follows_per_day = db.Column(db.Integer, default=0)
    live_downloads_per_day = db.Column(db.Integer, default=0)
    live_comments_per_day = db.Column(db.Integer, default=0)
    
    # PIAS
    playlist_likes_per_day = db.Column(db.Integer, default=0)
    playlist_follows_per_day = db.Column(db.Integer, default=0)
    playlist_favourites_per_day = db.Column(db.Integer, default=0)
    playlist_boosts_per_day = db.Column(db.Integer, default=0)
    
    # SIAS
    system_interactions_per_day = db.Column(db.Integer, default=0)
    blockchain_writes_per_day = db.Column(db.Integer, default=0)
    resource_updates_per_day = db.Column(db.Integer, default=0)
    
    # System Calls
    api_calls_per_day = db.Column(db.Integer, default=0)
    db_queries_per_day = db.Column(db.Integer, default=0)
    blockchain_writes_sys_per_day = db.Column(db.Integer, default=0)
    resource_updates_sys_per_day = db.Column(db.Integer, default=0)
    
    # Ads & AIAS
    ad_clicks_per_min = db.Column(db.Integer, default=0)
    ad_impressions_per_min = db.Column(db.Integer, default=0)
    ad_revenue_per_min = db.Column(db.Numeric(20, 10), default=0)
    blockchain_fuel_per_min = db.Column(db.Numeric(20, 10), default=0)
    blockchain_gas_per_min = db.Column(db.Numeric(20, 10), default=0)
    blockchain_interactions_per_min = db.Column(db.Integer, default=0)
    blockchain_mccc_per_min = db.Column(db.Numeric(20, 10), default=0)
    ad_impressions_per_min = db.Column(db.Integer, default=0)
    ad_impressions_per_day = db.Column(db.Integer, default=0)
    ad_clicks_per_day = db.Column(db.Integer, default=0)
    ad_revenue_per_day = db.Column(db.Numeric(20, 10), default=0)
    
    user_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=True, index=True)