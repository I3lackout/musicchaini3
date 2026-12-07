from protocol_compliance import (
    integer_arithmetic, unicode_normalizer, canonical_cbor, blake3_hasher,
    conservation_enforcer, DeterministicError
)

@app.route("/cash/", methods=["GET", "POST"])
@login_required
def cash():
    title = "MusicChain - Cash"
    user = current_user
    now = datetime.utcnow()
    messages = []

    # --- constants (use single source of truth) ---
    CLAIM_COOLDOWN_LOCAL = CLAIM_COOLDOWN if "CLAIM_COOLDOWN" in globals() else timedelta(hours=24)
    GENERATION_INTERVAL_LOCAL = GENERATION_INTERVAL if "GENERATION_INTERVAL" in globals() else timedelta(days=3)

    # --- Tier & multipliers ---
    VALID_TIERS = {"Iron", "Bronze", "Silver", "Gold", "Platinum", "Emerald", "Diamond", "Saphir", "Pearl"}
    tier_name = (user.badge or "").replace("-User", "")
    if tier_name not in VALID_TIERS:
        tier_name = "Iron"

    # Use integer multipliers (scaled by 100 to maintain precision)
    TIER_MULTIPLIERS = {
        "Iron":     (100, 100, 100, 100, 100),
        "Bronze":   (130, 150, 150, 130, 250),
        "Silver":   (170, 200, 200, 170, 375),
        "Gold":     (250, 300, 300, 250, 510),
        "Platinum": (310, 350, 350, 310, 730),
        "Emerald":  (390, 400, 400, 390, 1030),
        "Diamond":  (450, 500, 500, 450, 1430),
        "Saphir":   (520, 550, 550, 520, 1930),
        "Pearl":    (610, 650, 650, 630, 2500),
    }
    mccc_mult, pia_mult, tia_mult, fuel_mult, gas_mult = TIER_MULTIPLIERS.get(tier_name, TIER_MULTIPLIERS["Iron"])

    # --- Base rewards (scaled integers for protocol compliance) ---
    SCALE_FACTOR = 1000000  # Scale to maintain precision
    
    DAILY_McCC_AMOUNT = 10000  # 0.01 * SCALE_FACTOR
    DAILY_PIA_AMOUNT = 2000000  # 2 * SCALE_FACTOR
    DAILY_TIA_AMOUNT = 2000000  # 2 * SCALE_FACTOR
    DAILY_FUEL_AMOUNT = 20000  # 0.02 * SCALE_FACTOR
    DAILY_GAS_AMOUNT = 33300  # 0.0333 * SCALE_FACTOR

    McCC_PER_GEN = 43100  # 0.0431 * SCALE_FACTOR
    PINTERACTIONS_PER_GEN = 4000000  # 4 * SCALE_FACTOR
    TINTERACTIONS_PER_GEN = 6000000  # 6 * SCALE_FACTOR
    FUEL_PER_GEN = 30000  # 0.03 * SCALE_FACTOR
    GAS_PER_GEN = 60000  # 0.06 * SCALE_FACTOR

    # ---- compute daily (per-day) amounts with tier multipliers ----
    # Use integer arithmetic with overflow protection
    mccc_mult_scaled, pia_mult_scaled, tia_mult_scaled, fuel_mult_scaled, gas_mult_scaled = TIER_MULTIPLIERS.get(tier_name, TIER_MULTIPLIERS["Iron"])
    
    # Calculate daily amounts with protocol compliance
    daily_mccc_result = integer_arithmetic.safe_mul_u64(DAILY_McCC_AMOUNT, mccc_mult_scaled)
    daily_pia_result = integer_arithmetic.safe_mul_u64(DAILY_PIA_AMOUNT, pia_mult_scaled)
    daily_tia_result = integer_arithmetic.safe_mul_u64(DAILY_TIA_AMOUNT, tia_mult_scaled)
    daily_fuel_result = integer_arithmetic.safe_mul_u64(DAILY_FUEL_AMOUNT, fuel_mult_scaled)
    daily_gas_result = integer_arithmetic.safe_mul_u64(DAILY_GAS_AMOUNT, gas_mult_scaled)
    
    # Scale back down for display (divide by SCALE_FACTOR * 100)
    DISPLAY_SCALE = SCALE_FACTOR * 100
    
    if (daily_mccc_result.success and daily_pia_result.success and 
        daily_tia_result.success and daily_fuel_result.success and daily_gas_result.success):
        
        daily_mccc = daily_mccc_result.data // DISPLAY_SCALE
        daily_pia = daily_pia_result.data // DISPLAY_SCALE
        daily_tia = daily_tia_result.data // DISPLAY_SCALE
        daily_fuel = daily_fuel_result.data // DISPLAY_SCALE
        daily_gas = daily_gas_result.data // DISPLAY_SCALE
    else:
        # Fallback to zero if overflow occurs
        daily_mccc = daily_pia = daily_tia = daily_fuel = daily_gas = 0

    # ---- compute base 3-day generation (per-gen * tier multiplier) ----
    base_three_day_mccc = McCC_PER_GEN * mccc_mult
    base_three_day_pia = PINTERACTIONS_PER_GEN * pia_mult
    base_three_day_tia = TINTERACTIONS_PER_GEN * tia_mult
    base_three_day_fuel = FUEL_PER_GEN * fuel_mult
    base_three_day_gas = GAS_PER_GEN * gas_mult

    # Apply holding stacks to McCC generation amount (returns base when no stacks)
    try:
        stacked = user.apply_holding_stacks(base=base_three_day_mccc)
        three_day_mccc = float(stacked if stacked is not None else base_three_day_mccc)
    except Exception:
        three_day_mccc = float(base_three_day_mccc)

    three_day_pia = base_three_day_pia
    three_day_tia = base_three_day_tia
    three_day_fuel = base_three_day_fuel
    three_day_gas = base_three_day_gas

    # ---- combined totals (3 * daily) + 3-day generation ----
    combined_mccc = daily_mccc * 3 + three_day_mccc
    combined_fuel = daily_fuel * 3 + three_day_fuel
    combined_gas = daily_gas * 3 + three_day_gas

    # ---- attach to user for templates (no DB commit needed) ----
    user.amount_mccc_day = daily_mccc
    user.amount_fuel_day = daily_fuel
    user.amount_gas_day = daily_gas

    user.amount_mccc_3_days = three_day_mccc
    user.amount_fuel_3_days = three_day_fuel
    user.amount_gas_3_days = three_day_gas

    user.amount_mccc_combined_3d = combined_mccc
    user.amount_fuel_combined_3d = combined_fuel
    user.amount_gas_combined_3d = combined_gas

    # --- eligibility helpers (single canonical field names) ---
    def can_claim_daily(u):
        if u.last_daily_claim is None:
            return True
        return (datetime.utcnow() - u.last_daily_claim) >= CLAIM_COOLDOWN_LOCAL

    def can_claim_3day(u):
        # unified: last_generation_time is the only source of truth
        if u.last_generation_time is None:
            return True
        return (datetime.utcnow() - u.last_generation_time) >= GENERATION_INTERVAL_LOCAL

    eligible_daily = can_claim_daily(user)
    eligible_3day = can_claim_3day(user)

    # --- cooldown messages (safe for None timestamps) ---
    if eligible_daily:
        messages.append('🎉 <a href="/cash" style="color: inherit; text-decoration: underline; font-weight: bold;" title="Go to Cash & Claim">Daily Claim available now</a>')
    else:
        seconds_left = max(((user.last_daily_claim + CLAIM_COOLDOWN_LOCAL) - now).total_seconds(), 0)
        messages.append(f"⏳ Daily Claim available in {int(seconds_left // 60)} minutes.")
        app.logger.info(
            "[CashClaim] Daily claim NOT eligible, cooldown %s seconds left for user %s",
            int(seconds_left), user.id
        )

    if eligible_3day:
        messages.append('🎉 <a href="/cash" style="color: inherit; text-decoration: underline; font-weight: bold;" title="Go to Cash & Claim">3-Day Generation available now</a>')
    else:
        seconds_left = max(((user.last_generation_time + GENERATION_INTERVAL_LOCAL) - now).total_seconds(), 0)
        messages.append(f"⏳ 3-Day Generation available in {int(seconds_left // 3600)} hours.")
        app.logger.info(
            "[CashClaim] 3-Day generation NOT eligible, cooldown %s seconds left for user %s",
            int(seconds_left), user.id
        )

    # --- logging ---
    log_track_event(
        "cash.view",
        user_id=user.id,
        tier=user.badge,
        last_daily=str(getattr(user, "last_daily_claim", None)),
        last_generation=str(getattr(user, "last_generation_time", None)),
        eligible_daily=eligible_daily,
        eligible_3day=eligible_3day,
    )

    # --- Handle transfer of freebies ---
    if request.method == "POST" and "transfer_freebies" in request.form:
        if user.transfer_freebies():
            flash("🎉 Freebies successfully transferred!", "success")
            log_track_event("cash.transfer_freebies.success", user_id=user.id)
        else:
            log_track_event("cash.transfer_freebies.failed", user_id=user.id)
            return redirect(url_for("cash"))

    # --- Claimed/Generated totals (fix tx_type filter) ---
    def calculate_claimed_and_generated(u):
        totals = (
            db.session.query(TransactionModel.data, func.sum(TransactionModel.amount))
            .filter(TransactionModel.user_id == u.id)
            .filter(TransactionModel.tx_type.like("reward%"))
            .group_by(TransactionModel.data)
            .all()
        )
        claimed_totals = {}
        generated_totals = {}
        for data, amount in totals:
            if data == "claimed":
                claimed_totals[data] = amount
            elif data == "generated":
                generated_totals[data] = amount
        return claimed_totals, generated_totals

    claimed_total, generated_total = calculate_claimed_and_generated(user)

    # --- playtime derived (unchanged) ---
    given_playtime = (
        db.session.query(db.func.sum(UserListening.playtime))
        .join(Track)
        .filter(Track.user_id != user.id)
        .scalar()
        or 0
    )
    received_playtime = (
        db.session.query(func.sum(Track.playtime))
        .filter_by(user_id=user.id)
        .scalar()
        or 0
    )

    listening_mccc = round(received_playtime * 0.00000000361, 10)
    listening_fuel = round(received_playtime * 0.0000000045313, 10)
    listening_gas = round(received_playtime * -0.0000000131, 10)
    listened_mccc = round(given_playtime * 0.0000003521316, 10)
    listened_fuel = round(given_playtime * -0.0000007, 10)
    listened_gas = round(given_playtime * 0.0000003, 10)

    user_data = {
        "mccc_balance": user.mccc_balance,
        "itc_balance": user.itc_balance,
        "balance": user.money_balance,
        "pinteraction_balance": user.pinteraction_balance,
        "tinteraction_balance": user.tinteraction_balance,
        "fuel_balance": user.fuel_balance,
        "gas_balance": user.gas_balance,
    }

    # --- flash messages ---
    for msg in messages:
        flash(msg, "success" if "🎉" in msg else "info")

    # Claim counters (safe for None)
    user.count_one_day = user.count_one_day or 0
    user.count_three_days = user.count_three_days or 0
    user.count_total = user.count_one_day + user.count_three_days

    claim_total_mccc = (daily_mccc * user.count_one_day) + (three_day_mccc * user.count_three_days)
    claim_total_fuel = (daily_fuel * user.count_one_day) + (three_day_fuel * user.count_three_days)
    claim_total_gas = (daily_gas * user.count_one_day) + (three_day_gas * user.count_three_days)

    three_day_pia_total_amount = (daily_pia * 3) + three_day_pia
    three_day_tia_total_amount = (daily_tia * 3) + three_day_tia

    log_track_event(
        "cash.view.summary",
        user_id=user.id,
        tier=tier_name,
        daily_totals={"mccc": daily_mccc, "fuel": daily_fuel, "gas": daily_gas},
        generation_totals={"mccc": three_day_mccc, "fuel": three_day_fuel, "gas": three_day_gas},
        claim_totals={"mccc": float(claim_total_mccc), "fuel": float(claim_total_fuel), "gas": float(claim_total_gas)},
        eligible_daily=eligible_daily,
        eligible_3day=eligible_3day,
        claimed_total=str(claimed_total),
        generated_total=str(generated_total),
    )

    # Create cash_overview dictionary for template
    cash_overview = {
        'cash_claims': {
            'three_day': {
                'claim_count': user.count_three_days or 0,
                'total_mccc_claims': float(three_day_mccc * user.count_three_days),
                'total_fuel_claims': float(three_day_fuel * user.count_three_days),
                'total_gas_claims': float(three_day_gas * user.count_three_days),
            }
        }
    }

    return render_template(
        "cash.html",
        title=title,
        user=user,
        user_data=user_data,
        cash_overview=cash_overview,
        listening_mccc=listening_mccc,
        listening_fuel=listening_fuel,
        listening_gas=listening_gas,
        listened_mccc=listened_mccc,
        listened_fuel=listened_fuel,
        listened_gas=listened_gas,
        tier=tier_name,
        three_day_pia_total_amount=three_day_pia_total_amount,
        three_day_tia_total_amount=three_day_tia_total_amount,
        daily_mccc=daily_mccc,
        three_day_mccc=three_day_mccc,
        daily_pia=daily_pia,
        daily_tia=daily_tia,
        three_day_pia=three_day_pia,
        three_day_tia=three_day_tia,
        daily_fuel=daily_fuel,
        daily_gas=daily_gas,
        three_day_fuel=three_day_fuel,
        three_day_gas=three_day_gas,
        three_day_combined_mccc=combined_mccc,
        three_day_combined_fuel=combined_fuel,
        three_day_combined_gas=combined_gas,
        claim_total_mccc=claim_total_mccc,
        claim_total_fuel=claim_total_fuel,
        claim_total_gas=claim_total_gas,
        eligible_daily=eligible_daily,
        eligible_3day=eligible_3day,
    )

