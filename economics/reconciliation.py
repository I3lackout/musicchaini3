"""Semi-automated SEPA reconciliation for the V1 manual workflow.

A statement row is only marked ``matched`` when the order reference, amount and
currency all agree and the order is still payable. Everything else is routed to
manual review. Importing a statement never credits resources by itself.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Iterable

from extensions import db

from .models import (
    BankTransferMatch,
    EconomicsOrder,
    OrderStatus,
)
from . import service

ORDER_REFERENCE_RE = re.compile(r"I3-ORD-\d{8}-[A-F0-9]{6}", re.IGNORECASE)

COMPLETED_STATES = {"completed", "complete", "settled", "succeeded", "paid", "booked"}

HEADER_ALIASES = {
    "reference": {
        "reference",
        "payment reference",
        "payment_reference",
        "verwendungszweck",
        "description",
        "details",
        "note",
        "memo",
    },
    "amount": {"amount", "amount (eur)", "amount_eur", "value", "betrag"},
    "currency": {"currency", "ccy", "währung"},
    "external_id": {"id", "transaction id", "transaction_id", "reference id"},
    "status": {"state", "status"},
    "date": {"date", "completed date", "created at", "booking date"},
}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _normalise_headers(row: dict) -> dict[str, Any]:
    lowered = {str(key).strip().lower(): value for key, value in row.items()}
    mapped: dict[str, Any] = {}
    for target, aliases in HEADER_ALIASES.items():
        for alias in aliases:
            if alias in lowered:
                mapped[target] = lowered[alias]
                break
    mapped["_raw"] = {str(k): v for k, v in row.items()}
    return mapped


def parse_amount_to_minor(value: Any) -> int:
    """Parse a human/CSV money value into integer cents.

    Handles ``9.99``, ``9,99``, ``1.234,56``, ``1,234.56`` and ``€ 9,99``.
    """
    if value is None or value == "":
        raise ValueError("empty amount")
    if isinstance(value, (int, float, Decimal)):
        return int((Decimal(str(value)) * 100).quantize(Decimal("1")))

    text = str(value).strip()
    text = text.replace("\u00a0", " ").replace(" ", "")
    text = re.sub(r"[^0-9,.\-]", "", text)
    if not text or text in {"-", ".", ","}:
        raise ValueError(f"invalid amount: {value!r}")

    has_dot = "." in text
    has_comma = "," in text
    if has_dot and has_comma:
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
    elif has_comma:
        parts = text.split(",")
        if len(parts) == 2 and len(parts[1]) in (1, 2):
            text = text.replace(",", ".")
        else:
            text = text.replace(",", "")

    try:
        return int((Decimal(text) * 100).quantize(Decimal("1")))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"invalid amount: {value!r}") from exc


def extract_reference(*values: Any) -> str | None:
    for value in values:
        if not value:
            continue
        match = ORDER_REFERENCE_RE.search(str(value))
        if match:
            return match.group(0).upper()
    return None


def row_hash(row: dict) -> str:
    raw = json.dumps(row, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def parse_csv(content: str | bytes) -> list[dict]:
    if isinstance(content, bytes):
        content = content.decode("utf-8-sig", errors="replace")
    stream = io.StringIO(content)
    reader = csv.DictReader(stream)
    return [dict(row) for row in reader]


def import_bank_rows(rows: Iterable[dict], *, session=None, reviewer_id: int | None = None) -> dict:
    session = session or db.session
    summary = {
        "processed": 0,
        "matched": 0,
        "manual_review": 0,
        "duplicates": 0,
        "skipped": 0,
        "errors": [],
    }
    matched_order_ids: set[int] = set()

    for index, raw in enumerate(rows):
        summary["processed"] += 1
        row = _normalise_headers(raw)
        raw_row = row.get("_raw") or raw

        state = str(row.get("status") or "").strip().lower()
        if state and state not in COMPLETED_STATES:
            summary["skipped"] += 1
            continue

        try:
            amount_minor = parse_amount_to_minor(row.get("amount"))
        except ValueError as exc:
            summary["errors"].append({"row": index, "error": str(exc)})
            continue

        currency = str(row.get("currency") or "EUR").strip().upper() or "EUR"
        reference = extract_reference(
            row.get("reference"),
            row.get("external_id"),
            raw_row,
        )
        digest = row_hash(raw_row)

        if session.query(BankTransferMatch).filter_by(row_hash=digest).first():
            summary["duplicates"] += 1
            continue

        match = BankTransferMatch(
            statement_reference=reference,
            row_hash=digest,
            amount_minor=amount_minor,
            currency=currency,
            raw_row=raw_row,
            status="manual_review",
            reviewed_by=reviewer_id,
        )

        if not reference:
            match.note = "No order reference found in the statement row."
            session.add(match)
            summary["manual_review"] += 1
            continue

        order = session.query(EconomicsOrder).filter_by(reference=reference).first()
        if order is None:
            match.note = f"No Economics order found for reference {reference}."
            session.add(match)
            summary["manual_review"] += 1
            continue

        match.order_id = order.id

        if order.status in OrderStatus.PAID_STATES:
            match.note = f"Order is already {order.status}."
            session.add(match)
            summary["manual_review"] += 1
            continue
        if order.status in {OrderStatus.EXPIRED, OrderStatus.CANCELLED}:
            match.note = f"Order is {order.status}."
            session.add(match)
            summary["manual_review"] += 1
            continue
        if amount_minor != order.amount_minor:
            match.note = (
                f"Amount mismatch: statement {amount_minor} vs order {order.amount_minor}."
            )
            session.add(match)
            summary["manual_review"] += 1
            continue
        if currency != order.currency.upper():
            match.note = f"Currency mismatch: statement {currency} vs order {order.currency}."
            session.add(match)
            summary["manual_review"] += 1
            continue
        if order.id in matched_order_ids:
            match.note = "Another statement row already matched this order."
            session.add(match)
            summary["manual_review"] += 1
            continue

        already_matched = (
            session.query(BankTransferMatch)
            .filter(
                BankTransferMatch.order_id == order.id,
                BankTransferMatch.status.in_(["matched", "confirmed"]),
            )
            .first()
        )
        if already_matched is not None:
            match.note = "Order already has a matched or confirmed bank transfer."
            session.add(match)
            summary["manual_review"] += 1
            continue

        match.status = "matched"
        match.matched_at = _utcnow()
        match.note = "Reference, amount and currency match the order."
        matched_order_ids.add(order.id)
        session.add(match)
        summary["matched"] += 1

    session.commit()
    return summary


def confirm_bank_match(
    match_id: int,
    *,
    reviewer_id: int | None = None,
    auto_fulfill: bool = True,
    session=None,
) -> dict:
    session = session or db.session
    match = (
        session.query(BankTransferMatch)
        .filter_by(id=match_id)
        .with_for_update()
        .first()
    )
    if match is None:
        raise service.EconomicsError(
            "Bank transfer match not found", code="match_not_found", status=404
        )
    if match.status not in {"matched", "manual_review"}:
        raise service.EconomicsError(
            f"Match is {match.status} and cannot be confirmed",
            code="match_not_confirmable",
            status=409,
        )
    if not match.order_id:
        raise service.EconomicsError(
            "Match has no associated order", code="match_without_order", status=409
        )

    order = session.get(EconomicsOrder, match.order_id)
    if order is None:
        raise service.EconomicsError(
            "Associated order not found", code="order_not_found", status=404
        )

    event_id = f"bank:{match.row_hash}"
    order = service.confirm_payment(
        order,
        provider_name="bank_transfer",
        amount_minor=match.amount_minor,
        currency=match.currency,
        external_id=event_id,
        provider_event_id=event_id,
        payload=match.raw_row,
        auto_fulfill=auto_fulfill,
        session=session,
    )

    match.status = "confirmed"
    match.reviewed_by = reviewer_id
    match.reviewed_at = _utcnow()
    match.order_id = order.id
    session.commit()

    return {"match": match.to_dict(), "order": order.to_dict()}


def list_unmatched(*, session=None, limit: int = 100) -> list[BankTransferMatch]:
    session = session or db.session
    return (
        session.query(BankTransferMatch)
        .filter(BankTransferMatch.status.in_(["manual_review", "matched"]))
        .order_by(BankTransferMatch.id.desc())
        .limit(limit)
        .all()
    )
