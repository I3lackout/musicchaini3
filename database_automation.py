#!/usr/bin/env python3
"""
MusicChain Database Automation Utilities
Database-level automation, maintenance, and optimization tools
"""

import sqlite3
import json
import time
import threading
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, asdict
from pathlib import Path
import logging
import shutil

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class DatabaseStats:
    total_sessions: int
    active_sessions: int
    total_users: int
    total_views: int
    total_tips: float
    database_size_mb: float
    oldest_session: Optional[datetime]
    newest_session: Optional[datetime]

class DatabaseManager:
    """Advanced database management and automation"""
    
    def __init__(self, db_path: str, backup_directory: str = "./backups"):
        self.db_path = db_path
        self.backup_directory = Path(backup_directory)
        self.backup_directory.mkdir(exist_ok=True)
        self.connection_pool = []
        self.lock = threading.Lock()
        
        # Initialize database if needed
        self._ensure_database_structure()
    
    def _ensure_database_structure(self):
        """Ensure database has proper structure and indexes"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Create indexes for performance
            indexes = [
                "CREATE INDEX IF NOT EXISTS idx_live_session_host_id ON live_session(host_id)",
                "CREATE INDEX IF NOT EXISTS idx_live_session_start_time ON live_session(start_time)",
                "CREATE INDEX IF NOT EXISTS idx_live_session_is_active ON live_session(is_active)",
                "CREATE INDEX IF NOT EXISTS idx_live_session_view_session_id ON live_session_view(session_id)",
                "CREATE INDEX IF NOT EXISTS idx_live_session_view_user_id ON live_session_view(user_id)",
                "CREATE INDEX IF NOT EXISTS idx_user_like_created_at ON user_like(created_at)",
                "CREATE INDEX IF NOT EXISTS idx_user_boost_created_at ON user_boost(created_at)",
                "CREATE INDEX IF NOT EXISTS idx_music_chain_log_created_at ON music_chain_log(created_at)"
            ]
            
            for index_sql in indexes:
                cursor.execute(index_sql)
            
            conn.commit()
            conn.close()
            logger.info("Database structure verified and optimized")
            
        except Exception as e:
            logger.error(f"Error ensuring database structure: {e}")
    
    def get_connection(self) -> sqlite3.Connection:
        """Get database connection from pool or create new one"""
        with self.lock:
            if self.connection_pool:
                return self.connection_pool.pop()
            else:
                conn = sqlite3.connect(self.db_path, check_same_thread=False)
                conn.row_factory = sqlite3.Row
                return conn
    
    def return_connection(self, conn: sqlite3.Connection):
        """Return connection to pool"""
        with self.lock:
            if len(self.connection_pool) < 10:  # Limit pool size
                self.connection_pool.append(conn)
            else:
                conn.close()
    
    def get_database_stats(self) -> DatabaseStats:
        """Get comprehensive database statistics"""
        conn = self.get_connection()
        try:
            cursor = conn.cursor()
            
            # Get basic counts
            cursor.execute("SELECT COUNT(*) FROM live_session")
            total_sessions = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM live_session WHERE is_active = 1")
            active_sessions = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM user")
            total_users = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM live_session_view")
            total_views = cursor.fetchone()[0]
            
            # Get total tips (assuming tips are stored in user_like or similar)
            cursor.execute("SELECT COUNT(*) FROM user_like")
            total_tips = float(cursor.fetchone()[0])
            
            # Get session date ranges
            cursor.execute("SELECT MIN(start_time), MAX(start_time) FROM live_session")
            oldest_session, newest_session = cursor.fetchone()
            
            # Get database size
            db_size = Path(self.db_path).stat().st_size / (1024 * 1024)  # MB
            
            return DatabaseStats(
                total_sessions=total_sessions,
                active_sessions=active_sessions,
                total_users=total_users,
                total_views=total_views,
                total_tips=total_tips,
                database_size_mb=db_size,
                oldest_session=oldest_session,
                newest_session=newest_session
            )
            
        finally:
            self.return_connection(conn)
    
    def cleanup_old_sessions(self, days_old: int = 30) -> int:
        """Clean up old inactive sessions and related data"""
        conn = self.get_connection()
        try:
            cursor = conn.cursor()
            cutoff_date = datetime.now() - timedelta(days=days_old)
            
            # Start transaction
            conn.execute("BEGIN TRANSACTION")
            
            # Delete old session views
            cursor.execute("""
                DELETE FROM live_session_view 
                WHERE session_id IN (
                    SELECT id FROM live_session 
                    WHERE is_active = 0 AND ended_at < ?
                )
            """, (cutoff_date,))
            
            deleted_views = cursor.rowcount
            
            # Delete old sessions
            cursor.execute("""
                DELETE FROM live_session 
                WHERE is_active = 0 AND ended_at < ?
            """, (cutoff_date,))
            
            deleted_sessions = cursor.rowcount
            
            # Delete orphaned data
            cursor.execute("DELETE FROM user_like WHERE track_id NOT IN (SELECT id FROM track)")
            cursor.execute("DELETE FROM user_boost WHERE track_id NOT IN (SELECT id FROM track)")
            
            conn.commit()
            
            logger.info(f"Cleaned up {deleted_sessions} old sessions and {deleted_views} views")
            return deleted_sessions
            
        except Exception as e:
            conn.rollback()
            logger.error(f"Error cleaning up old sessions: {e}")
            return 0
        finally:
            self.return_connection(conn)
    
    def optimize_database(self) -> bool:
        """Optimize database performance"""
        conn = self.get_connection()
        try:
            cursor = conn.cursor()
            
            # Analyze tables for query optimizer
            tables = ['live_session', 'live_session_view', 'user', 'user_like', 'user_boost', 'track', 'music_chain_log']
            
            for table in tables:
                cursor.execute(f"ANALYZE {table}")
            
            # Rebuild indexes
            cursor.execute("REINDEX")
            
            # Vacuum to reclaim space
            cursor.execute("VACUUM")
            
            conn.commit()
            logger.info("Database optimization completed")
            return True
            
        except Exception as e:
            logger.error(f"Error optimizing database: {e}")
            return False
        finally:
            self.return_connection(conn)
    
    def create_backup(self, backup_name: Optional[str] = None) -> Optional[str]:
        """Create database backup"""
        try:
            if not backup_name:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                backup_name = f"musicchain_backup_{timestamp}.db"
            
            backup_path = self.backup_directory / backup_name
            
            # Create backup
            shutil.copy2(self.db_path, backup_path)
            
            logger.info(f"Database backup created: {backup_path}")
            return str(backup_path)
            
        except Exception as e:
            logger.error(f"Error creating backup: {e}")
            return None
    
    def restore_backup(self, backup_path: str) -> bool:
        """Restore database from backup"""
        try:
            backup_file = Path(backup_path)
            if not backup_file.exists():
                logger.error(f"Backup file not found: {backup_path}")
                return False
            
            # Create current backup before restoring
            self.create_backup("pre_restore_backup.db")
            
            # Restore from backup
            shutil.copy2(backup_file, self.db_path)
            
            # Re-optimize after restore
            self._ensure_database_structure()
            
            logger.info(f"Database restored from: {backup_path}")
            return True
            
        except Exception as e:
            logger.error(f"Error restoring backup: {e}")
            return False
    
    def migrate_database(self, migration_script: str) -> bool:
        """Run database migration script"""
        try:
            # Create backup before migration
            self.create_backup("pre_migration_backup.db")
            
            conn = self.get_connection()
            cursor = conn.cursor()
            
            # Execute migration script
            cursor.executescript(migration_script)
            
            conn.commit()
            self.return_connection(conn)
            
            # Re-optimize after migration
            self._ensure_database_structure()
            
            logger.info("Database migration completed successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error during database migration: {e}")
            return False

class DataAnalyzer:
    """Advanced data analysis and reporting"""
    
    def __init__(self, db_manager: DatabaseManager):
        self.db_manager = db_manager
    
    def get_user_analytics(self, user_id: int) -> Dict:
        """Get comprehensive user analytics"""
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            
            # User sessions
            cursor.execute("""
                SELECT COUNT(*) as session_count,
                       SUM(viewers_count) as total_viewers,
                       AVG(viewers_count) as avg_viewers
                FROM live_session 
                WHERE host_id = ?
            """, (user_id,))
            
            session_stats = cursor.fetchone()
            
            # User engagement
            cursor.execute("""
                SELECT COUNT(DISTINCT session_id) as sessions_watched,
                       SUM(seconds_viewed) as total_watch_time
                FROM live_session_view 
                WHERE user_id = ?
            """, (user_id,))
            
            engagement_stats = cursor.fetchone()
            
            # User tips and boosts
            cursor.execute("""
                SELECT COUNT(*) as total_likes,
                       COUNT(*) as total_boosts
                FROM user_like 
                WHERE user_id = ?
            """, (user_id,))
            
            interaction_stats = cursor.fetchone()
            
            return {
                'user_id': user_id,
                'session_count': session_stats[0] or 0,
                'total_viewers': session_stats[1] or 0,
                'average_viewers': session_stats[2] or 0,
                'sessions_watched': engagement_stats[0] or 0,
                'total_watch_time': engagement_stats[1] or 0,
                'total_likes': interaction_stats[0] or 0,
                'total_boosts': interaction_stats[1] or 0
            }
            
        finally:
            self.db_manager.return_connection(conn)
    
    def get_track_analytics(self, track_id: int) -> Dict:
        """Get track performance analytics"""
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            
            # Track likes and boosts
            cursor.execute("""
                SELECT COUNT(*) as total_likes,
                       COUNT(*) as total_boosts
                FROM user_like 
                WHERE track_id = ?
            """, (track_id,))
            
            interaction_stats = cursor.fetchone()
            
            # Track plays in sessions
            cursor.execute("""
                SELECT COUNT(DISTINCT session_id) as sessions_played_in
                FROM track_session_plays 
                WHERE track_id = ?
            """, (track_id,))
            
            play_stats = cursor.fetchone()
            
            return {
                'track_id': track_id,
                'total_likes': interaction_stats[0] or 0,
                'total_boosts': interaction_stats[1] or 0,
                'sessions_played_in': play_stats[0] or 0
            }
            
        finally:
            self.db_manager.return_connection(conn)
    
    def get_trending_content(self, time_period_days: int = 7) -> Dict:
        """Get trending tracks and sessions"""
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            cutoff_date = datetime.now() - timedelta(days=time_period_days)
            
            # Trending tracks
            cursor.execute("""
                SELECT t.id, t.title, t.artist_id,
                       COUNT(ul.id) as likes_count,
                       COUNT(ub.id) as boosts_count
                FROM track t
                LEFT JOIN user_like ul ON t.id = ul.track_id AND ul.created_at >= ?
                LEFT JOIN user_boost ub ON t.id = ub.track_id AND ub.created_at >= ?
                GROUP BY t.id, t.title, t.artist_id
                ORDER BY (likes_count + boosts_count * 2) DESC
                LIMIT 10
            """, (cutoff_date, cutoff_date))
            
            trending_tracks = [dict(row) for row in cursor.fetchall()]
            
            # Trending sessions
            cursor.execute("""
                SELECT ls.id, ls.title, ls.host_id,
                       COUNT(lsv.id) as total_views,
                       SUM(lsv.seconds_viewed) as total_watch_time
                FROM live_session ls
                LEFT JOIN live_session_view lsv ON ls.id = lsv.session_id
                WHERE ls.start_time >= ?
                GROUP BY ls.id, ls.title, ls.host_id
                ORDER BY total_views DESC
                LIMIT 10
            """, (cutoff_date,))
            
            trending_sessions = [dict(row) for row in cursor.fetchall()]
            
            return {
                'trending_tracks': trending_tracks,
                'trending_sessions': trending_sessions,
                'period_days': time_period_days
            }
            
        finally:
            self.db_manager.return_connection(conn)
    
    def generate_revenue_report(self, start_date: datetime, end_date: datetime) -> Dict:
        """Generate revenue report for date range"""
        conn = self.db_manager.get_connection()
        try:
            cursor = conn.cursor()
            
            # Total tips revenue
            cursor.execute("""
                SELECT COUNT(*) as total_tips,
                       SUM(1.0) as estimated_revenue  # Assuming 1 MCCC per tip
                FROM user_like 
                WHERE created_at BETWEEN ? AND ?
            """, (start_date, end_date))
            
            tips_data = cursor.fetchone()
            
            # Revenue by session
            cursor.execute("""
                SELECT ls.id, ls.title,
                       COUNT(ul.id) as session_tips
                FROM live_session ls
                LEFT JOIN user_like ul ON ls.id = ul.session_id  # Assuming session_id in user_like
                WHERE ls.start_time BETWEEN ? AND ?
                GROUP BY ls.id, ls.title
                ORDER BY session_tips DESC
            """, (start_date, end_date))
            
            session_revenue = [dict(row) for row in cursor.fetchall()]
            
            return {
                'start_date': start_date.isoformat(),
                'end_date': end_date.isoformat(),
                'total_tips': tips_data[0] or 0,
                'estimated_revenue': tips_data[1] or 0.0,
                'session_revenue': session_revenue
            }
            
        finally:
            self.db_manager.return_connection(conn)

class AutomationScheduler:
    """Schedule and automate database maintenance tasks"""
    
    def __init__(self, db_manager: DatabaseManager):
        self.db_manager = db_manager
        self.running = False
        self.scheduler_thread = None
        self.tasks = []
    
    def add_task(self, task_name: str, schedule_interval: str, task_function: callable):
        """Add scheduled task"""
        task = {
            'name': task_name,
            'interval': schedule_interval,
            'function': task_function,
            'last_run': None,
            'next_run': datetime.now()
        }
        self.tasks.append(task)
        logger.info(f"Added scheduled task: {task_name}")
    
    def start_scheduler(self):
        """Start the automation scheduler"""
        self.running = True
        
        def scheduler_loop():
            while self.running:
                current_time = datetime.now()
                
                for task in self.tasks:
                    if current_time >= task['next_run']:
                        try:
                            logger.info(f"Running scheduled task: {task['name']}")
                            task['function']()
                            task['last_run'] = current_time
                            
                            # Calculate next run time
                            if task['interval'] == 'hourly':
                                task['next_run'] = current_time + timedelta(hours=1)
                            elif task['interval'] == 'daily':
                                task['next_run'] = current_time + timedelta(days=1)
                            elif task['interval'] == 'weekly':
                                task['next_run'] = current_time + timedelta(weeks=1)
                            elif task['interval'] == 'monthly':
                                task['next_run'] = current_time + timedelta(days=30)
                            
                        except Exception as e:
                            logger.error(f"Error running task {task['name']}: {e}")
                
                time.sleep(60)  # Check every minute
        
        self.scheduler_thread = threading.Thread(target=scheduler_loop, daemon=True)
        self.scheduler_thread.start()
        logger.info("Database automation scheduler started")
    
    def stop_scheduler(self):
        """Stop the automation scheduler"""
        self.running = False
        if self.scheduler_thread:
            self.scheduler_thread.join()
        logger.info("Database automation scheduler stopped")

class DatabaseAutomation:
    """Main database automation coordinator"""
    
    def __init__(self, db_path: str, backup_directory: str = "./backups"):
        self.db_manager = DatabaseManager(db_path, backup_directory)
        self.analyzer = DataAnalyzer(self.db_manager)
        self.scheduler = AutomationScheduler(self.db_manager)
        
        # Setup default tasks
        self._setup_default_tasks()
    
    def _setup_default_tasks(self):
        """Setup default maintenance tasks"""
        # Daily backup
        self.scheduler.add_task(
            "daily_backup",
            "daily",
            lambda: self.db_manager.create_backup()
        )
        
        # Weekly cleanup
        self.scheduler.add_task(
            "weekly_cleanup",
            "weekly",
            lambda: self.db_manager.cleanup_old_sessions(30)
        )
        
        # Monthly optimization
        self.scheduler.add_task(
            "monthly_optimization",
            "monthly",
            lambda: self.db_manager.optimize_database()
        )
    
    def start_automation(self):
        """Start database automation"""
        self.scheduler.start_scheduler()
        logger.info("Database automation started")
    
    def stop_automation(self):
        """Stop database automation"""
        self.scheduler.stop_scheduler()
        logger.info("Database automation stopped")
    
    def get_health_report(self) -> Dict:
        """Get database health report"""
        stats = self.db_manager.get_database_stats()
        
        # Determine health status
        health_status = "healthy"
        issues = []
        
        if stats.database_size_mb > 1000:  # > 1GB
            health_status = "warning"
            issues.append("Database size is large")
        
        if stats.active_sessions > 100:
            health_status = "warning"
            issues.append("High number of active sessions")
        
        return {
            'status': health_status,
            'stats': asdict(stats),
            'issues': issues,
            'timestamp': datetime.now().isoformat()
        }

# Example usage
if __name__ == "__main__":
    # Initialize database automation
    db_automation = DatabaseAutomation("./instance/musicchain.db")
    
    # Start automation
    db_automation.start_automation()
    
    # Get health report
    health_report = db_automation.get_health_report()
    print(f"Database health: {health_report['status']}")
    
    # Get analytics
    trending = db_automation.analyzer.get_trending_content(7)
    print(f"Trending tracks: {len(trending['trending_tracks'])}")
    
    # Keep running
    try:
        while True:
            time.sleep(300)  # Check every 5 minutes
    except KeyboardInterrupt:
        db_automation.stop_automation()
