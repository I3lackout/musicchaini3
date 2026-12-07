def daily_scoreboard_job():
    solver = getattr(current_app, "motorx_solver", None)
    if not solver:
        print("[DailyScoreboard] MotorX solver not initialized")
        return
    solver.run_scoreboard()

def _init_background_services():
    """
    Heavy/slow init + scheduler jobs.
    Runs in a background thread so the web server can bind immediately.
    """
    from flask_apscheduler import APScheduler

    try:
        # Wrap update_hashes in try-except to handle fresh database (tables may not exist)
        try:
            update_hashes()
        except Exception as e:
            app.logger.warning(f"[Init] update_hashes failed (fresh database?): {e}")
        
        if not os.path.exists(UPLOAD_FOLDER):
            os.makedirs(UPLOAD_FOLDER)

        with app.app_context():
            app.logger.info("✅ Flask app context active (background init).")

            # ---- heavy init (keep, but isolate failures) ----
            try:
                generate_i3_blocks()
            except Exception as e:
                app.logger.exception(f"[Init] generate_i3_blocks failed: {e}")

            try:
                blockchain.create_and_mine_pentablock()
            except Exception as e:
                app.logger.exception(f"[Init] create_and_mine_pentablock failed: {e}")

            # ---- scheduler ----
            from apscheduler.schedulers.background import BackgroundScheduler
            from apscheduler.triggers.interval import IntervalTrigger
            
            scheduler = BackgroundScheduler()
            app._background_scheduler = scheduler
            
            # Add live session viewer update job (every 30 seconds)
            scheduler.add_job(
                live_session_viewer_update_job,
                trigger=IntervalTrigger(seconds=30),
                id='LiveSessionViewerUpdateJob',
                name='Live Session Viewer Update Job',
                replace_existing=True,
                max_instances=1,
                coalesce=True,
                misfire_grace_time=120
            )
            
            # Add scoreboard refresh job (every hour)
            scheduler.add_job(
                refresh_scoreboard_job,
                trigger=IntervalTrigger(minutes=1),
                id='ScoreboardRefreshJob',
                name='Scoreboard Refresh Job',
                replace_existing=True,
                max_instances=1,
                coalesce=True,
                misfire_grace_time=300
            )

            # Add chunk processing job (every 2 minutes)
            def chunk_processing_job():
                with app.app_context():
                    try:
                        from hybrid_bridge import replay_pending_chunk_blocks, process_ix3_chunk_backlog
                        # Process pending blockchain blocks into chunk events
                        blocks_processed = replay_pending_chunk_blocks(limit=50)
                        # Finalize chunks that have crossed thresholds
                        trackers_finalized = process_ix3_chunk_backlog(max_batches=10)
                        if blocks_processed > 0 or trackers_finalized > 0:
                            app.logger.info(f"🧩 Chunk processing: {blocks_processed} blocks replayed, {trackers_finalized} trackers finalized")
                    except Exception as exc:
                        app.logger.exception(f"🧩 Chunk processing job failed: {exc}")

            scheduler.add_job(
                chunk_processing_job,
                trigger=IntervalTrigger(minutes=2),
                id='ChunkProcessingJob',
                name='Chunk Processing Job',
                replace_existing=True,
                max_instances=1,
                coalesce=True,
                misfire_grace_time=120
            )

            # Add effectificienty scheduler
            def record_daily_effectificienty_job():
                with app.app_context():
                    try:
                        from blockchain_models import UserEffectificienty
                        app.logger.info("🚀 Running Effectificienty job...")
                        # DISABLED: ensure_track_blockchain_snapshot removed to prevent SNAPSHOT mock data blocks
                        UserEffectificienty.record_daily_effectificienty()
                        app.logger.info("✅ Effectificienty recorded at %s", datetime.utcnow())
                    except Exception as e:
                        app.logger.exception(f"❌ Failed to record Effectificienty: {e}")

            def init_effectificienty_scheduler(scheduler, mode="daily"):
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

            effect_mode = app.config.get("EFFECTIFICIENTY_SCHEDULER_MODE", "daily")
            init_effectificienty_scheduler(scheduler, mode=effect_mode)

            # Catch-up if missing today (handle fresh database)
            try:
                from blockchain_models import UserEffectificienty
                from sqlalchemy import func
                today = datetime.utcnow().date()
                existing_entries = (
                    db.session.query(func.count(UserEffectificienty.id))
                    .filter(func.date(UserEffectificienty.timestamp) == today)
                    .scalar() or 0
                )
                if existing_entries == 0:
                    app.logger.info("🧮 Effectificienty missing for today – running catch-up job now.")
                    record_daily_effectificienty_job()
            except Exception as e:
                app.logger.warning(f"[Init] Effectificienty catch-up failed (fresh database?): {e}")

            scheduler.start()
            app.logger.info("🕒 APScheduler started successfully with LiveSessionViewerUpdateJob, ScoreboardRefreshJob, ChunkProcessingJob, and EffectificientyScheduler!")

            try:
                attach_log_stream()
                app.logger.info("🧩 MotorX live log stream initialized!")
            except Exception as e:
                app.logger.exception(f"⚠️ Failed to initialize MotorX live log stream: {e}")

    except Exception as e:
        # last-resort catch so the thread never kills the server
        app.logger.exception(f"[Init] Background services crashed: {e}")


_background_services_lock = threading.Lock()
_background_services_started = False


def start_background_services_once():
    global _background_services_started
    if _background_services_started:
        return
    if os.environ.get("MUSICCHAIN_SCHEDULER_AUTOSTART", "1") == "0":
        return
    with _background_services_lock:
        if _background_services_started:
            return
        t = threading.Thread(target=_init_background_services, name="MusicChainBackgroundServices", daemon=True)
        t.start()
        app._background_services_thread = t
        _background_services_started = True


if os.environ.get("WERKZEUG_RUN_MAIN") != "true":
    start_background_services_once()
