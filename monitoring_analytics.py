#!/usr/bin/env python3
"""
MusicChain Monitoring and Analytics Automation
Real-time monitoring, analytics collection, and reporting for live sessions
"""

import json
import time
import sqlite3
import threading
import websocket
import requests
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable
from dataclasses import dataclass, asdict
from pathlib import Path
import matplotlib.pyplot as plt
import pandas as pd
from collections import defaultdict
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class SessionMetrics:
    session_id: int
    timestamp: datetime
    viewers_count: int
    active_chatters: int
    tips_total: float
    tips_count: int
    gifts_total: float
    gifts_count: int
    track_plays: int
    stream_bitrate: int
    stream_fps: float
    dropped_frames: int
    bandwidth_usage: float
    
@dataclass
class AlertConfig:
    name: str
    condition: str
    threshold: float
    enabled: bool
    notification_channels: List[str]
    cooldown_minutes: int = 5

class RealTimeMonitor:
    """Real-time monitoring of live sessions"""
    
    def __init__(self, api_client, db_path: str = "./monitoring.db"):
        self.api = api_client
        self.db_path = db_path
        self.active_sessions = {}
        self.metrics_history = defaultdict(list)
        self.alerts = []
        self.monitoring = False
        self.monitor_thread = None
        self.alert_cooldowns = {}
        
        # Initialize database
        self._init_database()
    
    def _init_database(self):
        """Initialize monitoring database"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Create metrics table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS session_metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER,
                timestamp DATETIME,
                viewers_count INTEGER,
                active_chatters INTEGER,
                tips_total REAL,
                tips_count INTEGER,
                gifts_total REAL,
                gifts_count INTEGER,
                track_plays INTEGER,
                stream_bitrate INTEGER,
                stream_fps REAL,
                dropped_frames INTEGER,
                bandwidth_usage REAL
            )
        """)
        
        # Create alerts table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                alert_name TEXT,
                session_id INTEGER,
                triggered_at DATETIME,
                message TEXT,
                resolved_at DATETIME
            )
        """)
        
        conn.commit()
        conn.close()
    
    def start_monitoring(self, session_id: int):
        """Start monitoring a specific session"""
        if session_id not in self.active_sessions:
            self.active_sessions[session_id] = {
                'start_time': datetime.now(),
                'peak_viewers': 0,
                'total_tips': 0,
                'total_gifts': 0,
                'track_plays': 0,
                'uptime_minutes': 0
            }
            
            if not self.monitoring:
                self.monitoring = True
                self.monitor_thread = threading.Thread(target=self._monitoring_loop, daemon=True)
                self.monitor_thread.start()
            
            logger.info(f"Started monitoring session {session_id}")
    
    def stop_monitoring(self, session_id: int):
        """Stop monitoring a specific session"""
        if session_id in self.active_sessions:
            del self.active_sessions[session_id]
            logger.info(f"Stopped monitoring session {session_id}")
        
        if not self.active_sessions and self.monitoring:
            self.monitoring = False
    
    def _monitoring_loop(self):
        """Main monitoring loop"""
        while self.monitoring:
            try:
                for session_id in list(self.active_sessions.keys()):
                    metrics = self._collect_session_metrics(session_id)
                    if metrics:
                        self._store_metrics(metrics)
                        self._check_alerts(metrics)
                        self._update_session_stats(session_id, metrics)
                
                time.sleep(30)  # Collect metrics every 30 seconds
                
            except Exception as e:
                logger.error(f"Error in monitoring loop: {e}")
                time.sleep(60)
    
    def _collect_session_metrics(self, session_id: int) -> Optional[SessionMetrics]:
        """Collect metrics for a session"""
        try:
            # Get session data from API
            session_data = self.api.get_session_data(session_id)
            if not session_data:
                return None
            
            # Collect metrics
            metrics = SessionMetrics(
                session_id=session_id,
                timestamp=datetime.now(),
                viewers_count=session_data.get('viewers_count', 0),
                active_chatters=session_data.get('active_chatters', 0),
                tips_total=session_data.get('tips_total', 0.0),
                tips_count=session_data.get('tips_count', 0),
                gifts_total=session_data.get('gifts_total', 0.0),
                gifts_count=session_data.get('gifts_count', 0),
                track_plays=session_data.get('track_plays', 0),
                stream_bitrate=session_data.get('stream_bitrate', 0),
                stream_fps=session_data.get('stream_fps', 0.0),
                dropped_frames=session_data.get('dropped_frames', 0),
                bandwidth_usage=session_data.get('bandwidth_usage', 0.0)
            )
            
            return metrics
            
        except Exception as e:
            logger.error(f"Error collecting metrics for session {session_id}: {e}")
            return None
    
    def _store_metrics(self, metrics: SessionMetrics):
        """Store metrics in database"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute("""
                INSERT INTO session_metrics 
                (session_id, timestamp, viewers_count, active_chatters, tips_total, tips_count,
                 gifts_total, gifts_count, track_plays, stream_bitrate, stream_fps,
                 dropped_frames, bandwidth_usage)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                metrics.session_id, metrics.timestamp, metrics.viewers_count,
                metrics.active_chatters, metrics.tips_total, metrics.tips_count,
                metrics.gifts_total, metrics.gifts_count, metrics.track_plays,
                metrics.stream_bitrate, metrics.stream_fps, metrics.dropped_frames,
                metrics.bandwidth_usage
            ))
            
            conn.commit()
            conn.close()
            
            # Store in memory for real-time access
            self.metrics_history[metrics.session_id].append(metrics)
            
        except Exception as e:
            logger.error(f"Error storing metrics: {e}")
    
    def _update_session_stats(self, session_id: int, metrics: SessionMetrics):
        """Update session statistics"""
        if session_id not in self.active_sessions:
            return
        
        stats = self.active_sessions[session_id]
        stats['peak_viewers'] = max(stats['peak_viewers'], metrics.viewers_count)
        stats['total_tips'] = max(stats['total_tips'], metrics.tips_total)
        stats['total_gifts'] = max(stats['total_gifts'], metrics.gifts_total)
        stats['track_plays'] = max(stats['track_plays'], metrics.track_plays)
        stats['uptime_minutes'] = int((datetime.now() - stats['start_time']).total_seconds() / 60)
    
    def add_alert(self, alert_config: AlertConfig):
        """Add alert configuration"""
        self.alerts.append(alert_config)
        logger.info(f"Added alert: {alert_config.name}")
    
    def _check_alerts(self, metrics: SessionMetrics):
        """Check if any alerts should be triggered"""
        for alert in self.alerts:
            if not alert.enabled:
                continue
            
            # Check cooldown
            if alert.name in self.alert_cooldowns:
                last_triggered = self.alert_cooldowns[alert.name]
                if datetime.now() - last_triggered < timedelta(minutes=alert.cooldown_minutes):
                    continue
            
            # Evaluate condition
            if self._evaluate_alert_condition(alert.condition, metrics, alert.threshold):
                self._trigger_alert(alert, metrics)
                self.alert_cooldowns[alert.name] = datetime.now()
    
    def _evaluate_alert_condition(self, condition: str, metrics: SessionMetrics, threshold: float) -> bool:
        """Evaluate alert condition"""
        try:
            # Simple condition evaluation
            if condition == "viewers_high":
                return metrics.viewers_count > threshold
            elif condition == "viewers_low":
                return metrics.viewers_count < threshold
            elif condition == "tips_spike":
                return metrics.tips_total > threshold
            elif condition == "stream_quality_low":
                return metrics.stream_bitrate < threshold
            elif condition == "dropped_frames_high":
                return metrics.dropped_frames > threshold
            else:
                return False
        except:
            return False
    
    def _trigger_alert(self, alert: AlertConfig, metrics: SessionMetrics):
        """Trigger alert notification"""
        message = f"Alert '{alert.name}' triggered for session {metrics.session_id}"
        
        # Store alert in database
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO alerts (alert_name, session_id, triggered_at, message)
            VALUES (?, ?, ?, ?)
        """, (alert.name, metrics.session_id, datetime.now(), message))
        conn.commit()
        conn.close()
        
        # Send notifications
        for channel in alert.notification_channels:
            self._send_notification(channel, alert.name, message)
        
        logger.warning(f"Alert triggered: {message}")
    
    def _send_notification(self, channel: str, alert_name: str, message: str):
        """Send notification to specified channel"""
        try:
            if channel == "discord":
                self._send_discord_notification(alert_name, message)
            elif channel == "email":
                self._send_email_notification(alert_name, message)
            elif channel == "slack":
                self._send_slack_notification(alert_name, message)
        except Exception as e:
            logger.error(f"Error sending {channel} notification: {e}")
    
    def _send_discord_notification(self, alert_name: str, message: str):
        """Send Discord webhook notification"""
        # Implementation would depend on Discord webhook setup
        pass
    
    def _send_email_notification(self, alert_name: str, message: str):
        """Send email notification"""
        # Implementation would depend on email setup
        pass
    
    def _send_slack_notification(self, alert_name: str, message: str):
        """Send Slack webhook notification"""
        # Implementation would depend on Slack webhook setup
        pass

class AnalyticsEngine:
    """Analytics and reporting engine"""
    
    def __init__(self, db_path: str = "./monitoring.db"):
        self.db_path = db_path
    
    def generate_session_report(self, session_id: int) -> Dict:
        """Generate comprehensive session report"""
        try:
            conn = sqlite3.connect(self.db_path)
            
            # Get session metrics
            df = pd.read_sql_query("""
                SELECT * FROM session_metrics 
                WHERE session_id = ? 
                ORDER BY timestamp
            """, conn, params=(session_id,))
            
            if df.empty:
                return {}
            
            # Calculate statistics
            report = {
                'session_id': session_id,
                'duration_minutes': (df['timestamp'].max() - df['timestamp'].min()).total_seconds() / 60,
                'peak_viewers': df['viewers_count'].max(),
                'average_viewers': df['viewers_count'].mean(),
                'total_tips': df['tips_total'].max(),
                'total_gifts': df['gifts_total'].max(),
                'total_track_plays': df['track_plays'].max(),
                'average_bitrate': df['stream_bitrate'].mean(),
                'total_dropped_frames': df['dropped_frames'].sum(),
                'viewer_engagement': self._calculate_engagement_score(df),
                'revenue_metrics': self._calculate_revenue_metrics(df),
                'quality_metrics': self._calculate_quality_metrics(df)
            }
            
            conn.close()
            return report
            
        except Exception as e:
            logger.error(f"Error generating session report: {e}")
            return {}
    
    def _calculate_engagement_score(self, df: pd.DataFrame) -> Dict:
        """Calculate viewer engagement metrics"""
        return {
            'chat_activity': (df['active_chatters'] / df['viewers_count']).mean() if df['viewers_count'].sum() > 0 else 0,
            'tip_participation': (df['tips_count'] / df['viewers_count']).mean() if df['viewers_count'].sum() > 0 else 0,
            'gift_participation': (df['gifts_count'] / df['viewers_count']).mean() if df['viewers_count'].sum() > 0 else 0
        }
    
    def _calculate_revenue_metrics(self, df: pd.DataFrame) -> Dict:
        """Calculate revenue metrics"""
        return {
            'total_revenue': df['tips_total'].max() + df['gifts_total'].max(),
            'revenue_per_viewer': (df['tips_total'].max() + df['gifts_total'].max()) / df['viewers_count'].max() if df['viewers_count'].max() > 0 else 0,
            'revenue_per_minute': (df['tips_total'].max() + df['gifts_total'].max()) / ((df['timestamp'].max() - df['timestamp'].min()).total_seconds() / 60) if len(df) > 1 else 0
        }
    
    def _calculate_quality_metrics(self, df: pd.DataFrame) -> Dict:
        """Calculate stream quality metrics"""
        return {
            'average_bitrate': df['stream_bitrate'].mean(),
            'average_fps': df['stream_fps'].mean(),
            'stability_score': 1 - (df['dropped_frames'].sum() / (df['stream_fps'].sum() * len(df))) if df['stream_fps'].sum() > 0 else 0
        }
    
    def generate_comparison_report(self, session_ids: List[int]) -> Dict:
        """Generate comparison report for multiple sessions"""
        reports = {}
        
        for session_id in session_ids:
            report = self.generate_session_report(session_id)
            if report:
                reports[session_id] = report
        
        if not reports:
            return {}
        
        # Calculate comparisons
        comparison = {
            'sessions': reports,
            'best_performing': self._find_best_performing(reports),
            'averages': self._calculate_session_averages(reports),
            'trends': self._analyze_trends(reports)
        }
        
        return comparison
    
    def _find_best_performing(self, reports: Dict) -> Dict:
        """Find best performing sessions by different metrics"""
        best = {}
        
        metrics = ['peak_viewers', 'total_tips', 'total_gifts', 'viewer_engagement']
        
        for metric in metrics:
            if metric == 'viewer_engagement':
                best[metric] = max(reports.items(), key=lambda x: x[1].get('viewer_engagement', {}).get('chat_activity', 0))
            else:
                best[metric] = max(reports.items(), key=lambda x: x[1].get(metric, 0))
        
        return best
    
    def _calculate_session_averages(self, reports: Dict) -> Dict:
        """Calculate average metrics across sessions"""
        if not reports:
            return {}
        
        averages = {}
        numeric_metrics = ['peak_viewers', 'average_viewers', 'total_tips', 'total_gifts', 
                          'total_track_plays', 'average_bitrate', 'total_dropped_frames']
        
        for metric in numeric_metrics:
            values = [report.get(metric, 0) for report in reports.values()]
            averages[metric] = sum(values) / len(values) if values else 0
        
        return averages
    
    def _analyze_trends(self, reports: Dict) -> Dict:
        """Analyze trends across sessions"""
        # Sort sessions by ID (assuming sequential IDs)
        sorted_sessions = sorted(reports.items(), key=lambda x: x[0])
        
        trends = {}
        
        if len(sorted_sessions) > 1:
            # Analyze viewer trends
            viewers = [report[1].get('peak_viewers', 0) for report in sorted_sessions]
            trends['viewer_trend'] = 'increasing' if viewers[-1] > viewers[0] else 'decreasing'
            
            # Analyze revenue trends
            revenue = [report[1].get('total_tips', 0) + report[1].get('total_gifts', 0) for report in sorted_sessions]
            trends['revenue_trend'] = 'increasing' if revenue[-1] > revenue[0] else 'decreasing'
        
        return trends
    
    def create_visualizations(self, session_id: int, output_dir: str = "./reports") -> List[str]:
        """Create visualizations for session analytics"""
        try:
            conn = sqlite3.connect(self.db_path)
            df = pd.read_sql_query("""
                SELECT * FROM session_metrics 
                WHERE session_id = ? 
                ORDER BY timestamp
            """, conn, params=(session_id,))
            conn.close()
            
            if df.empty:
                return []
            
            output_path = Path(output_dir)
            output_path.mkdir(exist_ok=True)
            
            created_files = []
            
            # Viewers over time
            plt.figure(figsize=(12, 6))
            plt.plot(df['timestamp'], df['viewers_count'], label='Viewers')
            plt.title(f'Session {session_id} - Viewers Over Time')
            plt.xlabel('Time')
            plt.ylabel('Viewer Count')
            plt.legend()
            plt.xticks(rotation=45)
            plt.tight_layout()
            
            viewers_file = output_path / f"session_{session_id}_viewers.png"
            plt.savefig(viewers_file)
            plt.close()
            created_files.append(str(viewers_file))
            
            # Revenue over time
            plt.figure(figsize=(12, 6))
            plt.plot(df['timestamp'], df['tips_total'], label='Tips')
            plt.plot(df['timestamp'], df['gifts_total'], label='Gifts')
            plt.title(f'Session {session_id} - Revenue Over Time')
            plt.xlabel('Time')
            plt.ylabel('Amount (MCCC)')
            plt.legend()
            plt.xticks(rotation=45)
            plt.tight_layout()
            
            revenue_file = output_path / f"session_{session_id}_revenue.png"
            plt.savefig(revenue_file)
            plt.close()
            created_files.append(str(revenue_file))
            
            # Stream quality
            plt.figure(figsize=(12, 6))
            plt.plot(df['timestamp'], df['stream_bitrate'], label='Bitrate')
            plt.title(f'Session {session_id} - Stream Quality')
            plt.xlabel('Time')
            plt.ylabel('Bitrate (kbps)')
            plt.legend()
            plt.xticks(rotation=45)
            plt.tight_layout()
            
            quality_file = output_path / f"session_{session_id}_quality.png"
            plt.savefig(quality_file)
            plt.close()
            created_files.append(str(quality_file))
            
            return created_files
            
        except Exception as e:
            logger.error(f"Error creating visualizations: {e}")
            return []

class MonitoringDashboard:
    """Web-based monitoring dashboard"""
    
    def __init__(self, monitor: RealTimeMonitor, analytics: AnalyticsEngine):
        self.monitor = monitor
        self.analytics = analytics
        self.dashboard_data = {}
        
    def get_dashboard_data(self) -> Dict:
        """Get current dashboard data"""
        try:
            # Active sessions
            active_sessions = []
            for session_id, stats in self.monitor.active_sessions.items():
                latest_metrics = self.monitor.metrics_history[session_id][-1] if self.monitor.metrics_history[session_id] else None
                
                session_data = {
                    'session_id': session_id,
                    'stats': stats,
                    'current_metrics': asdict(latest_metrics) if latest_metrics else {}
                }
                active_sessions.append(session_data)
            
            # Recent alerts
            conn = sqlite3.connect(self.monitor.db_path)
            alerts_df = pd.read_sql_query("""
                SELECT * FROM alerts 
                WHERE resolved_at IS NULL 
                ORDER BY triggered_at DESC 
                LIMIT 10
            """, conn)
            conn.close()
            
            dashboard_data = {
                'active_sessions': active_sessions,
                'recent_alerts': alerts_df.to_dict('records'),
                'total_active_sessions': len(active_sessions),
                'timestamp': datetime.now().isoformat()
            }
            
            return dashboard_data
            
        except Exception as e:
            logger.error(f"Error getting dashboard data: {e}")
            return {}
    
    def export_session_data(self, session_id: int, format: str = 'json') -> Optional[str]:
        """Export session data in specified format"""
        try:
            report = self.analytics.generate_session_report(session_id)
            if not report:
                return None
            
            output_dir = Path("./exports")
            output_dir.mkdir(exist_ok=True)
            
            if format == 'json':
                filename = output_dir / f"session_{session_id}_report.json"
                with open(filename, 'w') as f:
                    json.dump(report, f, indent=2, default=str)
            elif format == 'csv':
                # Export raw metrics
                conn = sqlite3.connect(self.monitor.db_path)
                df = pd.read_sql_query("""
                    SELECT * FROM session_metrics 
                    WHERE session_id = ? 
                    ORDER BY timestamp
                """, conn, params=(session_id,))
                conn.close()
                
                filename = output_dir / f"session_{session_id}_metrics.csv"
                df.to_csv(filename, index=False)
            
            return str(filename)
            
        except Exception as e:
            logger.error(f"Error exporting session data: {e}")
            return None

# Example usage
if __name__ == "__main__":
    # Initialize monitoring
    monitor = RealTimeMonitor(api_client=None)  # Would pass actual API client
    analytics = AnalyticsEngine()
    dashboard = MonitoringDashboard(monitor, analytics)
    
    # Add alerts
    monitor.add_alert(AlertConfig(
        name="High Viewer Count",
        condition="viewers_high",
        threshold=1000,
        enabled=True,
        notification_channels=["discord", "email"]
    ))
    
    monitor.add_alert(AlertConfig(
        name="Stream Quality Issue",
        condition="stream_quality_low",
        threshold=1000,
        enabled=True,
        notification_channels=["discord"]
    ))
    
    # Start monitoring a session
    monitor.start_monitoring(123)
    
    # Generate reports
    try:
        while True:
            time.sleep(60)
            
            # Get dashboard data
            dashboard_data = dashboard.get_dashboard_data()
            print(f"Active sessions: {dashboard_data.get('total_active_sessions', 0)}")
            
    except KeyboardInterrupt:
        monitor.stop_monitoring(123)
