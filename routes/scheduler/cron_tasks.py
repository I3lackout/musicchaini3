"""
Cron tasks module
Handles all background job functions and scheduled tasks
"""

from flask import current_app
from datetime import datetime
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger

from blockchain_models import db

# Live session viewer update job (every 30 seconds)
def live_session_viewer_update_job():
    """Update live session viewers every 30 seconds"""
    with current_app.app_context():
        try:
            # Update live session viewer counts
            from routes.live.live_api_routes import update_live_session_viewers
            viewers_updated = update_live_session_viewers()
            
            if viewers_updated:
                current_app.logger.info("🎥 Live session viewers updated")
            else:
                current_app.logger.debug("🎥 No live session viewers to update")
                
        except Exception as exc:
            current_app.logger.exception(f"🎥 Live session viewer update job failed: {exc}")


# Scoreboard refresh job (every minute)
def refresh_scoreboard_job():
    """Refresh scoreboard data every minute"""
    with current_app.app_context():
        try:
            # Update scoreboard rankings and statistics
            from routes.helpers.stats_helpers import update_scoreboard_data
            scoreboard_updated = update_scoreboard_data()
            
            if scoreboard_updated:
                current_app.logger.info("🏆 Scoreboard refreshed successfully")
            else:
                current_app.logger.debug("🏆 No scoreboard data to refresh")
                
        except Exception as exc:
            current_app.logger.exception(f"🏆 Scoreboard refresh job failed: {exc}")


# Chunk processing job (every 2 minutes)
def chunk_processing_job():
    """Process blockchain chunks every 2 minutes"""
    with current_app.app_context():
        try:
            from hybrid_bridge import replay_pending_chunk_blocks, process_ix3_chunk_backlog
            
            # Process pending blockchain blocks into chunk events
            blocks_processed = replay_pending_chunk_blocks(limit=50)
            
            # Finalize chunks that have crossed thresholds
            trackers_finalized = process_ix3_chunk_backlog(max_batches=10)
            
            if blocks_processed > 0 or trackers_finalized > 0:
                current_app.logger.info(f"🧩 Chunk processing: {blocks_processed} blocks replayed, {trackers_finalized} trackers finalized")
            else:
                current_app.logger.debug("🧩 No chunks to process")
                
        except Exception as exc:
            current_app.logger.exception(f"🧩 Chunk processing job failed: {exc}")


# Daily effectificienty job (daily at 23:59)
def record_daily_effectificienty_job():
    """Record daily effectificienty at 23:59"""
    with current_app.app_context():
        try:
            from blockchain_models import UserEffectificienty
            current_app.logger.info("🚀 Running Effectificienty job...")
            
            # Record daily effectificienty for all users
            UserEffectificienty.record_daily_effectificienty()
            
            current_app.logger.info(f"✅ Effectificienty recorded at {datetime.utcnow()}")
            
        except Exception as e:
            current_app.logger.exception(f"❌ Failed to record Effectificienty: {e}")


# Daily scoreboard job (daily at midnight)
def daily_scoreboard_job():
    """Process daily scoreboard calculations"""
    with current_app.app_context():
        try:
            from routes.helpers.stats_helpers import calculate_daily_scoreboard
            scoreboard_calculated = calculate_daily_scoreboard()
            
            if scoreboard_calculated:
                current_app.logger.info("📊 Daily scoreboard calculated successfully")
            else:
                current_app.logger.debug("📊 No daily scoreboard data to calculate")
                
        except Exception as exc:
            current_app.logger.exception(f"📊 Daily scoreboard job failed: {exc}")


# User statistics update job (every hour)
def update_user_statistics_job():
    """Update user statistics every hour"""
    with current_app.app_context():
        try:
            from routes.helpers.stats_helpers import update_user_statistics
            stats_updated = update_user_statistics()
            
            if stats_updated:
                current_app.logger.info("📈 User statistics updated successfully")
            else:
                current_app.logger.debug("📈 No user statistics to update")
                
        except Exception as exc:
            current_app.logger.exception(f"📈 User statistics update job failed: {exc}")


# Eligible claim system alerts (every 15 minutes)
def eligible_claim_alerts_job():
    """Notify users when daily / 3-day cash claims are ready."""
    with current_app.app_context():
        try:
            from routes.helpers.system_alerts import scan_eligible_claim_alerts

            count = scan_eligible_claim_alerts()
            if count:
                current_app.logger.info("🔔 Eligible-claim system alerts queued: %s", count)
        except Exception as exc:
            current_app.logger.exception(f"🔔 Eligible-claim alerts job failed: {exc}")


# Membership upgrade hints (every 6 hours)
def membership_upgrade_alerts_job():
    with current_app.app_context():
        try:
            from routes.helpers.system_alerts import scan_membership_upgrade_hints

            count = scan_membership_upgrade_hints()
            if count:
                current_app.logger.info("📈 Membership-upgrade alerts queued: %s", count)
        except Exception as exc:
            current_app.logger.exception(f"📈 Membership-upgrade alerts job failed: {exc}")


# 13-day earnings digest (daily)
def earnings_13d_alerts_job():
    with current_app.app_context():
        try:
            from routes.helpers.system_alerts import scan_13d_earnings_alerts

            count = scan_13d_earnings_alerts()
            if count:
                current_app.logger.info("📊 13-day earnings alerts queued: %s", count)
        except Exception as exc:
            current_app.logger.exception(f"📊 13-day earnings alerts job failed: {exc}")


# Track popularity update job (every 30 minutes)
def update_track_popularity_job():
    """Update track popularity scores every 30 minutes"""
    with current_app.app_context():
        try:
            from routes.helpers.stats_helpers import update_track_popularity
            popularity_updated = update_track_popularity()
            
            if popularity_updated:
                current_app.logger.info("🎵 Track popularity scores updated")
            else:
                current_app.logger.debug("🎵 No track popularity to update")
                
        except Exception as exc:
            current_app.logger.exception(f"🎵 Track popularity update job failed: {exc}")


# Cleanup old sessions job (every 6 hours)
def cleanup_old_sessions_job():
    """Clean up old user sessions every 6 hours"""
    with current_app.app_context():
        try:
            from routes.helpers.helpers import cleanup_old_sessions
            sessions_cleaned = cleanup_old_sessions()
            
            if sessions_cleaned > 0:
                current_app.logger.info(f"🧹 Cleaned up {sessions_cleaned} old sessions")
            else:
                current_app.logger.debug("🧹 No old sessions to clean up")
                
        except Exception as exc:
            current_app.logger.exception(f"🧹 Session cleanup job failed: {exc}")


# Cache refresh job (every hour)
def refresh_cache_job():
    """Refresh system cache every hour"""
    with current_app.app_context():
        try:
            from routes.helpers.helpers import refresh_system_cache
            cache_refreshed = refresh_system_cache()
            
            if cache_refreshed:
                current_app.logger.info("🔄 System cache refreshed successfully")
            else:
                current_app.logger.debug("🔄 No cache to refresh")
                
        except Exception as exc:
            current_app.logger.exception(f"🔄 Cache refresh job failed: {exc}")


# Database maintenance job (daily at 2 AM)
def database_maintenance_job():
    """Perform database maintenance tasks daily at 2 AM"""
    with current_app.app_context():
        try:
            from routes.helpers.helpers import perform_database_maintenance
            maintenance_completed = perform_database_maintenance()
            
            if maintenance_completed:
                current_app.logger.info("🗄️ Database maintenance completed successfully")
            else:
                current_app.logger.debug("🗄️ No database maintenance required")
                
        except Exception as exc:
            current_app.logger.exception(f"🗄️ Database maintenance job failed: {exc}")


# Email notifications job (every 15 minutes)
def send_email_notifications_job():
    """Send pending email notifications every 15 minutes"""
    with current_app.app_context():
        try:
            from routes.helpers.helpers import send_pending_email_notifications
            notifications_sent = send_pending_email_notifications()
            
            if notifications_sent > 0:
                current_app.logger.info(f"📧 Sent {notifications_sent} email notifications")
            else:
                current_app.logger.debug("📧 No email notifications to send")
                
        except Exception as exc:
            current_app.logger.exception(f"📧 Email notifications job failed: {exc}")


# Backup job (daily at 3 AM)
def backup_database_job():
    """Create database backup daily at 3 AM"""
    with current_app.app_context():
        try:
            from routes.helpers.helpers import create_database_backup
            backup_created = create_database_backup()
            
            if backup_created:
                current_app.logger.info(f"💾 Database backup created: {backup_created}")
            else:
                current_app.logger.debug("💾 No database backup needed")
                
        except Exception as exc:
            current_app.logger.exception(f"💾 Database backup job failed: {exc}")


# Initialize effectificienty scheduler
def init_effectificienty_scheduler(scheduler, mode="daily"):
    """Initialize effectificienty scheduler with specified mode"""
    from apscheduler.triggers.cron import CronTrigger
    from apscheduler.triggers.interval import IntervalTrigger
    
    if mode == "interval":
        trigger = IntervalTrigger(seconds=60)
        job_id = "effectificienty_interval"
    elif mode == "daily":
        trigger = CronTrigger(hour=23, minute=59)
        job_id = "effectificienty_daily"
    else:
        raise ValueError("Mode must be 'interval' or 'daily'")

    scheduler.add_job(
        func=record_daily_effectificienty_job,
        trigger=trigger,
        id=job_id,
        name=f"Effectificienty Job ({mode})",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=300
    )


# Initialize all scheduler jobs
def init_scheduler_jobs(scheduler):
    """Initialize all scheduler jobs"""
    from apscheduler.triggers.interval import IntervalTrigger
    from apscheduler.triggers.cron import CronTrigger
    
    # Live session viewer update (every 30 seconds)
    scheduler.add_job(
        func=live_session_viewer_update_job,
        trigger=IntervalTrigger(seconds=30),
        id='LiveSessionViewerUpdateJob',
        name='Live Session Viewer Update Job',
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=120
    )
    
    # Scoreboard refresh (every minute)
    scheduler.add_job(
        func=refresh_scoreboard_job,
        trigger=IntervalTrigger(minutes=1),
        id='ScoreboardRefreshJob',
        name='Scoreboard Refresh Job',
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=300
    )
    
    # Chunk processing (every 2 minutes)
    scheduler.add_job(
        func=chunk_processing_job,
        trigger=IntervalTrigger(minutes=2),
        id='ChunkProcessingJob',
        name='Chunk Processing Job',
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=120
    )
    
    # User statistics update (every hour)
    scheduler.add_job(
        func=update_user_statistics_job,
        trigger=IntervalTrigger(hours=1),
        id='UserStatisticsUpdateJob',
        name='User Statistics Update Job',
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=300
    )
    
    # Track popularity update (every 30 minutes)
    scheduler.add_job(
        func=update_track_popularity_job,
        trigger=IntervalTrigger(minutes=30),
        id='TrackPopularityUpdateJob',
        name='Track Popularity Update Job',
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=300
    )
    
    # Session cleanup (every 6 hours)
    scheduler.add_job(
        func=cleanup_old_sessions_job,
        trigger=IntervalTrigger(hours=6),
        id='SessionCleanupJob',
        name='Session Cleanup Job',
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=600
    )
    
    # Cache refresh (every hour)
    scheduler.add_job(
        func=refresh_cache_job,
        trigger=IntervalTrigger(hours=1),
        id='CacheRefreshJob',
        name='Cache Refresh Job',
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=300
    )
    
    # Database maintenance (daily at 2 AM)
    scheduler.add_job(
        func=database_maintenance_job,
        trigger=CronTrigger(hour=2, minute=0),
        id='DatabaseMaintenanceJob',
        name='Database Maintenance Job',
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=1800
    )
    
    # Email notifications (every 15 minutes)
    scheduler.add_job(
        func=send_email_notifications_job,
        trigger=IntervalTrigger(minutes=15),
        id='EmailNotificationsJob',
        name='Email Notifications Job',
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=300
    )

    # Eligible claim system alerts (every 15 minutes)
    scheduler.add_job(
        func=eligible_claim_alerts_job,
        trigger=IntervalTrigger(minutes=15),
        id='EligibleClaimAlertsJob',
        name='Eligible Claim System Alerts Job',
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=300
    )

    scheduler.add_job(
        func=membership_upgrade_alerts_job,
        trigger=IntervalTrigger(hours=6),
        id='MembershipUpgradeAlertsJob',
        name='Membership Upgrade System Alerts Job',
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=600
    )

    scheduler.add_job(
        func=earnings_13d_alerts_job,
        trigger=CronTrigger(hour=9, minute=0),
        id='Earnings13dAlertsJob',
        name='13-Day Earnings System Alerts Job',
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=1800
    )
    
    # Database backup (daily at 3 AM)
    scheduler.add_job(
        func=backup_database_job,
        trigger=CronTrigger(hour=3, minute=0),
        id='DatabaseBackupJob',
        name='Database Backup Job',
        replace_existing=True,
        max_instances=1,
        coalesce=True,
        misfire_grace_time=1800
    )
    
    # Effectificienty scheduler
    effect_mode = current_app.config.get("EFFECTIFICIENTY_SCHEDULER_MODE", "daily")
    init_effectificienty_scheduler(scheduler, mode=effect_mode)
    
    current_app.logger.info("🗓️ All scheduler jobs initialized successfully")


# Helper functions for job management
def get_job_status(job_id):
    """Get status of a specific job"""
    if hasattr(current_app, '_background_scheduler'):
        scheduler = current_app._background_scheduler
        jobs = scheduler.get_jobs()
        
        for job in jobs:
            if job.id == job_id:
                return {
                    'id': job.id,
                    'name': job.name,
                    'next_run_time': job.next_run_time.isoformat() if job.next_run_time else None,
                    'trigger': str(job.trigger),
                    'pending': job.pending,
                    'active': not job.pending
                }
    
    return None


def pause_job(job_id):
    """Pause a specific job"""
    if hasattr(current_app, '_background_scheduler'):
        scheduler = current_app._background_scheduler
        scheduler.pause_job(job_id)
        return True
    return False


def resume_job(job_id):
    """Resume a paused job"""
    if hasattr(current_app, '_background_scheduler'):
        scheduler = current_app._background_scheduler
        scheduler.resume_job(job_id)
        return True
    return False


def remove_job(job_id):
    """Remove a job from scheduler"""
    if hasattr(current_app, '_background_scheduler'):
        scheduler = current_app._background_scheduler
        scheduler.remove_job(job_id)
        return True
    return False


def run_job_now(job_id):
    """Run a job immediately"""
    if hasattr(current_app, '_background_scheduler'):
        scheduler = current_app._background_scheduler
        scheduler.modify_job(job_id, next_run_time=datetime.now())
        return True
    return False
