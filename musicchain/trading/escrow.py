"""Atomic Trade-Offer Escrow V1 lifecycle helpers.

Rules:
1. create_trade_offer_escrow:
   Deducts ``amount_from`` immediately from the offerer's balance into the
   offer's locked escrow (alongside PIA/TIA creation fees).
2. cancel_trade_offer_escrow:
   Transitions an ``open`` offer to ``cancelled`` under a row lock, burns a
   configurable share to the MusicChain economy, and refunds the remainder
   to the offerer. Never touches any other user.
3. accept_trade_offer_escrow:
   Transitions an ``open`` offer to ``accepted`` under row locks, deducts
   ``amount_to`` (and PIA/TIA acceptance fees) from the accepter, transfers
   ``amount_from - fee`` from escrow to the accepter, and ``amount_to - fee``
   to the offerer without charging the offerer a second time.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
from typing import Any, Mapping, Optional

from blockchain_models import (
    MusicChain,
    MusicChainLog,
    TradeHistory,
    TradeOffer,
    TransactionModel,
    User,
)

VALID_TRADE_RESOURCES = frozenset({"mccc", "fuel", "gas", "pinteraction", "tinteraction"})
INTEGER_RESOURCES = frozenset({"pinteraction", "tinteraction"})
TREASURY_RESOURCES = frozenset({"mccc", "fuel", "gas", "money"})

DEFAULT_TRADE_FEE_RATE = Decimal("0.065")
DEFAULT_PIA_COST = 5
DEFAULT_TIA_COST = 3
DEFAULT_OFFER_EXPIRY_DAYS = 7

DEFAULT_CANCEL_BURN_RATES: dict[str, Decimal] = {
    "mccc": Decimal("0.01"),
    "fuel": Decimal("0.01"),
    "gas": Decimal("0.01"),
    "money": Decimal("0.01"),
    "pinteraction": Decimal("5"),
    "tinteraction": Decimal("3"),
}


@dataclass
class EscrowResult:
    ok: bool
    status_code: int = 200
    error: str = ""
    reason: str = ""
    offer: Optional[TradeOffer] = None
    trade: Optional[TradeHistory] = None
    tx: Optional[TransactionModel] = None
    burn_amount: Decimal = Decimal("0")
    refund_amount: Decimal = Decimal("0")
    fee_creator: Decimal = Decimal("0")
    fee_accepter: Decimal = Decimal("0")
    net_to_creator: Decimal = Decimal("0")
    net_to_accepter: Decimal = Decimal("0")


def _to_decimal(val: Any) -> Decimal:
    if isinstance(val, Decimal):
        return val
    if val is None or val == "":
        return Decimal("0")
    return Decimal(str(val))


def _utcnow_naive(now: Optional[datetime] = None) -> datetime:
    if now is None:
        return datetime.now(timezone.utc).replace(tzinfo=None)
    if now.tzinfo is not None:
        return now.astimezone(timezone.utc).replace(tzinfo=None)
    return now


def _set_balance(user: User, resource: str, new_value: Decimal) -> None:
    field = f"{resource}_balance"
    current = getattr(user, field, None)
    if resource in INTEGER_RESOURCES:
        setattr(user, field, int(round(float(new_value))))
    elif isinstance(current, Decimal):
        setattr(user, field, new_value)
    else:
        setattr(user, field, float(new_value))


def _credit_musicchain(session, resource: str, amount: Decimal, *, user_id: int, reason: str) -> None:
    if amount <= 0:
        return
    if resource in TREASURY_RESOURCES:
        mc = session.query(MusicChain).first()
        if mc is not None:
            field = f"musicchain_balance_{resource}"
            cur = _to_decimal(getattr(mc, field, 0))
            if isinstance(getattr(mc, field, None), Decimal):
                setattr(mc, field, cur + amount)
            else:
                setattr(mc, field, float(cur + amount))

    if resource in {"mccc", "fuel", "gas"}:
        session.add(
            MusicChainLog(
                user_id=int(user_id),
                track_id=None,
                fuel_delta=float(amount) if resource == "fuel" else 0.0,
                gas_delta=float(amount) if resource == "gas" else 0.0,
                mccc_delta=float(amount) if resource == "mccc" else 0.0,
                itc_delta=0.0,
                reason=reason,
                timestamp=datetime.now(timezone.utc),
            )
        )


def _lock_users(session, *user_ids: int) -> dict[int, User]:
    locked: dict[int, User] = {}
    for uid in sorted({int(u) for u in user_ids if u is not None}):
        row = session.query(User).filter(User.id == uid).with_for_update().first()
        if row is not None:
            locked[uid] = row
    return locked


def verify_eventchain_trading_gate(session) -> EscrowResult | None:
    """Enforce EventChain check_trading_gate against live DB blocks & MusicChain reserves."""
    from blockchain_models import I3Block, MusicChain
    from musicchain.events.event_chain_foundation import check_trading_gate

    mc = session.query(MusicChain).order_by(MusicChain.id.asc()).first()
    if mc is None:
        return EscrowResult(
            ok=False,
            status_code=403,
            error="Trading gate blocked: MusicChain treasury unavailable.",
            reason="trading_gate_blocked",
        )
    block_count = session.query(I3Block).count()
    fuel_res = getattr(mc, "musicchain_balance_fuel", 0) or 0
    gas_res = getattr(mc, "musicchain_balance_gas", 0) or 0
    gate_ok, reasons = check_trading_gate(
        completed_genesis_blocks=int(block_count),
        fuel_reserve=fuel_res,
        gas_reserve=gas_res,
        treasury_audit_passed=True,
    )
    if not gate_ok:
        return EscrowResult(
            ok=False,
            status_code=403,
            error=f"Trading gate blocked: {'; '.join(reasons)}",
            reason="trading_gate_blocked",
        )
    return None


def create_trade_offer_escrow(
    session,
    *,
    user_id: int,
    resource_from: str,
    amount_from: Any,
    resource_to: str,
    amount_to: Any,
    pia_cost: int = DEFAULT_PIA_COST,
    tia_cost: int = DEFAULT_TIA_COST,
    enforce_trading_gate: bool = False,
    expires_in_days: Optional[int] = DEFAULT_OFFER_EXPIRY_DAYS,
    now: Optional[datetime] = None,
) -> EscrowResult:
    """Reserve ``amount_from`` from the offerer into a newly created open offer."""
    try:
        amount_from_dec = _to_decimal(amount_from)
        amount_to_dec = _to_decimal(amount_to)
    except Exception:
        return EscrowResult(ok=False, status_code=400, error="Invalid amount entered.", reason="invalid_amount")

    if not amount_from_dec.is_finite() or not amount_to_dec.is_finite() or amount_from_dec <= 0 or amount_to_dec <= 0:
        return EscrowResult(ok=False, status_code=400, error="Amounts must be finite and positive.", reason="non_positive_amount")

    if resource_from == resource_to:
        return EscrowResult(
            ok=False, status_code=400, error="Resources must be different for trading.", reason="same_resource"
        )

    if resource_from not in VALID_TRADE_RESOURCES or resource_to not in VALID_TRADE_RESOURCES:
        return EscrowResult(ok=False, status_code=400, error="Invalid resource selected.", reason="invalid_resource")

    if resource_from in INTEGER_RESOURCES and amount_from_dec != amount_from_dec.to_integral_value():
        return EscrowResult(
            ok=False,
            status_code=400,
            error=f"{resource_from} amount must be a whole number.",
            reason="non_integer_interaction_amount",
        )
    if resource_to in INTEGER_RESOURCES and amount_to_dec != amount_to_dec.to_integral_value():
        return EscrowResult(
            ok=False,
            status_code=400,
            error=f"{resource_to} amount must be a whole number.",
            reason="non_integer_interaction_amount",
        )

    users = _lock_users(session, user_id)
    offerer = users.get(int(user_id))
    if offerer is None:
        return EscrowResult(ok=False, status_code=404, error="User not found.", reason="user_not_found")

    from musicchain.security.i3_guardian import enforce_guardian_or_fail_closed

    decision = enforce_guardian_or_fail_closed(session, user_id=int(user_id), scope="trading")
    if not decision.allowed:
        return EscrowResult(
            ok=False,
            status_code=403,
            error=f"Trading restricted by I3 Guardian: {decision.reason}",
            reason="guardian_restricted",
        )
    if enforce_trading_gate:
        gate_err = verify_eventchain_trading_gate(session)
        if gate_err is not None:
            return gate_err

    bal_field = f"{resource_from}_balance"
    if getattr(offerer, bal_field, None) is None and not hasattr(offerer, bal_field):
        return EscrowResult(ok=False, status_code=400, error="Invalid resource to give.", reason="missing_balance_field")

    sender_balance = _to_decimal(getattr(offerer, bal_field, 0))
    pia_bal = int(offerer.pinteraction_balance or 0)
    tia_bal = int(offerer.tinteraction_balance or 0)

    required_pia = pia_cost + (int(amount_from_dec) if resource_from == "pinteraction" else 0)
    required_tia = tia_cost + (int(amount_from_dec) if resource_from == "tinteraction" else 0)

    if pia_bal < required_pia or tia_bal < required_tia:
        return EscrowResult(
            ok=False,
            status_code=400,
            error=f"Insufficient interaction balance. Need {pia_cost} PIA and {tia_cost} TIA.",
            reason="insufficient_pia_tia",
        )

    if sender_balance < amount_from_dec:
        return EscrowResult(
            ok=False,
            status_code=400,
            error=f"Insufficient {resource_from} balance to create this offer.",
            reason="insufficient_balance",
        )

    # Reserve amount_from into escrow immediately (and deduct PIA/TIA creation fee).
    if resource_from == "pinteraction":
        offerer.pinteraction_balance = pia_bal - required_pia
        offerer.tinteraction_balance = tia_bal - tia_cost
    elif resource_from == "tinteraction":
        offerer.pinteraction_balance = pia_bal - pia_cost
        offerer.tinteraction_balance = tia_bal - required_tia
    else:
        _set_balance(offerer, resource_from, sender_balance - amount_from_dec)
        offerer.pinteraction_balance = pia_bal - pia_cost
        offerer.tinteraction_balance = tia_bal - tia_cost

    now_utc = _utcnow_naive(now)
    expires_at = None
    if expires_in_days is not None and int(expires_in_days) > 0:
        expires_at = now_utc + timedelta(days=int(expires_in_days))

    offer = TradeOffer(
        user_from_id=offerer.id,
        resource_from=resource_from,
        amount_from=float(amount_from_dec),
        resource_to=resource_to,
        amount_to=float(amount_to_dec),
        status="open",
        expires_at=expires_at,
    )
    session.add(offer)
    session.flush()

    tx = TransactionModel(
        from_user=offerer.id,
        to_user=offerer.id,
        track_id=None,
        amount=float(amount_from_dec),
        tx_type="trade_offer_create",
        user_id=offerer.id,
        data=json.dumps({
            "offer_id": offer.id,
            "action": "create",
            "resource_from": resource_from,
            "escrow_reserved": float(amount_from_dec),
            "resource_to": resource_to,
            "amount_to": float(amount_to_dec),
            "expires_at": expires_at.isoformat() if expires_at is not None else None,
            "PIA": -int(pia_cost),
            "TIA": -int(tia_cost),
        }),
        timestamp=now_utc,
    )
    session.add(tx)
    return EscrowResult(ok=True, offer=offer, tx=tx)


def cancel_trade_offer_escrow(
    session,
    *,
    offer_id: Any,
    user_id: int,
    burn_rates: Optional[Mapping[str, Any]] = None,
) -> EscrowResult:
    """Cancel an ``open`` offer under row locks, burning a share and refunding the rest."""
    try:
        oid = int(offer_id)
    except (TypeError, ValueError):
        return EscrowResult(ok=False, status_code=400, error="Invalid or already processed offer.", reason="invalid_offer")

    offer = session.query(TradeOffer).filter(TradeOffer.id == oid).with_for_update().first()
    if not offer or int(offer.user_from_id) != int(user_id) or offer.status != "open":
        return EscrowResult(
            ok=False,
            status_code=400,
            error="Invalid or already processed offer.",
            reason="invalid_or_not_open",
        )

    users = _lock_users(session, offer.user_from_id)
    offerer = users.get(int(offer.user_from_id))
    if offerer is None:
        return EscrowResult(ok=False, status_code=404, error="Offer creator not found.", reason="user_not_found")

    amount_from_dec = _to_decimal(offer.amount_from)
    if amount_from_dec <= 0:
        return EscrowResult(ok=False, status_code=400, error="Invalid escrow amount.", reason="invalid_escrow")

    rates = dict(DEFAULT_CANCEL_BURN_RATES)
    if burn_rates:
        for k, v in burn_rates.items():
            rates[str(k)] = _to_decimal(v)

    resource = str(offer.resource_from or "").lower()
    rate = _to_decimal(rates.get(resource, Decimal("0")))
    if resource in INTEGER_RESOURCES:
        burn_amount = min(amount_from_dec, max(Decimal("0"), rate))
    else:
        burn_amount = min(amount_from_dec, max(Decimal("0"), (amount_from_dec * rate).quantize(Decimal("0.00000001"))))

    refund_amount = max(Decimal("0"), amount_from_dec - burn_amount)

    current_balance = _to_decimal(getattr(offerer, f"{resource}_balance", 0))
    _set_balance(offerer, resource, current_balance + refund_amount)
    _credit_musicchain(session, resource, burn_amount, user_id=offerer.id, reason="trade_offer_cancel_burn")

    offer.status = "cancelled"

    tx = TransactionModel(
        from_user=offerer.id,
        to_user=offerer.id,
        track_id=None,
        amount=float(refund_amount),
        tx_type="trade_offer_cancel",
        user_id=offerer.id,
        data=json.dumps({
            "offer_id": offer.id,
            "action": "cancel",
            "resource_from": resource,
            "escrow_amount": float(amount_from_dec),
            "refund_amount": float(refund_amount),
            "burn_amount": float(burn_amount),
        }),
        timestamp=datetime.utcnow(),
    )
    session.add(tx)
    return EscrowResult(
        ok=True,
        offer=offer,
        tx=tx,
        burn_amount=burn_amount,
        refund_amount=refund_amount,
    )


def accept_trade_offer_escrow(
    session,
    *,
    offer_id: Any,
    accepter_id: int,
    fee_rate: Decimal = DEFAULT_TRADE_FEE_RATE,
    pia_cost: int = DEFAULT_PIA_COST,
    tia_cost: int = DEFAULT_TIA_COST,
    signed_deltas_builder=None,
    enforce_trading_gate: bool = False,
    now: Optional[datetime] = None,
) -> EscrowResult:
    """Atomically settle an ``open`` offer using the offerer's already-escrowed ``amount_from``."""
    try:
        oid = int(offer_id)
    except (TypeError, ValueError):
        return EscrowResult(ok=False, status_code=400, error="Offer not available.", reason="not_available")

    offer = session.query(TradeOffer).filter(TradeOffer.id == oid).with_for_update().first()
    if not offer or offer.status != "open":
        return EscrowResult(ok=False, status_code=400, error="Offer not available.", reason="not_available")

    now_utc = _utcnow_naive(now)
    offer_expiry = getattr(offer, "expires_at", None)
    if offer_expiry is not None and now_utc >= _utcnow_naive(offer_expiry):
        return EscrowResult(
            ok=False,
            status_code=400,
            error="Trade offer has expired.",
            reason="offer_expired",
        )

    if int(offer.user_from_id) == int(accepter_id):
        return EscrowResult(ok=False, status_code=400, error="Cannot accept your own trade offer.", reason="self_trade")

    from musicchain.security.i3_guardian import enforce_guardian_or_fail_closed

    decision = enforce_guardian_or_fail_closed(session, user_id=int(accepter_id), scope="trading")
    if not decision.allowed:
        return EscrowResult(
            ok=False,
            status_code=403,
            error=f"Trading restricted by I3 Guardian: {decision.reason}",
            reason="guardian_restricted",
        )
    if enforce_trading_gate:
        gate_err = verify_eventchain_trading_gate(session)
        if gate_err is not None:
            return gate_err

    if offer.resource_from not in VALID_TRADE_RESOURCES or offer.resource_to not in VALID_TRADE_RESOURCES:
        return EscrowResult(ok=False, status_code=400, error="Invalid resource in trade offer.", reason="invalid_resource")

    users = _lock_users(session, offer.user_from_id, accepter_id)
    creator_user = users.get(int(offer.user_from_id))
    accepter_user = users.get(int(accepter_id))
    if not creator_user or not accepter_user:
        return EscrowResult(ok=False, status_code=400, error="Offer creator not found.", reason="creator_not_found")

    amount_from_dec = _to_decimal(offer.amount_from)
    amount_to_dec = _to_decimal(offer.amount_to)

    fee_creator = (amount_to_dec * fee_rate).quantize(Decimal("0.0001"))
    fee_accepter = (amount_from_dec * fee_rate).quantize(Decimal("0.0001"))
    net_to_creator = amount_to_dec - fee_creator
    net_to_accepter = amount_from_dec - fee_accepter

    accepter_bal_to = _to_decimal(getattr(accepter_user, f"{offer.resource_to}_balance", 0))
    pia_bal = int(accepter_user.pinteraction_balance or 0)
    tia_bal = int(accepter_user.tinteraction_balance or 0)

    required_pia = pia_cost + (int(amount_to_dec) if offer.resource_to == "pinteraction" else 0)
    required_tia = tia_cost + (int(amount_to_dec) if offer.resource_to == "tinteraction" else 0)

    if accepter_bal_to < amount_to_dec:
        return EscrowResult(
            ok=False,
            status_code=400,
            error=f"Insufficient {offer.resource_to} balance to accept this offer.",
            reason="insufficient_acceptor_balance",
        )

    if pia_bal < required_pia or tia_bal < required_tia:
        return EscrowResult(
            ok=False,
            status_code=400,
            error=f"Insufficient interaction balance. Need {pia_cost} PIA and {tia_cost} TIA.",
            reason="insufficient_pia_tia",
        )

    # Deduct amount_to + PIA/TIA fees from accepter only (offerer already paid amount_from into escrow!).
    _set_balance(accepter_user, offer.resource_to, accepter_bal_to - amount_to_dec)
    accepter_user.pinteraction_balance = int(accepter_user.pinteraction_balance or 0) - pia_cost
    accepter_user.tinteraction_balance = int(accepter_user.tinteraction_balance or 0) - tia_cost

    # Release escrowed amount_from (minus fee) to accepter.
    accepter_bal_from = _to_decimal(getattr(accepter_user, f"{offer.resource_from}_balance", 0))
    _set_balance(accepter_user, offer.resource_from, accepter_bal_from + net_to_accepter)

    # Credit amount_to (minus fee) to offerer.
    creator_bal_to = _to_decimal(getattr(creator_user, f"{offer.resource_to}_balance", 0))
    _set_balance(creator_user, offer.resource_to, creator_bal_to + net_to_creator)

    # Credit fees to MusicChain treasury.
    _credit_musicchain(session, offer.resource_to, fee_creator, user_id=accepter_user.id, reason="trade_fee_creator")
    _credit_musicchain(session, offer.resource_from, fee_accepter, user_id=accepter_user.id, reason="trade_fee_accepter")

    offer.status = "accepted"

    trade = TradeHistory(
        user_from_id=offer.user_from_id,
        user_to_id=accepter_user.id,
        resource_from=offer.resource_from,
        amount_from=float(amount_from_dec),
        resource_to=offer.resource_to,
        amount_to=float(amount_to_dec),
        traded_at=datetime.utcnow(),
    )
    session.add(trade)

    signed_deltas = (
        signed_deltas_builder(
            offer.user_from_id,
            accepter_user.id,
            offer.resource_from,
            float(amount_from_dec),
            offer.resource_to,
            float(amount_to_dec),
            float(fee_creator),
            float(fee_accepter),
        )
        if signed_deltas_builder is not None
        else []
    )

    tx = TransactionModel(
        from_user=accepter_user.id,
        to_user=offer.user_from_id,
        track_id=None,
        amount=float(amount_to_dec),
        tx_type="trade_accept",
        user_id=accepter_user.id,
        data=json.dumps({
            "resource_from": offer.resource_from,
            "amount_from": float(amount_from_dec),
            "net_amount_from": float(net_to_accepter),
            "fee_on_from": float(fee_accepter),
            "resource_to": offer.resource_to,
            "amount_to": float(amount_to_dec),
            "net_amount_to": float(net_to_creator),
            "fee_on_to": float(fee_creator),
            "offer_id": offer.id,
            "action": "accept",
            "FUEL": 0,
            "GAS": 0,
            "McCC": 0,
            "PIA": -(int(pia_cost) * 2),
            "TIA": -(int(tia_cost) * 2),
            "emoji": "💱",
            "signed_deltas": signed_deltas,
        }),
        timestamp=datetime.utcnow(),
    )
    session.add(tx)
    session.flush()

    return EscrowResult(
        ok=True,
        offer=offer,
        trade=trade,
        tx=tx,
        fee_creator=fee_creator,
        fee_accepter=fee_accepter,
        net_to_creator=net_to_creator,
        net_to_accepter=net_to_accepter,
    )


def expire_trade_offer_escrow(
    session,
    *,
    offer_id: Any,
    now: Optional[datetime] = None,
    burn_on_expiry: bool = False,
    burn_rates: Optional[Mapping[str, Any]] = None,
) -> EscrowResult:
    """Atomically expire a stale ``open`` offer under row locks and refund escrowed funds once."""
    try:
        oid = int(offer_id)
    except (TypeError, ValueError):
        return EscrowResult(ok=False, status_code=400, error="Invalid trade offer.", reason="invalid_offer")

    offer = session.query(TradeOffer).filter(TradeOffer.id == oid).with_for_update().first()
    if not offer or offer.status != "open":
        return EscrowResult(
            ok=False,
            status_code=400,
            error="Offer is no longer open.",
            reason="invalid_or_not_open",
        )

    now_utc = _utcnow_naive(now)
    offer_expiry = getattr(offer, "expires_at", None)
    if offer_expiry is None or now_utc < _utcnow_naive(offer_expiry):
        return EscrowResult(
            ok=False,
            status_code=400,
            error="Offer has not expired yet.",
            reason="not_expired",
        )

    users = _lock_users(session, offer.user_from_id)
    offerer = users.get(int(offer.user_from_id))
    if offerer is None:
        return EscrowResult(ok=False, status_code=404, error="Offer creator not found.", reason="user_not_found")

    amount_from_dec = _to_decimal(offer.amount_from)
    if amount_from_dec <= 0:
        return EscrowResult(ok=False, status_code=400, error="Invalid escrow amount.", reason="invalid_escrow")

    resource = str(offer.resource_from or "").lower()
    burn_amount = Decimal("0")
    if burn_on_expiry:
        rates = dict(DEFAULT_CANCEL_BURN_RATES)
        if burn_rates:
            for k, v in burn_rates.items():
                rates[str(k)] = _to_decimal(v)
        rate = _to_decimal(rates.get(resource, Decimal("0")))
        if resource in INTEGER_RESOURCES:
            burn_amount = min(amount_from_dec, max(Decimal("0"), rate))
        else:
            burn_amount = min(amount_from_dec, max(Decimal("0"), (amount_from_dec * rate).quantize(Decimal("0.00000001"))))

    refund_amount = max(Decimal("0"), amount_from_dec - burn_amount)

    current_balance = _to_decimal(getattr(offerer, f"{resource}_balance", 0))
    _set_balance(offerer, resource, current_balance + refund_amount)
    if burn_amount > 0:
        _credit_musicchain(session, resource, burn_amount, user_id=offerer.id, reason="trade_offer_expire_burn")

    offer.status = "expired"

    tx = TransactionModel(
        from_user=offerer.id,
        to_user=offerer.id,
        track_id=None,
        amount=float(refund_amount),
        tx_type="trade_offer_expire",
        user_id=offerer.id,
        data=json.dumps({
            "offer_id": offer.id,
            "action": "expire",
            "resource_from": resource,
            "escrow_amount": float(amount_from_dec),
            "refund_amount": float(refund_amount),
            "burn_amount": float(burn_amount),
            "expired_at": now_utc.isoformat(),
        }),
        timestamp=now_utc,
    )
    session.add(tx)
    session.flush()
    return EscrowResult(
        ok=True,
        offer=offer,
        tx=tx,
        burn_amount=burn_amount,
        refund_amount=refund_amount,
    )


def expire_stale_trade_offers(
    session,
    *,
    now: Optional[datetime] = None,
    limit: int = 100,
    burn_on_expiry: bool = False,
) -> list[EscrowResult]:
    """Expire up to ``limit`` open offers whose ``expires_at`` has passed."""
    now_utc = _utcnow_naive(now)
    bounded_limit = max(1, min(int(limit or 100), 500))
    stale_ids = [
        row[0]
        for row in (
            session.query(TradeOffer.id)
            .filter(
                TradeOffer.status == "open",
                TradeOffer.expires_at.isnot(None),
                TradeOffer.expires_at <= now_utc,
            )
            .order_by(TradeOffer.expires_at.asc(), TradeOffer.id.asc())
            .limit(bounded_limit)
            .all()
        )
    ]
    results: list[EscrowResult] = []
    for oid in stale_ids:
        res = expire_trade_offer_escrow(
            session,
            offer_id=oid,
            now=now_utc,
            burn_on_expiry=burn_on_expiry,
        )
        if res.ok:
            results.append(res)
    return results


def format_offer_expiry_countdown(
    expires_at: Optional[datetime],
    *,
    now: Optional[datetime] = None,
) -> str:
    """Format a human-readable countdown badge label for an open trade offer."""
    if expires_at is None:
        return "No expiry"
    now_utc = _utcnow_naive(now)
    exp_utc = _utcnow_naive(expires_at)
    delta_secs = int((exp_utc - now_utc).total_seconds())
    if delta_secs <= 0:
        return "Expiring"
    days, rem = divmod(delta_secs, 86400)
    hours, rem = divmod(rem, 3600)
    mins = max(1, rem // 60)
    if days > 0:
        return f"Expires in {days}d {hours}h"
    if hours > 0:
        return f"Expires in {hours}h {mins}m"
    return f"Expires in {mins}m"
