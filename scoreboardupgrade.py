from blockchain_models import _BlockModel as _BlockModel
def ensure_scoreboard_history_window(days=SCOREBOARD_HISTORY_WINDOW_DAYS):
    """
    Guarantee we have a continuous scoreboard history window for the last `days` days.
    Backfills missing dates if the scheduled job was down for a while.
    """
    if days <= 0:
        return {"backfilled": 0, "pruned": 0}

    _ensure_scoreboard_history_table()

    today = datetime.utcnow().date()
    latest_complete_day = today - timedelta(days=1)
    window_start = latest_complete_day - timedelta(days=days - 1)

    if window_start > latest_complete_day:
        return {"backfilled": 0, "pruned": 0}

    existing_rows = ScoreBoardHistory.query.filter(
        ScoreBoardHistory.date >= window_start,
        ScoreBoardHistory.date <= latest_complete_day
    ).all()
    existing_dates = {row.date for row in existing_rows}

    backfilled = 0
    for offset in range(days):
        day = window_start + timedelta(days=offset)
        if day > latest_complete_day or day in existing_dates:
            continue
        start = datetime.combine(day, datetime.min.time()).replace(tzinfo=timezone.utc)
        end = start + timedelta(days=1)
        totals = aggregate_daily_data(start, end)
        _upsert_scoreboard_history_entry(day, totals)
        backfilled += 1

    pruned = ScoreBoardHistory.query.filter(
        ScoreBoardHistory.date < window_start
    ).delete(synchronize_session=False)

    if backfilled or pruned:
        try:
            db.session.commit()
        except Exception as exc:
            db.session.rollback()
            logging.exception(f"❌ Failed to finalize scoreboard history window maintenance: {exc}")
            raise

    if backfilled or pruned:
        print(f"[🛠 SCOREBOARD HISTORY WINDOW] backfilled={backfilled}, pruned={pruned}")

    return {"backfilled": backfilled, "pruned": pruned}

# --- Utility functions ---
def get_today_bounds():
    now = datetime.now(timezone.utc)
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    end = start + timedelta(days=1)
    return start, end

def aggregate_daily_data(start, end, active_only=False):
    """Aggregate daily MusicChain stats."""
    # --- Active users ---
    user_query = db.session.query(User)
    if active_only:
        user_query = user_query.join(UserSession).filter(UserSession.active == True)

    logins = (
        user_query.filter(User.last_login >= start, User.last_login < end).count()
        if not active_only else user_query.count() or 0
    )

    # --- Blockchain interactions ---
    interactions = 0
    interaction_blocks = db.session.query(_BlockModel.data).filter(
        _BlockModel.block_type == "interactions",
        _BlockModel.timestamp >= start,
        _BlockModel.timestamp < end
    ).all()
    for (data,) in interaction_blocks:
        if not data:
            continue
        try:
            payload = json.loads(data)
            interactions += len(payload) if isinstance(payload, list) else 1
        except Exception:
            pass

    # --- Track uploads ---
    tracks = db.session.query(func.count(Track.id)).filter(
        Track.uploaded_at >= start,
        Track.uploaded_at < end
    ).scalar() or 0

    # --- Track playtime (from TransactionModel) ---
    track_playtime = db.session.query(
        func.coalesce(
            func.sum(
                cast(
                    func.json_extract(TransactionModel.data, '$.delta_playtime'),
                    Float
                )
            ),
            0.0
        )
    ).filter(
        TransactionModel.timestamp < end
    ).scalar() or 0.0

    # --- Live session interactions ---
    live_interactions = db.session.query(
        func.count(StreamInteraction.id)
    ).filter(
        StreamInteraction.timestamp >= start,
        StreamInteraction.timestamp < end
    ).scalar() or 0

    live_interaction_points = db.session.query(
        func.coalesce(func.sum(StreamInteraction.points), 0.0)
    ).filter(
        StreamInteraction.timestamp >= start,
        StreamInteraction.timestamp < end
    ).scalar() or 0.0

    interactions += int(live_interactions)

    # --- Live session logs (creation + watch) ---
    live_sessions_created = 0
    live_watch_seconds = 0.0
    live_watch_viewers = set()

    live_log_rows = db.session.query(
        MusicChainLog.reason,
        MusicChainLog.data
    ).filter(
        MusicChainLog.reason.in_([LIVE_SESSION_CREATE_REASON, LIVE_SESSION_WATCH_REASON]),
        MusicChainLog.timestamp >= start,
        MusicChainLog.timestamp < end
    ).all()

    for reason, data_json in live_log_rows:
        payload = {}
        if data_json:
            try:
                payload = json.loads(data_json)
            except Exception:
                payload = {}

        role = payload.get("role")
        if reason == LIVE_SESSION_CREATE_REASON and role == "creator":
            live_sessions_created += 1
        elif reason == LIVE_SESSION_WATCH_REASON and role == "viewer":
            seconds = float(payload.get("seconds") or 0.0)
            live_watch_seconds += seconds
            viewer_id = payload.get("user_id")
            if viewer_id:
                live_watch_viewers.add(viewer_id)

    session_listens_chain = 0
    session_playtime_chain = 0.0
    session_watchers_chain = set()

    live_interactions_chain = 0
    live_interaction_points_chain = 0.0

    session_blocks = db.session.query(_BlockModel.data).filter(
        func.lower(_BlockModel.block_type) == "live_session_watch",
        _BlockModel.timestamp >= start,
        _BlockModel.timestamp < end
    ).all()

    interaction_blocks = db.session.query(_BlockModel.data).filter(
        func.lower(_BlockModel.block_type) == "live_session_interaction",
        _BlockModel.timestamp >= start,
        _BlockModel.timestamp < end
    ).all()

    def _iter_block_transactions(data_blob):
        if not data_blob:
            return []
        try:
            block_payload = json.loads(data_blob)
        except Exception:
            return []

        if isinstance(block_payload, dict):
            transactions = block_payload.get("transactions") or []
        elif isinstance(block_payload, list):
            transactions = block_payload
        else:
            transactions = []

        if isinstance(transactions, dict):
            transactions = [transactions]

        return transactions if isinstance(transactions, list) else []

    for (data,) in session_blocks:
        for tx in _iter_block_transactions(data):
            try:
                seconds = float(tx.get("seconds_delta") or tx.get("seconds") or 0.0)
            except (TypeError, ValueError):
                seconds = 0.0
            session_playtime_chain += seconds
            session_listens_chain += 1

            watcher_id = tx.get("user_id") or tx.get("viewer_id")
            if watcher_id is not None:
                try:
                    session_watchers_chain.add(int(str(watcher_id)))
                except ValueError:
                    continue

    for (data,) in interaction_blocks:
        for tx in _iter_block_transactions(data):
            live_interactions_chain += 1
            try:
                live_interaction_points_chain += float(tx.get("sia_points") or tx.get("points") or 0.0)
            except (TypeError, ValueError):
                continue

    if session_playtime_chain > 0:
        live_watch_seconds = session_playtime_chain
    if session_watchers_chain:
        live_watch_viewers.update(session_watchers_chain)

    if live_interactions_chain > 0:
        live_interactions = live_interactions_chain
    if live_interaction_points_chain > 0:
        live_interaction_points = live_interaction_points_chain

    # --- AIA Exchange totals (TransactionModel + _BlockModel) ---
    aia_exchanges = 0
    aia_mccc = 0.0
    aia_fuel = 0.0
    aia_gas = 0.0

    # From TransactionModel
    aia_tx_rows = db.session.query(TransactionModel.data).filter(
        TransactionModel.tx_type.in_(["aia_exchange_viewer", "aia_exchange_creator"]),
        TransactionModel.timestamp < end
    ).all()

    for (data,) in aia_tx_rows:
        if not data:
            continue
        try:
            payload = json.loads(data)
            rewards = payload.get("rewards", {})
            aia_exchanges += 1
            aia_mccc += float(rewards.get("mccc", 0.0))
            aia_fuel += float(rewards.get("fuel", 0.0))
            aia_gas += float(rewards.get("gas", 0.0))
        except Exception as e:
            print(f"[⚠️ AIA TX parse error] {e}")

    # From _BlockModel (aia_exchange)
    aia_block_rows = db.session.query(_BlockModel.data).filter(
        func.lower(_BlockModel.block_type).like("aia_exchange%"),
        _BlockModel.timestamp >= start,
        _BlockModel.timestamp < end
    ).all()

    for (data,) in aia_block_rows:
        if not data:
            continue
        try:
            payload = json.loads(data)
            rewards = payload.get("rewards", {})
            aia_exchanges += 1
            aia_mccc += float(rewards.get("mccc", 0.0))
            aia_fuel += float(rewards.get("fuel", 0.0))
            aia_gas += float(rewards.get("gas", 0.0))
        except Exception as e:
            print(f"[⚠️ AIA Block parse error] {e}")

    aia_exchange_pairs = aia_exchanges / 2

    # --- Advertising Playtime (from TransactionModel) ---
    ad_playtime = db.session.query(
        func.coalesce(
            func.sum(
                cast(
                    func.json_extract(TransactionModel.data, '$.seconds_viewed'),
                    Float
                )
            ),
            0.0
        )
    ).filter(
        or_(
            func.lower(TransactionModel.tx_type).like("advertising%"),
            func.upper(TransactionModel.tx_type).like("ADVERTISING%")
        ),
        TransactionModel.timestamp < end
    ).scalar() or 0.0

    playtime_total = float(track_playtime or 0.0) + float(ad_playtime or 0.0) + float(live_watch_seconds or 0.0)

    # --- Other blockchain activities ---
    listens = db.session.query(func.count(_BlockModel.id)).filter(
        _BlockModel.block_type == "listenings",
        _BlockModel.timestamp >= start,
        _BlockModel.timestamp < end
    ).scalar() or 0

    # --- Ad views (AIA viewer activity) ---
    aia_views = db.session.query(func.count(AdvertisingView.id)).filter(
        AdvertisingView.timestamp >= start,
        AdvertisingView.timestamp < end
    ).scalar() or 0

    # Combine listens + AIA ad views as total “plays”
    total_listens = int(listens or 0) + int(aia_views or 0) + int(session_listens_chain or 0)

    trades = db.session.query(func.count(_BlockModel.id)).filter(
        _BlockModel.block_type == "trades",
        _BlockModel.timestamp >= start,
        _BlockModel.timestamp < end
    ).scalar() or 0

    claims = db.session.query(
        func.sum(
            case(
                (
                    _BlockModel.block_type == "daily_and_generation", 2
                ),
                (
                    _BlockModel.block_type.in_(["daily", "generation", "track"]), 1
                ),
                else_=0
            )
        )
    ).filter(
        _BlockModel.block_type.in_(
            ["daily", "generation", "daily_and_generation", "track"]
        ),
        _BlockModel.timestamp >= start,
        _BlockModel.timestamp < end
    ).scalar() or 0

    # --- Resource totals (MusicChainLog) ---
    excluded_log_reasons = ("advertising_fee_burn",)
    daily_resources_query = db.session.query(
        func.coalesce(func.sum(MusicChainLog.mccc_delta), 0),
        func.coalesce(func.sum(MusicChainLog.fuel_delta), 0),
        func.coalesce(func.sum(MusicChainLog.gas_delta), 0),
        func.coalesce(func.sum(MusicChainLog.itc_delta), 0),
    ).filter(
        MusicChainLog.timestamp >= start,
        MusicChainLog.timestamp < end
    )

    if excluded_log_reasons:
        daily_resources_query = daily_resources_query.filter(
            or_(
                MusicChainLog.reason.is_(None),
                ~MusicChainLog.reason.in_(excluded_log_reasons)
            )
        )

    mccc_total, fuel_total, gas_total, itc_total = daily_resources_query.one()

    # ✅ Include AIA exchange resources in totals
    mccc_total = float(mccc_total or 0.0) + float(aia_mccc or 0.0)
    fuel_total = float(fuel_total or 0.0) + float(aia_fuel or 0.0)
    gas_total = float(gas_total or 0.0) + float(aia_gas or 0.0)
    itc_total = float(itc_total or 0.0)

    # --- Debug print ---
    print(
        f"🧱 Daily block {start}–{end} → Logins={logins}, Interactions={interactions}, "
        f"AIA_Exchanges={aia_exchange_pairs:.0f}, "
        f"TrackPlaytime={track_playtime:.2f}, AdPlaytime={ad_playtime:.2f}, "
        f"LivePlaytime={live_watch_seconds:.2f}, SessionPlaytime={session_playtime_chain:.2f}, TotalPlaytime={playtime_total:.2f}, "
        f"LiveSessions={live_sessions_created}, LiveInteractions={live_interactions}, SessionListens={session_listens_chain}, "
        f"LivePoints={live_interaction_points:.2f}, "
        f"MCCC={mccc_total:.6f} (+AIA {aia_mccc:.6f}), "
        f"Fuel={fuel_total:.6f} (+AIA {aia_fuel:.6f}), "
        f"Gas={gas_total:.6f} (+AIA {aia_gas:.6f}), "
        f"ITC={itc_total:.6f}"
    )

    # --- Return summary ---
    return {
        "logins": int(logins),
        "tracks": int(tracks),
        "interactions": int(interactions),
        "aia_exchanges": int(aia_exchange_pairs),
        "playtime": float(playtime_total),
        "playtime_tracks": float(track_playtime),
        "playtime_ads": float(ad_playtime),
        "playtime_live": float(live_watch_seconds),
        "session_playtime": float(session_playtime_chain),
        "aia_views": int(aia_views),
        "listens": int(total_listens),   # 👈 replaced with combined total
        "listens_music": int(listens),
        "session_listens": int(session_listens_chain),
        "listens_sessions": int(session_listens_chain),
        "trades": int(trades),
        "claims": int(claims),
        "fuel": float(fuel_total),
        "gas": float(gas_total),
        "mccc": float(mccc_total),
        "aia_mccc": float(aia_mccc),
        "aia_fuel": float(aia_fuel),
        "aia_gas": float(aia_gas),
        "itc": round(float(itc_total), 10),
        "live_sessions": int(live_sessions_created),
        "live_interactions": int(live_interactions),
        "live_points": float(live_interaction_points),
        "live_watch_seconds": float(live_watch_seconds),
        "live_watch_viewers": int(len(live_watch_viewers)),
        "live_watchers": int(len(live_watch_viewers)),
    }


# --- Inject scoreboard globally for templates ---
@app.context_processor
def inject_scoreboard_data():
    try:
        start, end = get_today_bounds()
        scoreboard = aggregate_daily_data(start, end)
        # Make sure all keys exist
        for k in [
            "logins", "tracks", "interactions", "playtime", "playtime_tracks",
            "playtime_ads", "playtime_live", "session_playtime",
            "listens", "listens_music", "session_listens", "listens_sessions",
            "trades", "claims", "fuel", "gas", "mccc", "itc",
            "live_sessions", "live_interactions", "live_points",
            "live_watch_seconds", "live_watch_viewers", "live_watchers",
            "aia_exchanges", "aia_views", "aia_mccc", "aia_fuel", "aia_gas"
        ]:
            if k not in scoreboard:
                scoreboard[k] = 0
    except Exception:
        scoreboard = {
            "logins": 0,
            "tracks": 0,
            "interactions": 0,
            "playtime": 0.0,
            "playtime_tracks": 0.0,
            "playtime_ads": 0.0,
            "playtime_live": 0.0,
            "session_playtime": 0.0,
            "listens": 0,
            "listens_music": 0,
            "session_listens": 0,
            "listens_sessions": 0,
            "trades": 0,
            "claims": 0,
            "fuel": 0.0,
            "gas": 0.0,
            "mccc": 0.0,
            "itc": 0,
            "live_sessions": 0,
            "live_interactions": 0,
            "live_points": 0.0,
            "live_watch_seconds": 0.0,
            "live_watch_viewers": 0,
            "live_watchers": 0,
            "aia_exchanges": 0,
            "aia_views": 0,
            "aia_mccc": 0.0,
            "aia_fuel": 0.0,
            "aia_gas": 0.0,
        }
    return dict(scoreboard=scoreboard)

# --- Scheduler jobs ---
def refresh_scoreboard_job():
    """Aggregate daily data and push results to logs + MotorX stream."""
    with app.app_context():
        try:
            start, end = get_today_bounds()
            scoreboard = aggregate_daily_data(start, end)

            current_app.logger.info(f"[✅ SCOREBOARD UPDATED] {scoreboard}")
            print(f"[✅ SCOREBOARD UPDATED] {scoreboard}")
            log_track_event(
                "scoreboard.refresh",
                window_start=start.isoformat(),
                window_end=end.isoformat(),
                totals=scoreboard
            )

        except Exception as e:
            err = f"❌ [Scheduler] Scoreboard update failed: {e}"
            current_app.logger.exception(err)
            print(err)
            log_track_event("scoreboard.refresh.error", error=str(e))

def write_daily_scoreboard_to_db(target_date=None, enforce_window=True):
    """
    Persist the scoreboard snapshot for a given UTC day (defaults to today).
    Ensures only a single row per date and keeps the rolling 31-day history.
    """
    _ensure_scoreboard_history_table()

    if target_date is None:
        start, end = get_today_bounds()
        target_date = start.date()
    else:
        start = datetime.combine(target_date, datetime.min.time()).replace(tzinfo=timezone.utc)
        end = start + timedelta(days=1)

    totals = aggregate_daily_data(start, end)

    try:
        entry, created = _upsert_scoreboard_history_entry(target_date, totals)
        db.session.flush()  # ensure INSERT/UPDATE before pruning

        pruned = 0
        if enforce_window and SCOREBOARD_HISTORY_WINDOW_DAYS > 0:
            cutoff = target_date - timedelta(days=SCOREBOARD_HISTORY_WINDOW_DAYS - 1)
            pruned = ScoreBoardHistory.query.filter(
                ScoreBoardHistory.date < cutoff
            ).delete(synchronize_session=False)

        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        logging.exception(f"❌ Failed to persist scoreboard snapshot for {target_date}: {exc}")
        raise

    status = "created" if created else "updated"
    print(f"[🌞 SCOREBOARD SNAPSHOT {status.upper()} FOR {target_date}]")
    if pruned:
        print(f"[🧹 SCOREBOARD HISTORY PRUNED] Removed {pruned} rows older than {cutoff}")

    log_track_event(
        "scoreboard.daily.save",
        date=target_date.isoformat(),
        totals=totals,
        status=status,
        pruned=pruned,
    )

    # Attach metadata so callers can introspect without recomputing
    totals_meta = dict(totals)
    totals_meta["_meta"] = {"status": status, "pruned_rows": pruned}
    return totals_meta

# --- Fill missing days ---
def fill_missing_days(history_data, days=31):
    today = datetime.utcnow().date()
    all_dates = [(today - timedelta(days=i)).strftime('%Y-%m-%d') for i in reversed(range(days))]
    data_dict = {entry['date']: entry for entry in history_data}
    filled = []
    for d in all_dates:
        filled.append(data_dict.get(d, {
            "date": d,
            "logins": 0,
            "interactions": 0,
            "playtime": 0,
            "playtime_tracks": 0,
            "playtime_ads": 0,
            "playtime_live": 0,
            "session_playtime": 0,
            "live_watch_seconds": 0,
            "fuel": 0,
            "gas": 0,
            "mccc": 0,
            "itc": 0,
            "trades": 0,
            "tracks": 0,
            "claims": 0,
            "aia_views": 0,
            "aia_mccc": 0,
            "aia_fuel": 0,
            "aia_gas": 0,
            "aia_exchanges": 0,
            "live_sessions": 0,
            "live_interactions": 0,
            "live_watchers": 0,
            "live_watch_viewers": 0,
            "live_points": 0,
            "session_listens": 0,
            "listens_sessions": 0
        }))
    return filled


def build_insights_diary(user, days: int = 31):
    """Compile per-day metrics, resources, playtime and counterparties for a user."""
    days = max(1, min(int(days or 1), 90))
    today = datetime.utcnow().date()
    start_day = today - timedelta(days=days - 1)
    start_dt = datetime.combine(start_day, datetime.min.time())
    end_dt = start_dt + timedelta(days=days)

    diary_rows = []

    outbound_map = defaultdict(lambda: {
        "pia": 0.0,
        "tia": 0.0,
        "playtime_tracks": 0.0,
        "playtime_ads": 0.0,
        "playtime_live": 0.0,
        "sia_points": 0.0,
        "aia_points": 0.0,
    })
    inbound_map = defaultdict(lambda: {
        "pia": 0.0,
        "tia": 0.0,
        "playtime_tracks": 0.0,
        "playtime_ads": 0.0,
        "playtime_live": 0.0,
        "sia_points": 0.0,
        "aia_points": 0.0,
    })

    activist_resources = {"mccc": 0.0, "fuel": 0.0, "gas": 0.0, "itc": 0.0}
    passivist_resources = {"mccc": 0.0, "fuel": 0.0, "gas": 0.0, "itc": 0.0}

    for offset in range(days):
        day = start_day + timedelta(days=offset)
        day_start = datetime.combine(day, datetime.min.time())
        day_end = day_start + timedelta(days=1)

        logs = (
            MusicChainLog.query
            .filter(MusicChainLog.user_id == user.id)
            .filter(MusicChainLog.timestamp >= day_start, MusicChainLog.timestamp < day_end)
            .all()
        )

        resource_day = {k: 0.0 for k in ("mccc", "fuel", "gas", "itc")}
        day_activist = {k: 0.0 for k in ("mccc", "fuel", "gas", "itc")}
        day_activist_gain = {k: 0.0 for k in ("mccc", "fuel", "gas", "itc")}
        day_activist_loss = {k: 0.0 for k in ("mccc", "fuel", "gas", "itc")}
        day_passivist = {k: 0.0 for k in ("mccc", "fuel", "gas", "itc")}
        day_passivist_gain = {k: 0.0 for k in ("mccc", "fuel", "gas", "itc")}
        day_passivist_loss = {k: 0.0 for k in ("mccc", "fuel", "gas", "itc")}
        live_playtime_out = 0.0

        for log in logs:
            mccc_delta = float(log.mccc_delta or 0.0)
            fuel_delta = float(log.fuel_delta or 0.0)
            gas_delta = float(log.gas_delta or 0.0)
            itc_delta = float(log.itc_delta or 0.0)

            resource_day["mccc"] += mccc_delta
            resource_day["fuel"] += fuel_delta
            resource_day["gas"] += gas_delta
            resource_day["itc"] += itc_delta

            if mccc_delta >= 0:
                passivist_resources["mccc"] += mccc_delta
                day_passivist["mccc"] += mccc_delta
                day_passivist_gain["mccc"] += mccc_delta
            else:
                activist_resources["mccc"] += mccc_delta
                day_activist["mccc"] += mccc_delta
                day_activist_loss["mccc"] += mccc_delta

            if fuel_delta >= 0:
                passivist_resources["fuel"] += fuel_delta
                day_passivist["fuel"] += fuel_delta
                day_passivist_gain["fuel"] += fuel_delta
            else:
                activist_resources["fuel"] += fuel_delta
                day_activist["fuel"] += fuel_delta
                day_activist_loss["fuel"] += fuel_delta

            if gas_delta >= 0:
                passivist_resources["gas"] += gas_delta
                day_passivist["gas"] += gas_delta
                day_passivist_gain["gas"] += gas_delta
            else:
                activist_resources["gas"] += gas_delta
                day_activist["gas"] += gas_delta
                day_activist_loss["gas"] += gas_delta

            if itc_delta >= 0:
                passivist_resources["itc"] += itc_delta
                day_passivist["itc"] += itc_delta
                day_passivist_gain["itc"] += itc_delta
            else:
                activist_resources["itc"] += itc_delta
                day_activist["itc"] += itc_delta
                day_activist_loss["itc"] += itc_delta

            if not log.data:
                continue
            try:
                payload = json.loads(log.data)
            except (TypeError, ValueError):
                continue

            if log.reason == LIVE_SESSION_WATCH_REASON:
                role = (payload.get("role") or "").lower()
                seconds = float(payload.get("seconds") or 0.0)
                if role == "viewer":
                    host_id = payload.get("host_id")
                    if host_id and host_id != user.id:
                        outbound_map[int(host_id)]["playtime_live"] += seconds
                    live_playtime_out += seconds
                elif role == "host":
                    viewer_id = payload.get("viewer_id")
                    if viewer_id and viewer_id != user.id:
                        inbound_map[int(viewer_id)]["playtime_live"] += seconds

        track_playtime = db.session.query(
            func.coalesce(
                func.sum(
                    cast(func.json_extract(TransactionModel.data, '$.delta_playtime'), Float)
                ),
                0.0
            )
        ).filter(
            TransactionModel.timestamp < day_end,
        ).scalar() or 0.0

        ads_playtime = db.session.query(
            func.coalesce(func.sum(AdvertisingView.seconds_viewed), 0.0)
        ).filter(
            AdvertisingView.user_id == user.id,
            AdvertisingView.timestamp >= day_start,
            AdvertisingView.timestamp < day_end
        ).scalar() or 0.0

        pia_sent = db.session.query(
            func.coalesce(func.sum(PInteraction.pinteraction_count), 0)
        ).filter(
            PInteraction.user_id == user.id,
            PInteraction.timestamp >= day_start,
            PInteraction.timestamp < day_end
        ).scalar() or 0

        pia_received = db.session.query(
            func.coalesce(func.sum(PInteraction.pinteraction_count), 0)
        ).filter(
            PInteraction.target_user_id == user.id,
            PInteraction.timestamp >= day_start,
            PInteraction.timestamp < day_end
        ).scalar() or 0

        tia_sent = db.session.query(func.count(TInteraction.id)).filter(
            TInteraction.user_id == user.id,
            TInteraction.timestamp >= day_start,
            TInteraction.timestamp < day_end
        ).scalar() or 0

        tia_received = db.session.query(func.count(TInteraction.id)).filter(
            TInteraction.track_owner_id == user.id,
            TInteraction.timestamp >= day_start,
            TInteraction.timestamp < day_end
        ).scalar() or 0

        sia_points_viewer = db.session.query(
            func.coalesce(func.sum(StreamInteraction.points), 0.0)
        ).filter(
            StreamInteraction.user_id == user.id,
            StreamInteraction.timestamp >= day_start,
            StreamInteraction.timestamp < day_end
        ).scalar() or 0.0

        aia_points_viewer = db.session.query(
            func.coalesce(func.sum(AdvertisingView.aia_points), 0.0)
        ).filter(
            AdvertisingView.user_id == user.id,
            AdvertisingView.timestamp >= day_start,
            AdvertisingView.timestamp < day_end
        ).scalar() or 0.0

        diary_rows.append({
            "date": day.strftime('%Y-%m-%d'),
            "resources": {k: float(v) for k, v in resource_day.items()},
            "activist": {k: float(day_activist[k]) for k in ("mccc", "fuel", "gas", "itc")},
            "activist_gains": {k: float(day_activist_gain[k]) for k in ("mccc", "fuel", "gas", "itc")},
            "activist_losses": {k: float(day_activist_loss[k]) for k in ("mccc", "fuel", "gas", "itc")},
            "passivist": {k: float(day_passivist[k]) for k in ("mccc", "fuel", "gas", "itc")},
            "passivist_gains": {k: float(day_passivist_gain[k]) for k in ("mccc", "fuel", "gas", "itc")},
            "passivist_losses": {k: float(day_passivist_loss[k]) for k in ("mccc", "fuel", "gas", "itc")},

            "playtime": {
                "tracks": float(track_playtime or 0.0),
                "ads": float(ads_playtime or 0.0),
                "live": float(live_playtime_out or 0.0),
            },
            "interactions": {
                "pia_sent": int(pia_sent or 0),
                "pia_received": int(pia_received or 0),
                "tia_sent": int(tia_sent or 0),
                "tia_received": int(tia_received or 0),
                "sia_points": float(sia_points_viewer or 0.0),
                "aia_points": float(aia_points_viewer or 0.0),
            }
        })

    def add_metric(container, counterpart_id, key, amount):
        if not counterpart_id or counterpart_id == user.id:
            return
        container[int(counterpart_id)][key] += float(amount or 0.0)

    # Outbound counterpart data
    for cp, value in db.session.query(
        PInteraction.target_user_id,
        func.coalesce(func.sum(PInteraction.pinteraction_count), 0)
    ).filter(
        PInteraction.user_id == user.id,
        PInteraction.timestamp >= start_dt,
        PInteraction.timestamp < end_dt
    ).group_by(PInteraction.target_user_id):
        add_metric(outbound_map, cp, "pia", value)

    for cp, value in db.session.query(
        PInteraction.user_id,
        func.coalesce(func.sum(PInteraction.pinteraction_count), 0)
    ).filter(
        PInteraction.target_user_id == user.id,
        PInteraction.timestamp >= start_dt,
        PInteraction.timestamp < end_dt
    ).group_by(PInteraction.user_id):
        add_metric(inbound_map, cp, "pia", value)

    for cp, value in db.session.query(
        TInteraction.track_owner_id,
        func.count(TInteraction.id)
    ).filter(
        TInteraction.user_id == user.id,
        TInteraction.timestamp >= start_dt,
        TInteraction.timestamp < end_dt
    ).group_by(TInteraction.track_owner_id):
        add_metric(outbound_map, cp, "tia", value)

    for cp, value in db.session.query(
        TInteraction.user_id,
        func.count(TInteraction.id)
    ).filter(
        TInteraction.track_owner_id == user.id,
        TInteraction.timestamp >= start_dt,
        TInteraction.timestamp < end_dt
    ).group_by(TInteraction.user_id):
        add_metric(inbound_map, cp, "tia", value)

    listener_id_expr = cast(func.json_extract(TransactionModel.data, '$.listener_id'), Integer)
    creator_id_expr = cast(func.json_extract(TransactionModel.data, '$.creator_id'), Integer)
    delta_playtime_expr = cast(func.json_extract(TransactionModel.data, '$.delta_playtime'), Float)

    outbound_playtime_rows = db.session.query(
        creator_id_expr,
        func.coalesce(func.sum(delta_playtime_expr), 0.0)
    ).filter(
        TransactionModel.timestamp < end_dt,
        listener_id_expr == user.id
    ).group_by(creator_id_expr).all()

    for cp, value in outbound_playtime_rows:
        add_metric(outbound_map, cp, "playtime_tracks", value)

    inbound_playtime_rows = db.session.query(
        listener_id_expr,
        func.coalesce(func.sum(delta_playtime_expr), 0.0)
    ).filter(
        TransactionModel.timestamp < end_dt,
        creator_id_expr == user.id
    ).group_by(listener_id_expr).all()

    for cp, value in inbound_playtime_rows:
        add_metric(inbound_map, cp, "playtime_tracks", value)

    ad_view_base = db.session.query(
        AdvertisingView,
        AdvertisingCampaign,
        Advertiser
    ).join(AdvertisingCampaign, AdvertisingCampaign.id == AdvertisingView.campaign_id)

    for cp, seconds, points in ad_view_base.join(Advertiser, Advertiser.id == AdvertisingCampaign.advertiser_id).with_entities(
        Advertiser.user_id,
        func.coalesce(func.sum(AdvertisingView.seconds_viewed), 0.0),
        func.coalesce(func.sum(AdvertisingView.aia_points), 0.0)
    ).filter(
        AdvertisingView.user_id == user.id,
        AdvertisingView.timestamp >= start_dt,
        AdvertisingView.timestamp < end_dt
    ).group_by(Advertiser.user_id):
        add_metric(outbound_map, cp, "playtime_ads", seconds)
        add_metric(outbound_map, cp, "aia_points", points)

    for cp, seconds, points in ad_view_base.join(Advertiser, Advertiser.id == AdvertisingCampaign.advertiser_id).with_entities(
        AdvertisingView.user_id,
        func.coalesce(func.sum(AdvertisingView.seconds_viewed), 0.0),
        func.coalesce(func.sum(AdvertisingView.aia_points), 0.0)
    ).filter(
        Advertiser.user_id == user.id,
        AdvertisingView.timestamp >= start_dt,
        AdvertisingView.timestamp < end_dt
    ).group_by(AdvertisingView.user_id):
        add_metric(inbound_map, cp, "playtime_ads", seconds)
        add_metric(inbound_map, cp, "aia_points", points)

    for cp, points in db.session.query(
        LiveSession.host_id,
        func.coalesce(func.sum(StreamInteraction.points), 0.0)
    ).join(LiveSession, LiveSession.id == StreamInteraction.session_id).filter(
        StreamInteraction.user_id == user.id,
        StreamInteraction.timestamp >= start_dt,
        StreamInteraction.timestamp < end_dt
    ).group_by(LiveSession.host_id):
        add_metric(outbound_map, cp, "sia_points", points)

    for cp, points in db.session.query(
        StreamInteraction.user_id,
        func.coalesce(func.sum(StreamInteraction.points), 0.0)
    ).join(LiveSession, LiveSession.id == StreamInteraction.session_id).filter(
        LiveSession.host_id == user.id,
        StreamInteraction.timestamp >= start_dt,
        StreamInteraction.timestamp < end_dt
    ).group_by(StreamInteraction.user_id):
        add_metric(inbound_map, cp, "sia_points", points)

    all_counterparty_ids = set(outbound_map.keys()) | set(inbound_map.keys())
    counterparty_map = {}
    if all_counterparty_ids:
        counterparty_map = {
            int(uid): uname
            for uid, uname in db.session.query(User.id, User.username)
            .filter(User.id.in_(all_counterparty_ids))
            .all()
        }

    def convert_counterparts(container):
        entries = []
        for uid, metrics in container.items():
            if uid == user.id:
                continue
            entry = dict(metrics)
            entry["user_id"] = uid
            entry["username"] = counterparty_map.get(uid, f"User #{uid}")
            entry["score"] = (
                entry.get("pia", 0.0) +
                entry.get("tia", 0.0) +
                entry.get("playtime_tracks", 0.0) / 60.0 +
                entry.get("playtime_ads", 0.0) / 60.0 +
                entry.get("playtime_live", 0.0) / 60.0 +
                entry.get("sia_points", 0.0) +
                entry.get("aia_points", 0.0) / 10.0
            )
            entries.append(entry)
        entries.sort(key=lambda item: item.get("score", 0.0), reverse=True)
        return entries[:13]

    leaderboards = {
        "outbound": convert_counterparts(outbound_map),
        "inbound": convert_counterparts(inbound_map),
        "resources": {
            "activist": activist_resources,
            "passivist": passivist_resources,
        },
    }

    playtime_totals = diary_rows[-1]["playtime"] if diary_rows else {"tracks": 0.0, "ads": 0.0, "live": 0.0}

    return {
        "rows": diary_rows,
        "leaderboards": leaderboards,
        "playtime_totals": playtime_totals,
    }


def _record_pending_live_watch(event_payload: dict):
    """
    Buffer live-session watch events inside the viewer's session so we can
    commit them once the viewer stops watching (or the host ends the session).
    """
    if not event_payload or "session_id" not in event_payload:
        return

    pending = session.get("live_watch_pending", {})
    session_key = str(event_payload["session_id"])
    pending.setdefault(session_key, []).append(event_payload)
    session["live_watch_pending"] = pending
    session.modified = True


def _flush_pending_live_watch(session_id: int):
    """
    Emit any buffered live-session watch events to the pentapool + blockchain.
    """
    pending = session.get("live_watch_pending", {})
    session_key = str(session_id)
    events = pending.pop(session_key, [])
    if pending:
        session["live_watch_pending"] = pending
    else:
        session.pop("live_watch_pending", None)
    session.modified = True

    # We only commit buffered watch data if the session is still active. This ensures
    # that paused/abandoned views of ended sessions do not finalize additional blocks.
    if not events:
        return

    pentapool_channel = ensure_live_session_pentapool()
    for payload in events:
        if isinstance(pentapool_channel, list):
            pentapool_channel.append(payload)
        try:
            store_pentablock(payload)
        except Exception as exc:
            current_app.logger.exception("⚠️ Failed to store buffered live session watch block: %s", exc)

# --- Celery 31-day progression task ---
@celery.task(name="compute_31day_progression")
def compute_31day_progression():
    with app.app_context():
        print("🧮 Computing blockchain-based 31-day progression…")
        # Step 1: save today's scoreboard
        write_daily_scoreboard_to_db()

        # Step 2: compute 31-day progression
        progression = []
        today = datetime.utcnow().date()
        start_date = today - timedelta(days=30)

        for i in range(31):
            day = start_date + timedelta(days=i)
            start = datetime.combine(day, datetime.min.time()).replace(tzinfo=timezone.utc)
            end = start + timedelta(days=1)

            data = aggregate_daily_data(start, end)
            data['date'] = day.isoformat()
            progression.append(data)

        # Step 3: save JSON
        os.makedirs("data", exist_ok=True)
        with open("data/progression_31days.json", "w") as f:
            json.dump(progression, f, indent=2)

        print(f"✅ Blockchain-based 31-day progression updated ({today})")
        return "done"

# --- CLI command ---
@app.cli.command("compute_31day_progression")
@with_appcontext
def compute_31day_progression_command():
    try:
        print("🚀 Triggering 31-day progression task...")
        result = compute_31day_progression.apply_async()
        print(f"Task ID: {result.id}")
        print("Task triggered successfully!")
    except Exception as e:
        print("❌ Error triggering task:", e)
