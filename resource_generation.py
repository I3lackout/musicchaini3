from flask import flash
from app import db, PINTERACTIONS_PER_GEN, TINTERACTIONS_PER_GEN, McCC_PER_GEN, FUEL_PER_GEN, GAS_PER_GEN, GENERATION_INTERVAL

def perform_resource_generation(user, now):
    """Perform all periodic resource generations and handle freebie transfers."""
    changes_made = False

    # 🔥 Call the freebie transfer!
    if user.transfer_freebies():
        changes_made = True

    # --- McCC generation ---
    if user.last_mccc_generation is None or (now - user.last_mccc_generation).total_seconds() >= GENERATION_INTERVAL.total_seconds():
        regen_amount = user.apply_holding_stacks()  # Already includes base fallback
        user.mccc_balance += regen_amount  # Keep full precision (float)

        user.last_mccc_generation = now

        flash("🎉 New McCC's generated! 🎉", "success")
        flash(f"🎉 You generated {regen_amount:.2f} McCC with passive boosts! 🎉", "success")
        changes_made = True
    else:
        seconds_left = GENERATION_INTERVAL.total_seconds() - (now - user.last_mccc_generation).total_seconds()
        flash(f"⏳ McCC generation available in {int(seconds_left // 60)} minutes.", "info")

    # --- PIA generation ---
    if user.last_pinteraction_generation is None or (now - user.last_pinteraction_generation).total_seconds() >= GENERATION_INTERVAL.total_seconds():
        user.pinteraction_balance += PINTERACTIONS_PER_GEN
        user.last_pinteraction_generation = now
        flash("🎁 New PIA's generated! 🎁", "success")
        changes_made = True
    else:
        seconds_left = GENERATION_INTERVAL.total_seconds() - (now - user.last_pinteraction_generation).total_seconds()
        flash(f"⏳ PIA generation available in {int(seconds_left // 60)} minutes.", "info")

    # --- TIA generation ---
    if user.last_tinteraction_generation is None or (now - user.last_tinteraction_generation).total_seconds() >= GENERATION_INTERVAL.total_seconds():
        user.tinteraction_balance += TINTERACTIONS_PER_GEN
        user.last_tinteraction_generation = now
        flash("🎁 New TIA's generated! 🎁", "success")
        changes_made = True
    else:
        seconds_left = GENERATION_INTERVAL.total_seconds() - (now - user.last_tinteraction_generation).total_seconds()
        flash(f"⏳ TIA generation available in {int(seconds_left // 60)} minutes.", "info")

    # --- Fuel generation ---
    if user.last_fuel_generation is None or (now - user.last_fuel_generation).total_seconds() >= GENERATION_INTERVAL.total_seconds():
        user.fuel_balance += FUEL_PER_GEN
        user.last_fuel_generation = now
        flash("⛽ New Fuel generated! ⛽", "success")
        changes_made = True
    else:
        seconds_left = GENERATION_INTERVAL.total_seconds() - (now - user.last_fuel_generation).total_seconds()
        flash(f"⏳ Fuel generation available in {int(seconds_left // 60)} minutes.", "info")

    # --- Gas generation ---
    if user.last_gas_generation is None or (now - user.last_gas_generation).total_seconds() >= GENERATION_INTERVAL.total_seconds():
        user.gas_balance += GAS_PER_GEN
        user.last_gas_generation = now
        flash("🛢️ New Gas generated! 🛢️", "success")
        changes_made = True
    else:
        seconds_left = GENERATION_INTERVAL.total_seconds() - (now - user.last_gas_generation).total_seconds()
        flash(f"⏳ Gas generation available in {int(seconds_left // 60)} minutes.", "info")

    if changes_made:
        db.session.commit()