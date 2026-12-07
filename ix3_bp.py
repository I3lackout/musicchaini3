# musicchaini3/blueprint_files/ix3_bp.py
from flask import Blueprint, render_template, request, session, jsonify, flash, redirect, url_for, current_app
from flask_login import login_required, current_user
from decimal import Decimal, InvalidOperation
from blockchain_models import MusicChain, TradeOffer, TradeHistory, User
from extensions import db

_BRIDGE = None


def _bridge():
    """Lazy import — avoids circular import with hybrid_bridge during app boot."""
    global _BRIDGE
    if _BRIDGE is None:
        import hybrid_bridge as _BRIDGE
    return _BRIDGE


ix3_bp = Blueprint("ix3_bp", __name__, url_prefix="/ix3_sc_tunnel")


def _snapshot(user_id):
    return _bridge().ix3_dashboard_snapshot(user_id)


def _active_user_id():
    if getattr(current_user, "is_authenticated", False):
        return current_user.id
    return session.get("user_id")


def _render_ix3_template(template_name):
    user_id = _active_user_id()
    if not user_id:
        flash("Please log in to view the iX3 bridge.", "error")
        return redirect(url_for("auth.login"))
    payload = _snapshot(user_id)
    musicchain = MusicChain.query.get(1)
    from helpers import safe_float
    musicchain_balance_itc = safe_float(musicchain.musicchain_balance_itc if musicchain else None)
    return render_template(
        template_name,
        **payload,
        musicchain_balance_itc=musicchain_balance_itc,
        current_user_is_admin=getattr(current_user, "is_admin", False),
    )


TRACKED_ASSETS = {"mccc", "fuel", "gas", "itc", "money"}
CRYPTO_ASSETS = {"btc", "usdt"}
ALLOWED_ASSETS = TRACKED_ASSETS | CRYPTO_ASSETS


def _ensure_musicchain():
    musicchain = MusicChain.query.first()
    if not musicchain:
        musicchain = MusicChain(
            musicchain_balance_money=0.0,
            musicchain_balance_mccc=0.0,
            musicchain_balance_fuel=0.0,
            musicchain_balance_gas=0.0,
            musicchain_balance_itc=0.0,
        )
        db.session.add(musicchain)
        db.session.commit()
    return musicchain


def _get_user_resource_balance(user, asset):
    balance_attr = f"{asset}_balance"
    if hasattr(user, balance_attr):
        return Decimal(str(getattr(user, balance_attr) or 0))
    return None


def _set_user_resource_balance(user, asset, new_amount):
    balance_attr = f"{asset}_balance"
    if hasattr(user, balance_attr):
        setattr(user, balance_attr, float(new_amount))
        return True
    return False


def _get_musicchain_balance(musicchain, asset):
    balance_attr = f"musicchain_balance_{asset}"
    if hasattr(musicchain, balance_attr):
        return Decimal(str(getattr(musicchain, balance_attr) or 0))
    return None


def _set_musicchain_balance(musicchain, asset, new_amount):
    balance_attr = f"musicchain_balance_{asset}"
    if hasattr(musicchain, balance_attr):
        setattr(musicchain, balance_attr, float(new_amount))
        return True
    return False


def _strip_musicchain_prefix(resource):
    if isinstance(resource, str) and resource.startswith("musicchain:"):
        return resource.split(":", 1)[1]
    return resource


@ix3_bp.route("/")
@login_required
def ix3():
    """
    iX3 Bridge main dashboard
    Shows hybrid bridge state and recent log events.
    """
    return _render_ix3_template("ix3_overview.html")


@ix3_bp.route("/contracts")
@login_required
def ix3_contracts():
    """
    Smart contract + consensus control panel.
    """
    return _render_ix3_template("ix3_contracts.html")


@ix3_bp.route("/flow")
@login_required
def ix3_flow():
    """
    Real-time flow monitor / analytics.
    """
    return _render_ix3_template("ix3_flow.html")


@ix3_bp.route("/ascend")
@login_required
def ix3_ascend():
    """
    High-society ascension staging area.
    """
    return _render_ix3_template("ix3_ascend.html")


@ix3_bp.route("/musicchain-trade", methods=["GET", "POST"])
@login_required
def musicchain_trade():
    """
    Dedicated Trade Console to interact with the MusicChain ledger.
    Offers start in a pending state and only settle after the user confirms acceptance.
    """
    user_id = _active_user_id()
    snapshot = _snapshot(user_id)
    action = request.form.get("action", "create_offer")
    musicchain = _ensure_musicchain()

    if request.method == "POST":
        if action == "create_offer":
            resource_from = (request.form.get("resource_from") or "").lower()
            resource_to = (request.form.get("resource_to") or "").lower()
            amount_from = request.form.get("amount_from")
            amount_to = request.form.get("amount_to")

            try:
                amount_from_dec = Decimal(str(amount_from))
                amount_to_dec = Decimal(str(amount_to))
            except (InvalidOperation, TypeError, ValueError):
                flash("Enter valid decimal amounts.", "error")
                return redirect(url_for("ix3_bp.musicchain_trade"))

            if resource_from not in ALLOWED_ASSETS or resource_to not in ALLOWED_ASSETS:
                flash("We currently only support MCCC, FUEL, GAS, ITC, MONEY, BTC and USDT for MusicChain trades.", "error")
                return redirect(url_for("ix3_bp.musicchain_trade"))

            if amount_from_dec <= 0 or amount_to_dec <= 0:
                flash("Amounts must be greater than zero.", "error")
                return redirect(url_for("ix3_bp.musicchain_trade"))

            if resource_from == resource_to:
                flash("Cannot trade an asset for itself.", "error")
                return redirect(url_for("ix3_bp.musicchain_trade"))

            offer = TradeOffer(
                user_from=current_user,
                resource_from=resource_from,
                amount_from=float(amount_from_dec),
                resource_to=f"musicchain:{resource_to}",
                amount_to=float(amount_to_dec),
            )
            db.session.add(offer)
            db.session.commit()
            flash("MusicChain trade offer created. Accept it when you are ready to settle.", "success")
            return redirect(url_for("ix3_bp.musicchain_trade"))

        if action == "cancel_offer":
            offer_id = request.form.get("offer_id")
            offer = TradeOffer.query.get(offer_id)
            if not offer or offer.user_from_id != current_user.id or offer.status != "open":
                flash("Offer already processed or not found.", "error")
                return redirect(url_for("ix3_bp.musicchain_trade"))
            offer.status = "cancelled"
            db.session.commit()
            flash("Offer cancelled.", "info")
            return redirect(url_for("ix3_bp.musicchain_trade"))

        if action == "accept_offer":
            offer_id = request.form.get("offer_id")
            offer = TradeOffer.query.get(offer_id)
            if not offer or offer.user_from_id != current_user.id or offer.status != "open":
                flash("Offer is not available anymore.", "error")
                return redirect(url_for("ix3_bp.musicchain_trade"))

            resource_from = offer.resource_from.lower()
            resource_to_full = offer.resource_to.lower()
            resource_to = _strip_musicchain_prefix(resource_to_full)

            if not resource_to_full.startswith("musicchain:"):
                flash("Unsupported offer format.", "error")
                return redirect(url_for("ix3_bp.musicchain_trade"))

            if resource_from not in ALLOWED_ASSETS or resource_to not in ALLOWED_ASSETS:
                flash("Cannot settle offers with unknown assets.", "error")
                return redirect(url_for("ix3_bp.musicchain_trade"))

            amount_from_dec = Decimal(str(offer.amount_from))
            amount_to_dec = Decimal(str(offer.amount_to))

            if amount_from_dec <= 0 or amount_to_dec <= 0:
                flash("Invalid trade amounts.", "error")
                return redirect(url_for("ix3_bp.musicchain_trade"))

            # Validate balances for tracked assets
            if resource_from in TRACKED_ASSETS:
                user_balance = _get_user_resource_balance(current_user, resource_from)
                if user_balance is None or user_balance < amount_from_dec:
                    flash(f"Insufficient {resource_from.upper()} to pay for this offer.", "error")
                    return redirect(url_for("ix3_bp.musicchain_trade"))

            if resource_to in TRACKED_ASSETS:
                mc_balance = _get_musicchain_balance(musicchain, resource_to)
                if mc_balance is None or mc_balance < amount_to_dec:
                    flash(f"The MusicChain ledger does not have enough {resource_to.upper()}.", "error")
                    return redirect(url_for("ix3_bp.musicchain_trade"))

            # Apply the transfer
            if resource_from in TRACKED_ASSETS:
                user_balance = _get_user_resource_balance(current_user, resource_from)
                if user_balance is not None:
                    _set_user_resource_balance(current_user, resource_from, float(user_balance - amount_from_dec))
                mc_balance_from = _get_musicchain_balance(musicchain, resource_from) or Decimal("0")
                _set_musicchain_balance(musicchain, resource_from, float(mc_balance_from + amount_from_dec))
            else:
                flash(f"{resource_from.upper()} trades are logged for manual settlement.", "warning")

            if resource_to in TRACKED_ASSETS:
                mc_balance_to = _get_musicchain_balance(musicchain, resource_to) or Decimal("0")
                _set_musicchain_balance(musicchain, resource_to, float(mc_balance_to - amount_to_dec))
                user_dest_balance = _get_user_resource_balance(current_user, resource_to) or Decimal("0")
                _set_user_resource_balance(current_user, resource_to, float(user_dest_balance + amount_to_dec))
            else:
                flash(f"{resource_to.upper()} will be handled off-chain.", "warning")

            offer.status = "accepted"
            trade_history = TradeHistory(
                user_from_id=current_user.id,
                user_to_id=1,
                resource_from=resource_from,
                amount_from=float(amount_from_dec),
                resource_to=resource_to,
                amount_to=float(amount_to_dec),
            )
            db.session.add(trade_history)
            db.session.add(musicchain)
            db.session.commit()
            flash("Trade settled with MusicChain.", "success")
            return redirect(url_for("ix3_bp.musicchain_trade"))

    open_offers = (
        TradeOffer.query.filter(
            TradeOffer.user_from_id == current_user.id,
            TradeOffer.status == "open",
            TradeOffer.resource_to.like("musicchain:%"),
        )
        .order_by(TradeOffer.created_at.desc())
        .all()
    )
    offer_history = (
        TradeOffer.query.filter(
            TradeOffer.user_from_id == current_user.id,
            TradeOffer.resource_to.like("musicchain:%"),
            TradeOffer.status != "open",
        )
        .order_by(TradeOffer.created_at.desc())
        .limit(12)
        .all()
    )

    return render_template(
        "ix3_musicchain_trade.html",
        **snapshot,
        musicchain=musicchain,
        open_offers=open_offers,
        offer_history=offer_history,
        allowed_assets=sorted(ALLOWED_ASSETS),
        crypto_wallet=current_app.config.get("CRYPTO_WALLET"),
    )


@ix3_bp.route("/chunks/replay", methods=["POST"])
@login_required
def ix3_chunks_replay():
    if not current_user.is_admin:
        return jsonify({"error": "Forbidden"}), 403
    payload = request.get_json(silent=True) or {}
    limit = payload.get("limit", 50)
    try:
        result = _bridge().sync_chunk_backlog(limit=limit, finalize_batches=5)
    except Exception as exc:
        db.session.rollback()
        return jsonify({"error": str(exc)}), 500
    snapshot = _snapshot(_active_user_id())
    return jsonify({"processed": result.get("blocks_replayed", 0), "snapshot": snapshot, **result})

@ix3_bp.route("/convert/mccc_to_itc", methods=["POST"])
@login_required
def convert_mccc_to_itc_route():
    user_id = _active_user_id()
    data = request.get_json(silent=True) or {}
    amount = data.get("amount")
    amount_decimal = None
    if amount not in (None, "", "null"):
        try:
            amount_decimal = Decimal(str(amount))
        except (InvalidOperation, ValueError):
            return jsonify({"error": "Invalid amount"}), 400
    result = _bridge().hybrid_convert_mccc_to_itc(user_id, amount_decimal)
    return jsonify({"result": result, "snapshot": _snapshot(user_id)})


@ix3_bp.route("/convert/itc_to_mccc", methods=["POST"])
@login_required
def convert_itc_to_mccc_route():
    user_id = _active_user_id()
    data = request.get_json(silent=True) or {}
    amount = data.get("amount")
    amount_decimal = None
    if amount not in (None, "", "null"):
        try:
            amount_decimal = Decimal(str(amount))
        except (InvalidOperation, ValueError):
            return jsonify({"error": "Invalid amount"}), 400
    result = _bridge().hybrid_convert_itc_to_mccc(user_id, amount_decimal)
    return jsonify({"result": result, "snapshot": _snapshot(user_id)})


@ix3_bp.route("/swap", methods=["POST"])
@login_required
def swap_route():
    user_id = _active_user_id()
    data = request.json or {}
    from_symbol = data.get("from", "ITC")
    to_symbol = data.get("to", "MC")
    amount = Decimal(str(data.get("amount", "0")))
    result = _bridge().hybrid_swap(user_id, from_symbol, to_symbol, amount)
    return jsonify({"result": result, "snapshot": _snapshot(user_id)})


@ix3_bp.route("/contract/deploy", methods=["POST"])
@login_required
def deploy_contract():
    user_id = _active_user_id()
    data = request.json or {}
    try:
        contract = _bridge().deploy_ix3_contract(
            user_id=user_id,
            contract_type=data.get("contract_type", "tunnel"),
            pow_difficulty=int(data.get("pow_difficulty", 1)),
            pos_requirement=Decimal(str(data.get("pos_requirement", "0"))),
            metadata={"label": data.get("label", "Tunnel Contract")},
        )
        return jsonify({"contract": contract, "snapshot": _snapshot(user_id)})
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@ix3_bp.route("/consensus/pow", methods=["POST"])
@login_required
def pow_submit():
    user_id = _active_user_id()
    data = request.json or {}
    try:
        contract_id = int(data.get("contract_id"))
        cycles = int(data.get("cycles", 1))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid contract or cycles"}), 400
    try:
        outcome = _bridge().submit_pow_work(user_id, contract_id, cycles)
        return jsonify({"event": outcome, "snapshot": _snapshot(user_id)})
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@ix3_bp.route("/consensus/pos", methods=["POST"])
@login_required
def pos_delegate():
    user_id = _active_user_id()
    data = request.json or {}
    try:
        contract_id = int(data.get("contract_id"))
        stake_amount = Decimal(str(data.get("stake_amount", "0")))
    except (TypeError, ValueError, InvalidOperation):
        return jsonify({"error": "Invalid stake payload"}), 400
    try:
        outcome = _bridge().delegate_pos_stake(user_id, contract_id, stake_amount)
        return jsonify({"event": outcome, "snapshot": _snapshot(user_id)})
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@ix3_bp.route("/consensus/reward", methods=["POST"])
@login_required
def reward_distribution():
    user_id = _active_user_id()
    data = request.json or {}
    try:
        contract_id = int(data.get("contract_id"))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid contract id"}), 400

    reward_pool = data.get("reward_pool")
    if reward_pool in (None, "", "null"):
        reward_pool_decimal = None
    else:
        try:
            reward_pool_decimal = Decimal(str(reward_pool))
        except (TypeError, InvalidOperation):
            return jsonify({"error": "Invalid reward pool"}), 400

    try:
        outcome = _bridge().ix3_distribute_rewards(contract_id, reward_pool_decimal)
        return jsonify({"reward": outcome, "snapshot": _snapshot(user_id)})
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@ix3_bp.route("/contract/<int:contract_id>/cancel", methods=["POST"])
@login_required
def cancel_contract(contract_id):
    user_id = _active_user_id()
    try:
        contract = _bridge().cancel_ix3_contract(user_id, contract_id)
        return jsonify({"contract": contract, "snapshot": _snapshot(user_id)})
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@ix3_bp.route("/exchange", methods=["POST"])
@login_required
def ix3_exchange():
    user_id = _active_user_id()
    data = request.json or {}
    try:
        result = _bridge().bridge_itc_exchange(
            user_id=user_id,
            action=data.get("action"),
            amount=Decimal(str(data.get("amount", "0"))),
            asset=data.get("asset"),
            contact=data.get("contact"),
            notes=data.get("notes"),
        )
        return jsonify({"exchange": result, "snapshot": _snapshot(user_id)})
    except (ValueError, InvalidOperation) as exc:
        return jsonify({"error": str(exc)}), 400


@ix3_bp.route("/exchange/<int:exchange_id>/cancel", methods=["POST"])
@login_required
def cancel_exchange(exchange_id):
    user_id = _active_user_id()
    try:
        result = _bridge().ix3_cancel_exchange(exchange_id, user_id)
        return jsonify({"exchange": result.to_dict(), "snapshot": _snapshot(user_id)})
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@ix3_bp.route("/exchange/crypto", methods=["POST"])
@login_required
def ix3_exchange_crypto_route():
    user_id = _active_user_id()
    data = request.json or {}
    try:
        result = _bridge().ix3_exchange_crypto(
            user_id=user_id,
            token_type=data.get("token"),
            amount=Decimal(str(data.get("amount", "0"))),
            asset=data.get("asset"),
            address=data.get("address"),
            notes=data.get("notes"),
        )
        return jsonify({"exchange": result, "snapshot": _snapshot(user_id)})
    except (ValueError, InvalidOperation) as exc:
        return jsonify({"error": str(exc)}), 400


@ix3_bp.route("/state")
@login_required
def get_state():
    user_id = _active_user_id()
    try:
        return jsonify(_snapshot(user_id))
    except Exception as exc:
        current_app.logger.exception("iX3 state snapshot failed for user %s", user_id)
        return jsonify({"error": str(exc), "chunk_load_error": str(exc)}), 500
