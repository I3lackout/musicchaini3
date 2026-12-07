"""
Cryptocurrency routes module
Handles crypto exchanges, trading, and blockchain operations
"""

from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash
from flask_login import login_required, current_user
import json
import requests

from blockchain_models import db, User
from routes.constants.constants import MCCC_ITC_MIN_LOT, ITC_FUEL_REQUIRED, ITC_GAS_REQUIRED, ITC_EUR_VALUE, McCC_PER_ITC
from protocol_compliance import (
    integer_arithmetic, unicode_normalizer, canonical_cbor, blake3_hasher,
    conservation_enforcer, DeterministicError
)

# Create blueprint
crypto_bp = Blueprint('crypto', __name__, url_prefix='/crypto')

# Constants
CRYPTO_WALLET = "0x742d35Cc6634C0532925a3b8D4C9db96C4b4Db45"


def compute_itc_from_mccc_u64(mccc_amount: int) -> dict:
    """
    Compute ITC from MCCC using u64 integer arithmetic
    Replaces Decimal-based calculation with protocol-compliant arithmetic
    """
    try:
        # Validate input
        mccc_result = integer_arithmetic.validate_u64(mccc_amount)
        if not mccc_result.success:
            return {"error": "Invalid MCCC amount"}
        
        mccc_val = mccc_result.data
        
        # Constants (scaled to avoid floating point)
        BURN_RATE = 0.13  # 13%
        SCALE_FACTOR = 1000000  # Scale to maintain precision
        
        # Calculate burned amount: mccc * burn_rate
        burn_rate_scaled = int(BURN_RATE * SCALE_FACTOR)
        burned_result = integer_arithmetic.safe_mul_u64(mccc_val, burn_rate_scaled)
        if not burned_result.success:
            return {"error": "Overflow in burn calculation"}
        
        burned_scaled = burned_result.data
        burned_actual = burned_scaled // SCALE_FACTOR
        
        # Calculate net amount: mccc - burned
        net_result = integer_arithmetic.safe_sub_u64(mccc_val, burned_actual)
        if not net_result.success:
            return {"error": "Underflow in net calculation"}
        
        net_actual = net_result.data
        
        # Convert to ITC: net / McCC_PER_ITC
        mcc_per_itc = int(McCC_PER_ITC)
        itc_result = integer_arithmetic.safe_div_u64(net_actual, mcc_per_itc)
        if not itc_result.success:
            return {"error": "Division error in ITC calculation"}
        
        itc_amount = itc_result.data
        
        return {
            "gross_mccc": mccc_val,
            "burned_mccc": burned_actual,
            "net_mccc": net_actual,
            "itc": itc_amount
        }
        
    except Exception as e:
        return {"error": f"Calculation error: {str(e)}"}


def perform_mccc_to_itc_conversion(user, mccc_amount: int) -> tuple:
    """
    Perform MCCC to ITC conversion with conservation law checks
    Returns (success, payload) tuple
    """
    try:
        # Get current balances (mock for demo)
        current_balance = 10000000  # Mock balance
        
        # Validate amount doesn't exceed balance
        if mccc_amount > current_balance:
            return False, "Insufficient MCCC balance"
        
        # Calculate conversion
        conversion_result = compute_itc_from_mccc_u64(mccc_amount)
        if "error" in conversion_result:
            return False, conversion_result["error"]
        
        # Calculate fuel and gas needed
        itc_amount = conversion_result["itc"]
        fuel_needed = itc_amount * int(ITC_FUEL_REQUIRED)
        gas_needed = itc_amount * int(ITC_GAS_REQUIRED)
        
        # Verify conservation laws
        pre_state = {"mccc_supply": current_balance}
        post_state = {"mccc_supply": current_balance - conversion_result["burned_mccc"]}
        
        conservation_result = conservation_enforcer.verify_total_supply_conservation(
            pre_state["mccc_supply"],
            post_state["mccc_supply"],
            0  # No fees in conversion
        )
        
        if not conservation_result.success:
            return False, f"Conservation law violation: {conservation_result.error.value}"
        
        payload = {
            "breakdown": conversion_result,
            "itc_received": itc_amount,
            "fuel_needed": fuel_needed,
            "gas_needed": gas_needed
        }
        
        return True, payload
        
    except Exception as e:
        return False, f"Conversion error: {str(e)}"


@crypto_bp.route("/itc_exchange", methods=["GET", "POST"])
@login_required
def itc_exchange():
    """ITC cryptocurrency exchange"""
    conversion_preview = compute_itc_from_mccc_u64(MCCC_ITC_MIN_LOT)
    preview_itc = conversion_preview["itc"]
    
    # Use integer arithmetic instead of Decimal
    fuel_result = integer_arithmetic.safe_mul_u64(preview_itc, int(ITC_FUEL_REQUIRED * 1000000))
    gas_result = integer_arithmetic.safe_mul_u64(preview_itc, int(ITC_GAS_REQUIRED * 1000000))
    
    if not fuel_result.success or not gas_result.success:
        flash("Invalid conversion amounts", "error")
        return redirect(url_for("itc_exchange"))
    
    preview_fuel = fuel_result.data
    preview_gas = gas_result.data

    conversion_preview_payload = {
        "gross_mccc": str(conversion_preview["gross_mccc"]),
        "burned_mccc": str(conversion_preview["burned_mccc"]),
        "net_mccc": str(conversion_preview["net_mccc"]),
        "itc": str(preview_itc),
        "fuel": str(preview_fuel),
        "gas": str(preview_gas),
    }

    valuations = {
        "mccc": str(int(McCC_PER_ITC)),
        "fuel": str(int(ITC_FUEL_REQUIRED)),
        "gas": str(int(ITC_GAS_REQUIRED)),
        "eur": str(ITC_EUR_VALUE.quantize(Decimal("0.01"))),
    }

    if form.validate_on_submit():
        form_type = request.form.get("form_type")

        # ------------------------------------------------------------------
        # 🧱 CONVERT: MCCC -> ITC
        # ------------------------------------------------------------------
        if form_type == "convert":
            mc_raw = request.form.get("mc_amount", "").strip()
            
            # Use integer arithmetic instead of Decimal
            mc_result = integer_arithmetic.validate_u64(mc_raw)
            if not mc_result.success:
                flash("Invalid McCC amount: must be non-negative integer", "error")
                return redirect(url_for("itc_exchange"))
            
            mc_to_convert = mc_result.data

            success, payload = perform_mccc_to_itc_conversion(current_user, mc_to_convert)
            if not success:
                flash(payload, "error")
                return redirect(url_for("itc_exchange"))

            safe_commit(db.session)
            breakdown = payload["breakdown"]

            # Use canonical CBOR instead of JSON
            cbor_result = canonical_cbor.dumps(payload)
            if not cbor_result.success:
                flash("Failed to serialize transaction data", "error")
                return redirect(url_for("itc_exchange"))
            
            safe_payload = cbor_result.data.hex()  # Store as hex string

            log_entry = MusicChainLog(
                user_id=current_user.id,
                track_id=None,
                mccc_delta=float(-breakdown["gross_mccc"]),  # burned MCCC
                fuel_delta=float(-payload["fuel_needed"]),   # spent fuel
                gas_delta=float(-payload["gas_needed"]),     # spent gas
                itc_delta=float(payload["itc_received"]),    # gained ITC
                timestamp=datetime.utcnow(),
                reason="itc.exchange.convert",
                data=safe_payload,
            )
            db.session.add(log_entry)
            safe_commit(db.session)

            flash(
                f"✅ Converted {breakdown['gross_mccc']} McCC (burned {breakdown['burned_mccc']}) "
                f"+ {payload['fuel_needed']} FUEL + {payload['gas_needed']} GAS into {payload['itc_received']} ITC.",
                "success"
            )

            log_track_event(
                "itc.exchange.convert",
                user_id=current_user.id,
                mccc=str(breakdown["gross_mccc"]),
                fuel=str(payload["fuel_needed"]),
                gas=str(payload["gas_needed"]),
                itc=str(payload["itc_received"])
            )

            return redirect(url_for("itc_exchange"))

        # ------------------------------------------------------------------
        # 🪙 CRYPTO REQUEST: Disabled
        # ------------------------------------------------------------------
        elif form_type == "crypto":
            flash("External crypto exchange is disabled.", "error")
            return redirect(url_for("itc_exchange"))

        else:
            flash("Unknown exchange action.", "error")
            return redirect(url_for("itc_exchange"))

    # ----------------------------------------------------------------------
    # RENDER PAGE
    # ----------------------------------------------------------------------
    return render_template(
        "itc_exchange.html",
        title="ITC Exchange Offer",
        form=form,
        min_lot=MCCC_ITC_MIN_LOT,
        conversion_preview=conversion_preview_payload,
        valuations=valuations,
        burn_rate_percent=str((Decimal(str(BURN_RATE)) * Decimal("100")).quantize(Decimal("0.01"))),
    )

