"""
Cash currency exchange (McCC / FUEL / GAS).
Mounted on cash_claim_bp at POST /cash/exchange.
"""

import logging
from decimal import Decimal, InvalidOperation

from flask import jsonify, request
from flask_login import current_user, login_required

from datetime import datetime

from extensions import db
from blockchain_models import MusicChain, MusicChainLog, User
from routes.constants.constants import CONVERSION_RATES
from routes.helpers.helpers_complete import log_track_event

try:
    from utils.decorators import csrf_exempt
except ImportError:
    def csrf_exempt(f):
        return f

logger = logging.getLogger(__name__)

EXCHANGE_FEE_PERCENT = Decimal("0.18")
PIA_TIA_EXCHANGE_COST = Decimal("2")


def safe_commit(session=None) -> bool:
    target = session or db.session
    try:
        target.commit()
        return True
    except Exception:
        target.rollback()
        return False


def _balance_field(token: str) -> str:
    return f"{token}_balance"


def _get_balance(user: User, token: str) -> Decimal:
    return Decimal(str(getattr(user, _balance_field(token), 0) or 0))


def _set_balance(user: User, token: str, value: Decimal) -> None:
    if token in ("pinteraction", "tinteraction"):
        setattr(user, _balance_field(token), int(value))
    else:
        setattr(user, _balance_field(token), float(value))


def register_cash_exchange_routes(bp) -> None:
    """Register POST /cash/exchange on the given blueprint."""

    @bp.route("/exchange", methods=["POST"])
    @login_required
    @csrf_exempt
    def cash_exchange():
        from musicchain.security.reward_guard import lock_musicchain_treasury, lock_user_row

        user = lock_user_row(db.session, current_user.id) or db.session.get(User, current_user.id) or current_user
        lock_musicchain_treasury(db.session)
        try:
            if request.is_json:
                data = request.get_json(silent=True) or {}
            else:
                data = request.form

            from_token = (data.get("from_currency") or "").strip().lower()
            to_token = (data.get("to_currency") or "").strip().lower()

            from musicchain.security.reward_guard import parse_finite_positive_decimal

            amount = parse_finite_positive_decimal(data.get("amount", "0"))
            if amount is None:
                log_track_event(
                    "cash.exchange.error",
                    user_id=user.id,
                    reason="invalid_amount_format",
                    payload=data,
                )
                return jsonify(success=False, error="Invalid or non-finite amount."), 400

            log_track_event(
                "cash.exchange.request",
                user_id=user.id,
                from_token=from_token,
                to_token=to_token,
                amount=str(amount),
            )

            if not from_token or not to_token or from_token == to_token:
                return jsonify(success=False, error="Invalid token selection."), 400

            if from_token not in ("mccc", "fuel", "gas") or to_token not in ("mccc", "fuel", "gas"):
                return jsonify(success=False, error="Only McCC, FUEL, and GAS can be exchanged."), 400

            from_balance = _get_balance(user, from_token)
            if amount <= 0 or amount > from_balance:
                return jsonify(
                    success=False,
                    error=f"Invalid amount. You have {from_balance} {from_token.upper()} available.",
                ), 400

            rate = CONVERSION_RATES.get((from_token, to_token))
            if rate is None:
                return jsonify(success=False, error="No valid conversion rate for this pair."), 400

            from musicchain.security.i3_guardian import enforce_guardian_or_fail_closed
            guardian_dec = enforce_guardian_or_fail_closed(db.session, user_id=int(user.id), scope="rewards")
            if not guardian_dec.allowed:
                return jsonify(success=False, error=f"Rewards restricted by I3 Guardian: {guardian_dec.reason}"), 403

            rate_decimal = Decimal(str(rate))
            converted_raw = amount * rate_decimal
            fee = converted_raw * EXCHANGE_FEE_PERCENT
            final_amount = converted_raw - fee

            to_balance = _get_balance(user, to_token)
            pia_balance = _get_balance(user, "pinteraction")
            tia_balance = _get_balance(user, "tinteraction")

            if pia_balance < PIA_TIA_EXCHANGE_COST or tia_balance < PIA_TIA_EXCHANGE_COST:
                return jsonify(
                    success=False,
                    error="Insufficient PIA/TIA. Each exchange costs 2 PIA and 2 TIA.",
                ), 400

            musicchain = lock_musicchain_treasury(db.session)
            _set_balance(user, from_token, from_balance - amount)
            _set_balance(user, to_token, to_balance + final_amount)
            _set_balance(user, "pinteraction", pia_balance - PIA_TIA_EXCHANGE_COST)
            _set_balance(user, "tinteraction", tia_balance - PIA_TIA_EXCHANGE_COST)

            fee_float = float(fee)
            fee_mccc = fee_fuel = fee_gas = 0.0

            if musicchain is not None:
                if to_token == "mccc":
                    musicchain.musicchain_balance_mccc = float(musicchain.musicchain_balance_mccc or 0.0) + fee_float
                    musicchain.burned_mccc = float(musicchain.burned_mccc or 0.0) + fee_float
                    fee_mccc = fee_float
                elif to_token == "fuel":
                    musicchain.musicchain_balance_fuel = float(musicchain.musicchain_balance_fuel or 0.0) + fee_float
                    musicchain.burned_fuel = float(musicchain.burned_fuel or 0.0) + fee_float
                    fee_fuel = fee_float
                elif to_token == "gas":
                    musicchain.musicchain_balance_gas = float(musicchain.musicchain_balance_gas or 0.0) + fee_float
                    musicchain.burned_gas = float(musicchain.burned_gas or 0.0) + fee_float
                    fee_gas = fee_float

                db.session.add(
                    MusicChainLog(
                        user_id=user.id,
                        track_id=None,
                        mccc_delta=fee_mccc,
                        fuel_delta=fee_fuel,
                        gas_delta=fee_gas,
                        itc_delta=0.0,
                        reason=(
                            f"Exchange {float(amount):.4f} {from_token.upper()} "
                            f"-> {float(final_amount):.4f} {to_token.upper()} (fee {float(fee):.4f})"
                        ),
                        timestamp=datetime.utcnow(),
                    )
                )
                safe_commit()

            converted_float = float(final_amount)
            fee_out = float(fee)

            log_track_event(
                "cash.exchange.success",
                user_id=user.id,
                from_token=from_token,
                to_token=to_token,
                amount=float(amount),
                final_amount=converted_float,
                fee=fee_out,
            )

            return jsonify(
                success=True,
                from_currency=from_token,
                to_currency=to_token,
                amount_exchanged=float(amount),
                converted_amount=converted_float,
                converted_final=converted_float,
                fee=fee_out,
                new_balances={
                    from_token: float(_get_balance(user, from_token)),
                    to_token: float(_get_balance(user, to_token)),
                },
            ), 200

        except Exception as exc:
            db.session.rollback()
            logger.exception("[CashExchange] Unhandled failure")
            log_track_event(
                "cash.exchange.error",
                user_id=getattr(user, "id", None),
                reason="exception",
                error=str(exc),
            )
            return jsonify(success=False, error=f"Exchange failed: {exc}"), 500
