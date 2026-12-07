"""31-day settlement epochs + optional Ethereum anchoring."""

from __future__ import annotations

import logging
import os
from datetime import date, datetime, timedelta
from typing import Any

from datetime_utils import today_berlin, to_berlin

from musicchain.economics.layer_identity import (
    compute_replay_hash,
    merkle_root,
    sha256_hex,
)
from musicchain.economics.settlement_lifecycle import (
    ANCHORED,
    ANCHORING,
    CREATED,
    FAILED,
    LOCAL_ONLY,
    READY_FOR_ANCHOR,
    SEALED,
    normalize_lifecycle_state,
    transition,
)
from musicchain.models.economic_history_store import (
    EthereumSettlementEpoch,
    ITCBirthCertificate,
)

logger = logging.getLogger(__name__)

SETTLEMENT_EPOCH_DAYS = 31
ANCHOR_START_DATE = date(2025, 1, 1)
SETTLEMENT_MAGIC = b"MC3SETTLE"


def epoch_index_for_day(day: date) -> int:
    delta = (day - ANCHOR_START_DATE).days
    if delta < 0:
        return 0
    return delta // SETTLEMENT_EPOCH_DAYS


def epoch_bounds(epoch_index: int) -> tuple[date, date]:
    start = ANCHOR_START_DATE + timedelta(days=int(epoch_index) * SETTLEMENT_EPOCH_DAYS)
    end = start + timedelta(days=SETTLEMENT_EPOCH_DAYS)
    return start, end


def completed_epoch_index(today: date | None = None) -> int | None:
    """Latest fully completed 31-day epoch (exclusive end <= today)."""
    today = today or today_berlin()
    current = epoch_index_for_day(today)
    epoch_start, epoch_end = epoch_bounds(current)
    if today >= epoch_end:
        return current
    if current <= 0:
        return None
    return current - 1


def _apply_lifecycle(settlement: EthereumSettlementEpoch, target: str) -> str:
    current = normalize_lifecycle_state(settlement.lifecycle_state, settlement.anchor_status)
    next_state = transition(current, target)
    settlement.lifecycle_state = next_state
    settlement.anchor_status = next_state
    return next_state


def _certificate_born_date(cert: ITCBirthCertificate) -> date | None:
    if cert.created_at:
        return to_berlin(cert.created_at).date()
    manifest = cert.manifest_json or {}
    raw = manifest.get("born_at")
    if not raw:
        return None
    try:
        return to_berlin(datetime.fromisoformat(str(raw).replace("Z", ""))).date()
    except (TypeError, ValueError):
        return None


def _certificate_in_epoch(cert: ITCBirthCertificate, start: date, end: date) -> bool:
    born = _certificate_born_date(cert)
    if born is None:
        return False
    return start <= born < end


def collect_epoch_certificates(session, epoch_index: int) -> list[ITCBirthCertificate]:
    start, end = epoch_bounds(epoch_index)
    rows = (
        session.query(ITCBirthCertificate)
        .filter(ITCBirthCertificate.settlement_epoch_id.is_(None))
        .order_by(ITCBirthCertificate.main_index.asc())
        .all()
    )
    return [row for row in rows if _certificate_in_epoch(row, start, end)]


def build_epoch_manifest(epoch_index: int, certificates: list[ITCBirthCertificate]) -> dict[str, Any]:
    start, end = epoch_bounds(epoch_index)
    snapshot_hashes = [c.snapshot_hash for c in certificates if c.snapshot_hash]
    main_hashes = [c.mainblock_hash for c in certificates if c.mainblock_hash]

    totals = {
        "itc_minted": 0.0,
        "mccc": 0.0,
        "fuel": 0.0,
        "gas": 0.0,
        "interactions": 0,
        "chunks": 0,
        "i3_blocks": 0,
        "main_blocks": len(certificates),
    }
    triad = {"activist": 0.0, "creator": 0.0, "musicchain": 0.0}

    for cert in certificates:
        manifest = cert.manifest_json or {}
        resources = manifest.get("resources") or {}
        lineage = manifest.get("lineage") or {}
        mix = manifest.get("triad") or {}
        totals["itc_minted"] += float(resources.get("itc_minted") or 0)
        totals["mccc"] += float(resources.get("mccc") or 0)
        totals["fuel"] += float(resources.get("fuel") or 0)
        totals["gas"] += float(resources.get("gas") or 0)
        totals["interactions"] += int(lineage.get("interactions") or 0)
        totals["chunks"] += int(lineage.get("chunks") or 0)
        totals["i3_blocks"] += int(lineage.get("i3_blocks") or 0)
        for key in triad:
            triad[key] += float(mix.get(key) or 0)

    if certificates:
        count = len(certificates)
        triad = {k: round(v / count, 1) for k, v in triad.items()}

    settlement_root = merkle_root(snapshot_hashes) if snapshot_hashes else sha256_hex(
        "empty_epoch", epoch_index, start.isoformat()
    )

    body = {
        "settlement_type": "ethereum_settlement_epoch",
        "epoch_index": epoch_index,
        "epoch_start": start.isoformat(),
        "epoch_end": end.isoformat(),
        "epoch_days": SETTLEMENT_EPOCH_DAYS,
        "certificate_count": len(certificates),
        "certificate_ids": [int(c.id) for c in certificates],
        "certificate_serials": [c.certificate_serial for c in certificates if c.certificate_serial],
        "snapshot_hashes": snapshot_hashes,
        "mainblock_hashes": main_hashes,
        "replay_hash": compute_replay_hash(snapshot_hashes + main_hashes),
        "totals": totals,
        "triad_avg": triad,
    }
    body["settlement_root_hash"] = settlement_root
    return body


def anchor_settlement_on_ethereum(
    settlement_root_hash: str,
    epoch_index: int,
) -> dict[str, Any]:
    """
    Anchor settlement root on Ethereum via calldata transaction.
    Requires ETH_SETTLEMENT_RPC_URL and ETH_SETTLEMENT_PRIVATE_KEY.
    """
    rpc = os.getenv("ETH_SETTLEMENT_RPC_URL") or os.getenv("ETHEREUM_RPC_URL")
    private_key = os.getenv("ETH_SETTLEMENT_PRIVATE_KEY")
    chain_id = int(os.getenv("ETH_SETTLEMENT_CHAIN_ID", "1"))

    if not rpc or not private_key:
        return {
            "anchor_status": LOCAL_ONLY,
            "lifecycle_state": LOCAL_ONLY,
            "reason": "ETH_SETTLEMENT_RPC_URL / ETH_SETTLEMENT_PRIVATE_KEY not configured",
        }

    try:
        from eth_account import Account
        from web3 import Web3
    except ImportError:
        return {
            "anchor_status": LOCAL_ONLY,
            "lifecycle_state": LOCAL_ONLY,
            "reason": "Install web3 and eth-account for live Ethereum anchors",
        }

    root_hex = settlement_root_hash.replace("0x", "")
    if len(root_hex) < 64:
        root_hex = (root_hex + "0" * 64)[:64]
    calldata = SETTLEMENT_MAGIC + int(epoch_index).to_bytes(4, "big", signed=False) + bytes.fromhex(root_hex[:64])

    try:
        w3 = Web3(Web3.HTTPProvider(rpc, request_kwargs={"timeout": 60}))
        if not w3.is_connected():
            return {
                "anchor_status": FAILED,
                "lifecycle_state": FAILED,
                "reason": "Ethereum RPC unreachable",
            }

        account = Account.from_key(private_key)
        to_address = os.getenv("ETH_SETTLEMENT_RECEIVER") or account.address
        nonce = w3.eth.get_transaction_count(account.address)
        gas_price = w3.eth.gas_price
        tx = {
            "chainId": chain_id,
            "nonce": nonce,
            "to": Web3.to_checksum_address(to_address),
            "value": 0,
            "data": calldata,
            "gas": int(os.getenv("ETH_SETTLEMENT_GAS_LIMIT", "120000")),
            "gasPrice": gas_price,
        }
        signed = account.sign_transaction(tx)
        raw = getattr(signed, "rawTransaction", None) or getattr(signed, "raw_transaction", None)
        tx_hash = w3.eth.send_raw_transaction(raw)
        receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=180)
        return {
            "anchor_status": ANCHORED,
            "lifecycle_state": ANCHORED,
            "ethereum_tx_hash": tx_hash.hex(),
            "ethereum_block_number": int(receipt.blockNumber),
        }
    except Exception as exc:
        logger.exception("Ethereum settlement anchor failed: %s", exc)
        return {
            "anchor_status": FAILED,
            "lifecycle_state": FAILED,
            "reason": str(exc),
        }


def _apply_anchor_result(settlement: EthereumSettlementEpoch, result: dict[str, Any]) -> None:
    final = normalize_lifecycle_state(
        result.get("lifecycle_state"),
        result.get("anchor_status"),
    )
    _apply_lifecycle(settlement, final)
    settlement.ethereum_tx_hash = result.get("ethereum_tx_hash")
    settlement.ethereum_block_number = result.get("ethereum_block_number")
    settlement.anchor_error = result.get("reason")
    if final == ANCHORED:
        settlement.anchored_at = datetime.utcnow()


def create_settlement_epoch(session, epoch_index: int, *, anchor: bool = True) -> EthereumSettlementEpoch | None:
    existing = (
        session.query(EthereumSettlementEpoch)
        .filter_by(epoch_index=epoch_index)
        .first()
    )
    if existing:
        return existing

    certificates = collect_epoch_certificates(session, epoch_index)
    start, end = epoch_bounds(epoch_index)
    manifest = build_epoch_manifest(epoch_index, certificates)
    settlement = EthereumSettlementEpoch(
        epoch_index=epoch_index,
        epoch_start=start,
        epoch_end=end,
        certificate_ids=manifest.get("certificate_ids") or [],
        certificate_count=len(certificates),
        settlement_root_hash=manifest.get("settlement_root_hash"),
        manifest_json=manifest,
        lifecycle_state=CREATED,
        anchor_status=CREATED,
    )
    session.add(settlement)
    session.flush()

    _apply_lifecycle(settlement, SEALED)
    settlement.manifest_json = manifest

    root = manifest.get("settlement_root_hash")
    for cert in certificates:
        cert.settlement_epoch_id = settlement.id
        cert.settlement_hash = root

    _apply_lifecycle(settlement, READY_FOR_ANCHOR)

    if anchor and root:
        _apply_lifecycle(settlement, ANCHORING)
        result = anchor_settlement_on_ethereum(root, epoch_index)
        _apply_anchor_result(settlement, result)
    else:
        _apply_lifecycle(settlement, LOCAL_ONLY)

    session.flush()
    return settlement


def run_due_settlements(session, *, anchor: bool = True) -> list[int]:
    """Close any completed 31-day epochs that are not yet settled."""
    today = today_berlin()
    latest_done = completed_epoch_index(today)
    if latest_done is None:
        return []

    existing_indexes = {
        row[0]
        for row in session.query(EthereumSettlementEpoch.epoch_index).all()
        if row[0] is not None
    }

    settled: list[int] = []
    for epoch_index in range(0, latest_done + 1):
        if epoch_index in existing_indexes:
            continue
        row = create_settlement_epoch(session, epoch_index, anchor=anchor)
        if row:
            settled.append(epoch_index)
    return settled


def retry_ethereum_anchor(session, epoch_id: int) -> dict[str, Any]:
    settlement = session.get(EthereumSettlementEpoch, epoch_id)
    if not settlement:
        return {"error": "Settlement epoch not found"}
    if not settlement.settlement_root_hash:
        return {"error": "Settlement has no root hash"}

    current = normalize_lifecycle_state(settlement.lifecycle_state, settlement.anchor_status)
    if current == ANCHORED:
        return {
            "anchor_status": ANCHORED,
            "lifecycle_state": ANCHORED,
            "ethereum_tx_hash": settlement.ethereum_tx_hash,
        }

    _apply_lifecycle(settlement, ANCHORING)
    result = anchor_settlement_on_ethereum(
        settlement.settlement_root_hash,
        settlement.epoch_index,
    )
    _apply_anchor_result(settlement, result)
    session.flush()
    result["lifecycle_state"] = settlement.lifecycle_state
    result["anchor_status"] = settlement.lifecycle_state
    return result
