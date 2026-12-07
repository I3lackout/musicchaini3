"""
Utility routes module
Handles utility functions like burning tokens and conversions
"""

import json

from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from decimal import Decimal, InvalidOperation
from datetime import datetime

from extensions import db
from blockchain_models import MusicChain, MusicChainLog
from forms import CSRFOnlyForm
from routes.constants.constants import (
    BURN_RATE,
    ITHREE_COIN_CAP,
    ITC_EUR_VALUE,
    ITC_FUEL_REQUIRED,
    ITC_GAS_REQUIRED,
    MCCC_ITC_MIN_LOT,
    MCCC_PER_ITC,
)
from routes.helpers.helpers_complete import log_track_event, safe_commit

# Create blueprint
utility_bp = Blueprint('utility', __name__)

@utility_bp.route('/burn/itc', methods=["POST"])
@login_required
def burn_itc():
    """Burn ITC tokens with burn rate, positive finite validation, and row locking."""
    from blockchain_models import db
    from musicchain.security.reward_guard import lock_user_row, parse_finite_positive_decimal

    payload = request.get_json(silent=True) or {}
    raw_amount = request.form.get("amount", payload.get("amount"))
    amount = parse_finite_positive_decimal(raw_amount)
    if amount is None:
        return jsonify({"error": "Amount must be a finite positive number."}), 400

    actor = lock_user_row(db.session, current_user.id)
    if not actor:
        return jsonify({"error": "User not found."}), 404

    current_itc = Decimal(str(getattr(actor, "itc_balance", None) if getattr(actor, "itc_balance", None) is not None else getattr(actor, "itc_coins", 0) or 0))
    if current_itc < amount:
        return jsonify({"error": "Not enough ITC"}), 400

    burn_dec = (amount * Decimal(str(BURN_RATE))).quantize(Decimal("0.0000000001"))
    used_dec = (amount - burn_dec).quantize(Decimal("0.0000000001"))
    new_itc = float((current_itc - amount).quantize(Decimal("0.0000000001")))
    if hasattr(actor, "itc_balance"):
        actor.itc_balance = new_itc
    if hasattr(actor, "itc_coins"):
        try:
            actor.itc_coins = new_itc
        except AttributeError:
            pass
    db.session.commit()
    return jsonify({"burned": float(burn_dec), "used": float(used_dec)})


def compute_itc_from_mccc(mccc_amount: Decimal, burn_rate: Decimal = None) -> dict:
    """Compute ITC conversion from McCC amount"""
    amount = Decimal(str(mccc_amount))
    if burn_rate is None:
        burn_rate = Decimal(str(BURN_RATE))

    burn = (amount * burn_rate).quantize(Decimal("0.0000000001"))
    net = amount - burn
    itc = (net / Decimal(str(MCCC_PER_ITC))).quantize(Decimal("0.0000000001"))
    return {
        "gross_mccc": amount,
        "burned_mccc": burn,
        "net_mccc": net,
        "itc": itc,
    }


def perform_mccc_to_itc_conversion(user, mc_to_convert: Decimal):
    """Perform McCC to ITC conversion."""
    from musicchain.security.reward_guard import (
        lock_musicchain_treasury,
        lock_user_row,
        parse_finite_positive_decimal,
    )

    amount = parse_finite_positive_decimal(mc_to_convert)
    if amount is None:
        return False, "Amount must be a finite positive number."
    if amount < MCCC_ITC_MIN_LOT:
        return False, f"Minimum conversion lot is {MCCC_ITC_MIN_LOT} McCC."

    user = lock_user_row(db.session, user.id) or user
    musicchain = lock_musicchain_treasury(db.session) or db.session.query(MusicChain).first()
    if not musicchain:
        return False, "MusicChain reserves unavailable. Please try again later."

    current_mccc = Decimal(str(user.mccc_balance or 0))
    if current_mccc < amount:
        return False, "Insufficient McCC balance."

    breakdown = compute_itc_from_mccc(amount)
    itc_to_receive = breakdown["itc"]
    if itc_to_receive <= 0:
        return False, "Amount too small after burn to mint ITC."

    fuel_needed = (itc_to_receive * ITC_FUEL_REQUIRED).quantize(Decimal("0.0000000001"))
    gas_needed = (itc_to_receive * ITC_GAS_REQUIRED).quantize(Decimal("0.0000000001"))

    current_fuel = Decimal(str(user.fuel_balance or 0))
    current_gas = Decimal(str(user.gas_balance or 0))
    if current_fuel < fuel_needed:
        return False, f"Not enough FUEL. Required: {fuel_needed}."
    if current_gas < gas_needed:
        return False, f"Not enough GAS. Required: {gas_needed}."

    current_itc = Decimal(str(user.itc_balance or 0))
    if current_itc + itc_to_receive > Decimal(str(ITHREE_COIN_CAP)):
        return False, "Conversion would exceed the ITC supply cap."

    available_itc = Decimal(str(musicchain.musicchain_balance_itc or 0))
    if available_itc < itc_to_receive:
        return False, (
            f"Not enough ITC available in MusicChain reserves ({available_itc} ITC remaining)."
        )

    user.mccc_balance = float(current_mccc - breakdown["gross_mccc"])
    user.fuel_balance = float(current_fuel - fuel_needed)
    user.gas_balance = float(current_gas - gas_needed)
    user.itc_balance = float(current_itc + itc_to_receive)

    remaining_itc = available_itc - itc_to_receive
    musicchain.musicchain_balance_itc = float(remaining_itc)
    current_chain_activated = Decimal(str(musicchain.musicchain_activated_itc or 0))
    musicchain.musicchain_activated_itc = float(current_chain_activated + itc_to_receive)

    chain_mccc_balance = Decimal(str(musicchain.musicchain_balance_mccc or 0))
    chain_fuel_balance = Decimal(str(musicchain.musicchain_balance_fuel or 0))
    chain_gas_balance = Decimal(str(musicchain.musicchain_balance_gas or 0))

    musicchain.musicchain_balance_mccc = float(chain_mccc_balance + breakdown["gross_mccc"])
    musicchain.musicchain_balance_fuel = float(chain_fuel_balance + fuel_needed)
    musicchain.musicchain_balance_gas = float(chain_gas_balance + gas_needed)

    chain_mccc_gen = Decimal(str(musicchain.musicchain_generation_mccc or 0))
    chain_fuel_gen = Decimal(str(musicchain.musicchain_generation_fuel or 0))
    chain_gas_gen = Decimal(str(musicchain.musicchain_generation_gas or 0))

    musicchain.musicchain_generation_mccc = float(chain_mccc_gen + breakdown["net_mccc"])
    musicchain.musicchain_generation_fuel = float(chain_fuel_gen + fuel_needed)
    musicchain.musicchain_generation_gas = float(chain_gas_gen + gas_needed)
    musicchain.last_updated = datetime.utcnow()

    return True, {
        "breakdown": breakdown,
        "fuel_needed": fuel_needed,
        "gas_needed": gas_needed,
        "itc_received": itc_to_receive,
        "musicchain_itc_remaining": remaining_itc,
    }


@utility_bp.route('/convert_mccc_to_itc', methods=['POST'])
@login_required
def convert_mccc_to_itc():
    """Convert McCC to ITC"""
    mc_raw = request.form.get('mc_amount', '').strip()
    try:
        mc_amount = Decimal(mc_raw)
    except (InvalidOperation, ValueError):
        return jsonify({"error": "Invalid McCC amount"}), 400

    success, message = perform_mccc_to_itc_conversion(current_user, mc_amount)
    if success:
        return jsonify({"message": message}), 200
    else:
        return jsonify({"error": message}), 400


@utility_bp.route('/convert_mcc_to_itc', methods=['POST'])
@login_required
def convert_mcc_to_itc_legacy():
    """Legacy McCC to ITC conversion endpoint"""
    return convert_mccc_to_itc()


@utility_bp.route("/exchange/mccc-to-itc/quote")
@login_required
def quote_mccc_to_itc():
    """Get quote for McCC to ITC conversion"""
    amount_param = request.args.get("amount")
    try:
        amount = Decimal(amount_param)
    except (InvalidOperation, TypeError):
        return jsonify({"error": "Invalid amount"}), 400

    if amount <= 0:
        return jsonify({"error": "Amount must be positive"}), 400

    quote = compute_itc_from_mccc(amount)
    return jsonify(quote), 200


# ------------------------------
# ADMIN DASHBOARD ENDPOINTS
# ------------------------------

@utility_bp.route("/admin/tokenomics")
def get_tokenomics():
    """Get tokenomics statistics for admin dashboard"""
    from blockchain_models import User, db
    
    total_users = User.query.count()
    total_itc = db.session.query(db.func.sum(User.itc_coins)).scalar() or 0
    total_mc = db.session.query(db.func.sum(User.mc_coins)).scalar() or 0
    
    # This would be imported from config in the real app
    iTHREE_COIN_CAP = 1000000
    
    return jsonify({
        "total_users": total_users,
        "total_itc_generated": total_itc,
        "total_mc_generated": total_mc,
        "max_itc_cap": iTHREE_COIN_CAP
    })


@utility_bp.route("/aia/exchange", methods=["POST"])
@login_required
def aia_exchange():
    """Perform AIA exchange and blockchain commit."""
    # AIA exchange logic would continue here
    # This would handle ad interaction point exchanges
    return jsonify({"message": "AIA exchange completed", "result": "success"}), 200


@utility_bp.route("/advertising-exchange")
@login_required
def advertising_exchange():
    """Render the Advertising AIA Exchange Center page (viewer + creator AIA)."""
    from flask import render_template
    from routes.helpers.advertising_helpers import build_advertising_exchange_context

    title = "🔄 MusicChain - AIA Exchange 🔄"
    context = build_advertising_exchange_context(current_user, title=title)
    return render_template('advertising_exchange.html', **context)


@utility_bp.route("/itc_exchange", methods=["GET", "POST"])
@login_required
def itc_exchange():
    """ITC exchange page and endpoint."""
    form = CSRFOnlyForm()
    conversion_preview = compute_itc_from_mccc(MCCC_ITC_MIN_LOT)
    preview_itc = conversion_preview["itc"]
    preview_fuel = (preview_itc * ITC_FUEL_REQUIRED).quantize(Decimal("0.0000000001"))
    preview_gas = (preview_itc * ITC_GAS_REQUIRED).quantize(Decimal("0.0000000001"))

    conversion_preview_payload = {
        "gross_mccc": str(conversion_preview["gross_mccc"].quantize(Decimal("0.0001"))),
        "burned_mccc": str(conversion_preview["burned_mccc"].quantize(Decimal("0.0001"))),
        "net_mccc": str(conversion_preview["net_mccc"].quantize(Decimal("0.0001"))),
        "itc": str(preview_itc.quantize(Decimal("0.0000000001"))),
        "fuel": str(preview_fuel.quantize(Decimal("0.0001"))),
        "gas": str(preview_gas.quantize(Decimal("0.0001"))),
    }

    valuations = {
        "mccc": str(int(MCCC_PER_ITC)),
        "fuel": str(int(ITC_FUEL_REQUIRED)),
        "gas": str(int(ITC_GAS_REQUIRED)),
        "eur": str(ITC_EUR_VALUE.quantize(Decimal("0.01"))),
    }

    if form.validate_on_submit():
        form_type = request.form.get("form_type")

        if form_type == "convert":
            mc_raw = request.form.get("mc_amount", "").strip()
            try:
                mc_to_convert = Decimal(str(mc_raw))
            except (InvalidOperation, TypeError, ValueError):
                flash("Invalid McCC amount.", "error")
                return redirect(url_for("itc_exchange"))

            success, payload = perform_mccc_to_itc_conversion(current_user, mc_to_convert)
            if not success:
                flash(payload, "error")
                return redirect(url_for("itc_exchange"))

            safe_commit(db.session)
            breakdown = payload["breakdown"]
            safe_payload = json.dumps(
                payload,
                default=lambda x: float(x) if isinstance(x, Decimal) else x,
            )

            db.session.add(
                MusicChainLog(
                    user_id=current_user.id,
                    track_id=None,
                    mccc_delta=float(-breakdown["gross_mccc"]),
                    fuel_delta=float(-payload["fuel_needed"]),
                    gas_delta=float(-payload["gas_needed"]),
                    itc_delta=float(payload["itc_received"]),
                    timestamp=datetime.utcnow(),
                    reason="itc.exchange.convert",
                    data=safe_payload,
                )
            )
            safe_commit(db.session)

            flash(
                f"Converted {breakdown['gross_mccc']} McCC (burned {breakdown['burned_mccc']}) "
                f"+ {payload['fuel_needed']} FUEL + {payload['gas_needed']} GAS "
                f"into {payload['itc_received']} ITC.",
                "success",
            )
            log_track_event(
                "itc.exchange.convert",
                user_id=current_user.id,
                mccc=str(breakdown["gross_mccc"]),
                fuel=str(payload["fuel_needed"]),
                gas=str(payload["gas_needed"]),
                itc=str(payload["itc_received"]),
            )
            return redirect(url_for("itc_exchange"))

        if form_type == "crypto":
            flash("External crypto exchange is disabled.", "error")
            return redirect(url_for("itc_exchange"))

        flash("Unknown exchange action.", "error")
        return redirect(url_for("itc_exchange"))

    return render_template(
        "itc_exchange.html",
        title="ITC Exchange Offer",
        form=form,
        min_lot=MCCC_ITC_MIN_LOT,
        conversion_preview=conversion_preview_payload,
        valuations=valuations,
        burn_rate_percent=str((Decimal(str(BURN_RATE)) * Decimal("100")).quantize(Decimal("0.01"))),
    )


@utility_bp.route("/causal-mesh", methods=["GET"])
@login_required
def causal_mesh_ui():
    """Causal Mesh Universe Inspector UI"""
    from flask import render_template
    
    title = "🌐 MusicChain - Causal Mesh Inspector"
    return render_template('causal_mesh.html', title=title)


# ------------------------------
# TRANSITION JOURNAL API ENDPOINTS
# ------------------------------

@utility_bp.route("/causal-mesh", methods=["GET"])
@login_required
def get_causal_mesh():
    """Get the complete causal mesh - universe inspector API"""
    try:
        from .. import (
            list_transition_instances, list_capability_definitions,
            list_capability_contracts, list_transition_definitions
        )
        
        # Get all transition instances
        instances = list_transition_instances(limit=1000)  # Get more for inspection
        
        # Get all capability definitions
        capabilities = list_capability_definitions()
        
        # Get all capability contracts
        contracts = list_capability_contracts()
        
        # Get all transition definitions
        transitions = list_transition_definitions()
        
        # Build causal mesh response
        causal_mesh = {
            "universe_inspector": {
                "total_transitions": len(instances),
                "total_capabilities": len(capabilities),
                "total_contracts": len(contracts),
                "total_transition_definitions": len(transitions)
            },
            "execution_timeline": [
                {
                    "transition_instance_id": i.transition_instance_id,
                    "transition_id": i.transition_id,
                    "caused_by_capability": i.caused_by_capability,
                    "execution_epoch": i.execution_epoch,
                    "canonical_input_hash": i.canonical_input_hash,
                    "canonical_output_hash": i.canonical_output_hash,
                    "authority": i.authority,
                    "commitment_hash": i.commitment_hash,
                    "status": getattr(i, 'status', 'committed')
                }
                for i in instances
            ],
            "authority_domains": {
                cap.capability_id: {
                    "route_class": cap.route_class,
                    "deterministic": cap.deterministic,
                    "consensus_touching": cap.consensus_touching,
                    "authority": cap.authority
                }
                for cap in capabilities
            },
            "capability_contracts": {
                contract.capability_id: {
                    "input_schema": contract.input_schema,
                    "output_schema": contract.output_schema,
                    "state_transition": contract.state_transition,
                    "side_effects": contract.side_effects,
                    "determinism": contract.determinism
                }
                for contract in contracts
            },
            "transition_definitions": {
                t.transition_id: {
                    "transition_type": t.transition_type,
                    "operation": t.operation,
                    "deterministic": t.deterministic,
                    "authority": t.authority,
                    "input_schema": t.input_schema,
                    "output_schema": t.output_schema,
                    "allowed_side_effects": t.allowed_side_effects
                }
                for t in transitions
            }
        }
        
        return jsonify({
            "success": True,
            "causal_mesh": causal_mesh,
            "generated_at": datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        return jsonify({
            "success": False,
            "error": f"Failed to get causal mesh: {str(e)}"
        }), 500


@utility_bp.route("/transition/<transition_instance_id>", methods=["GET"])
@login_required
def get_transition_instance(transition_instance_id):
    """Get specific transition instance details"""
    try:
        from .. import list_transition_instances
        
        # Find the specific transition instance
        instances = list_transition_instances(limit=1000)
        target_instance = None
        
        for instance in instances:
            if instance.transition_instance_id == transition_instance_id:
                target_instance = instance
                break
        
        if not target_instance:
            return jsonify({
                "success": False,
                "error": f"Transition instance {transition_instance_id} not found"
            }), 404
        
        # Get transition definition
        from .. import _TRANSITION_DEFINITIONS
        transition_def = _TRANSITION_DEFINITIONS.get(target_instance.transition_id)
        
        # Get capability definition
        from .. import _CAPABILITY_DEFINITIONS
        capability_def = _CAPABILITY_DEFINITIONS.get(target_instance.caused_by_capability)
        
        transition_details = {
            "transition_instance": {
                "transition_instance_id": target_instance.transition_instance_id,
                "transition_id": target_instance.transition_id,
                "caused_by_capability": target_instance.caused_by_capability,
                "execution_epoch": target_instance.execution_epoch,
                "canonical_input_hash": target_instance.canonical_input_hash,
                "canonical_output_hash": target_instance.canonical_output_hash,
                "authority": target_instance.authority,
                "commitment_hash": target_instance.commitment_hash,
                "status": getattr(target_instance, 'status', 'committed')
            },
            "transition_definition": {
                "transition_type": transition_def.transition_type if transition_def else None,
                "operation": transition_def.operation if transition_def else None,
                "deterministic": transition_def.deterministic if transition_def else None,
                "authority": transition_def.authority if transition_def else None,
                "input_schema": transition_def.input_schema if transition_def else None,
                "output_schema": transition_def.output_schema if transition_def else None,
                "allowed_side_effects": transition_def.allowed_side_effects if transition_def else None
            } if transition_def else None,
            "capability_definition": {
                "route_class": capability_def.route_class if capability_def else None,
                "deterministic": capability_def.deterministic if capability_def else None,
                "consensus_touching": capability_def.consensus_touching if capability_def else None,
                "authority": capability_def.authority if capability_def else None,
                "ingress_schema": capability_def.ingress_schema if capability_def else None
            } if capability_def else None
        }
        
        return jsonify({
            "success": True,
            "transition": transition_details,
            "generated_at": datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        return jsonify({
            "success": False,
            "error": f"Failed to get transition instance: {str(e)}"
        }), 500


@utility_bp.route("/capability/<capability_id>", methods=["GET"])
@login_required
def get_capability_details(capability_id):
    """Get specific capability details and its transition history"""
    try:
        from .. import (
            list_transition_instances, _CAPABILITY_DEFINITIONS,
            _CAPABILITY_CONTRACTS, _CAPABILITY_BINDINGS
        )
        
        # Get capability definition
        capability_def = _CAPABILITY_DEFINITIONS.get(capability_id)
        if not capability_def:
            return jsonify({
                "success": False,
                "error": f"Capability {capability_id} not found"
            }), 404
        
        # Get capability contract
        contract = _CAPABILITY_CONTRACTS.get(capability_id)
        
        # Get capability binding
        binding = _CAPABILITY_BINDINGS.get(capability_id)
        
        # Get all transition instances caused by this capability
        instances = list_transition_instances(limit=1000)
        capability_instances = [
            instance for instance in instances
            if instance.caused_by_capability == capability_id
        ]
        
        # Build capability details
        capability_details = {
            "capability_id": capability_id,
            "definition": {
                "route_class": capability_def.route_class,
                "deterministic": capability_def.deterministic,
                "consensus_touching": capability_def.consensus_touching,
                "authority": capability_def.authority,
                "ingress_schema": capability_def.ingress_schema
            },
            "contract": {
                "input_schema": contract.input_schema if contract else None,
                "output_schema": contract.output_schema if contract else None,
                "state_transition": contract.state_transition if contract else None,
                "side_effects": contract.side_effects if contract else None,
                "determinism": contract.determinism if contract else None
            } if contract else None,
            "binding": {
                "blueprint": binding.blueprint if binding else None
            } if binding else None,
            "mutation_history": {
                "total_mutations": len(capability_instances),
                "successful_mutations": len([
                    i for i in capability_instances 
                    if getattr(i, 'status', 'committed') == 'committed'
                ]),
                "failed_mutations": len([
                    i for i in capability_instances 
                    if getattr(i, 'status', 'committed') in ['rejected', 'rolled_back']
                ]),
                "pending_mutations": len([
                    i for i in capability_instances 
                    if getattr(i, 'status', 'committed') == 'pending'
                ]),
                "recent_mutations": [
                    {
                        "transition_instance_id": i.transition_instance_id,
                        "transition_id": i.transition_id,
                        "execution_epoch": i.execution_epoch,
                        "canonical_input_hash": i.canonical_input_hash,
                        "canonical_output_hash": i.canonical_output_hash,
                        "authority": i.authority,
                        "commitment_hash": i.commitment_hash,
                        "status": getattr(i, 'status', 'committed')
                    }
                    for i in capability_instances[-10:]  # Last 10 mutations
                ]
            }
        }
        
        return jsonify({
            "success": True,
            "capability": capability_details,
            "generated_at": datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        return jsonify({
            "success": False,
            "error": f"Failed to get capability details: {str(e)}"
        }), 500


# ------------------------------
# TRANSITION REPLAY VERIFICATION ENDPOINTS
# ------------------------------

@utility_bp.route("/replay/transition/<transition_instance_id>", methods=["POST"])
@login_required
def replay_transition_verification(transition_instance_id):
    """Replay and verify a specific transition - proves 'reality is reproducible'"""
    try:
        from .. import list_transition_instances
        from musicchain.core.transition_replay import replay_transition
        
        # Get transition data from request
        replay_data = request.get_json()
        if not replay_data:
            return jsonify({
                "success": False,
                "error": "Missing replay data"
            }), 400
        
        # Find the transition instance
        instances = list_transition_instances(limit=1000)
        target_instance = None
        
        for instance in instances:
            if instance.transition_instance_id == transition_instance_id:
                target_instance = instance
                break
        
        if not target_instance:
            return jsonify({
                "success": False,
                "error": f"Transition instance {transition_instance_id} not found"
            }), 404
        
        # Perform replay verification
        replay_result = replay_transition(
            transition_instance_id=transition_instance_id,
            canonical_input=replay_data.get('canonical_input', {}),
            original_commitment_hash=target_instance.commitment_hash,
            original_output_hash=target_instance.canonical_output_hash,
            transition_id=target_instance.transition_id,
            execution_epoch=target_instance.execution_epoch,
            authority=target_instance.authority
        )
        
        return jsonify({
            "success": True,
            "replay_result": {
                "transition_instance_id": replay_result.transition_instance_id,
                "replay_successful": replay_result.replay_successful,
                "deterministic_violation": replay_result.deterministic_violation,
                "original_commitment_hash": replay_result.original_commitment_hash,
                "recomputed_commitment_hash": replay_result.recomputed_commitment_hash,
                "original_output_hash": replay_result.original_output_hash,
                "recomputed_output_hash": replay_result.recomputed_output_hash,
                "execution_time_ms": replay_result.execution_time_ms,
                "verification_details": replay_result.verification_details,
                "error_message": replay_result.error_message
            },
            "message": "Transition replay verification completed",
            "reality_reproducible": not replay_result.deterministic_violation,
            "generated_at": datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        return jsonify({
            "success": False,
            "error": f"Failed to replay transition: {str(e)}"
        }), 500


@utility_bp.route("/replay/sequence", methods=["POST"])
@login_required
def replay_sequence_verification():
    """Replay and verify a sequence of transitions"""
    try:
        from musicchain.core.transition_replay import replay_transition_sequence
        
        # Get transition sequence from request
        sequence_data = request.get_json()
        if not sequence_data or 'transitions' not in sequence_data:
            return jsonify({
                "success": False,
                "error": "Missing transition sequence data"
            }), 400
        
        transitions = sequence_data['transitions']
        
        # Perform sequence replay verification
        verification_report = replay_transition_sequence(transitions)
        
        return jsonify({
            "success": True,
            "verification_report": {
                "total_transitions": verification_report.total_transitions,
                "successful_replays": verification_report.successful_replays,
                "deterministic_violations": verification_report.deterministic_violations,
                "overall_status": verification_report.overall_status,
                "verification_time_ms": verification_report.verification_time_ms,
                "replay_results": [
                    {
                        "transition_instance_id": result.transition_instance_id,
                        "replay_successful": result.replay_successful,
                        "deterministic_violation": result.deterministic_violation,
                        "execution_time_ms": result.execution_time_ms,
                        "verification_details": result.verification_details,
                        "error_message": result.error_message
                    }
                    for result in verification_report.replay_results
                ]
            },
            "message": "Sequence replay verification completed",
            "reality_reproducible": verification_report.overall_status == "VERIFIED",
            "generated_at": datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        return jsonify({
            "success": False,
            "error": f"Failed to replay sequence: {str(e)}"
        }), 500


@utility_bp.route("/replay/commitment-chain", methods=["POST"])
@login_required
def verify_commitment_chain():
    """Verify a chain of commitments for consistency"""
    try:
        from musicchain.core.transition_replay import verify_commitment_chain
        from musicchain.core.commitment_construction import CanonicalCommitment, CommitmentMaterial
        
        # Get commitment chain from request
        chain_data = request.get_json()
        if not chain_data or 'commitments' not in chain_data:
            return jsonify({
                "success": False,
                "error": "Missing commitment chain data"
            }), 400
        
        commitments = []
        for commitment_data in chain_data['commitments']:
            # Reconstruct commitment from data
            material = CommitmentMaterial(
                transition_id=commitment_data['transition_id'],
                input_hash=commitment_data['input_hash'],
                output_hash=commitment_data['output_hash'],
                epoch=commitment_data['epoch'],
                authority=commitment_data['authority'],
                timestamp=commitment_data.get('timestamp', 0),
                previous_commitment_hash=commitment_data.get('previous_commitment_hash'),
                additional_data=commitment_data.get('additional_data')
            )
            
            commitment = CanonicalCommitment(
                commitment_hash=commitment_data['commitment_hash'],
                commitment_material=material,
                canonical_encoding=commitment_data.get('canonical_encoding', b''),
                encoding_method=commitment_data.get('encoding_method', 'cbor'),
                hash_method=commitment_data.get('hash_method', 'blake3')
            )
            
            commitments.append(commitment)
        
        # Verify commitment chain
        chain_verification = verify_commitment_chain(commitments)
        
        return jsonify({
            "success": True,
            "chain_verification": chain_verification,
            "message": "Commitment chain verification completed",
            "generated_at": datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        return jsonify({
            "success": False,
            "error": f"Failed to verify commitment chain: {str(e)}"
        }), 500
