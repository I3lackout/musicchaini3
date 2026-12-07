from __future__ import annotations

from types import SimpleNamespace

import pytest

from economics import service
from economics.catalog import seed_catalog
from economics.entitlements import active_upload_credit_count
from economics.models import BankTransferMatch, OrderStatus
from economics.reconciliation import (
    confirm_bank_match,
    extract_reference,
    import_bank_rows,
    parse_amount_to_minor,
)


def _user(badge="Iron", user_id=202):
    return SimpleNamespace(id=user_id, badge=badge, is_authenticated=True)


@pytest.fixture()
def seeded(session):
    seed_catalog(session)
    return session


@pytest.mark.parametrize(
    "value,expected",
    [
        ("9.99", 999),
        ("9,99", 999),
        ("1.234,56", 123456),
        ("1,234.56", 123456),
        ("€ 4,99", 499),
        ("0.00", 0),
        (12, 1200),
    ],
)
def test_parse_amount_to_minor(value, expected):
    assert parse_amount_to_minor(value) == expected


def test_extract_reference_from_description():
    ref = extract_reference("SEPA credit I3-ORD-20261106-AB12CD thank you")
    assert ref == "I3-ORD-20261106-AB12CD"
    assert extract_reference("no reference here") is None


def _row(order, *, amount=None, currency="EUR", status="COMPLETED", reference=None):
    return {
        "Reference": reference if reference is not None else order.reference,
        "Amount": amount if amount is not None else f"{order.amount_minor / 100:.2f}",
        "Currency": currency,
        "State": status,
        "Transaction ID": f"tx-{order.id}",
    }


def test_matching_statement_row_is_not_fulfilled_until_confirmed(seeded):
    order = service.create_order(_user(), "upload-pass-1", session=seeded)
    summary = import_bank_rows([_row(order)], session=seeded)

    assert summary["matched"] == 1
    assert summary["manual_review"] == 0
    assert order.status == OrderStatus.PENDING_PAYMENT
    assert active_upload_credit_count(_user().id, seeded) == 0

    match = seeded.query(BankTransferMatch).one()
    result = confirm_bank_match(match.id, session=seeded)

    assert result["order"]["status"] == OrderStatus.FULFILLED
    assert active_upload_credit_count(_user().id, seeded) == 1


def test_mismatched_amount_goes_to_manual_review(seeded):
    order = service.create_order(_user(), "upload-pass-1", session=seeded)
    summary = import_bank_rows([_row(order, amount="1.00")], session=seeded)

    assert summary["matched"] == 0
    assert summary["manual_review"] == 1
    match = seeded.query(BankTransferMatch).one()
    assert match.status == "manual_review"
    assert "Amount mismatch" in match.note


def test_unknown_reference_goes_to_manual_review(seeded):
    summary = import_bank_rows(
        [
            {
                "Reference": "I3-ORD-20260101-ABCDEF",
                "Amount": "4.99",
                "Currency": "EUR",
                "State": "COMPLETED",
            }
        ],
        session=seeded,
    )
    assert summary["manual_review"] == 1
    assert "No Economics order found" in seeded.query(BankTransferMatch).one().note


def test_duplicate_statement_rows_are_ignored(seeded):
    order = service.create_order(_user(), "upload-pass-1", session=seeded)
    row = _row(order)

    first = import_bank_rows([row], session=seeded)
    second = import_bank_rows([row], session=seeded)

    assert first["matched"] == 1
    assert second["duplicates"] == 1
    assert seeded.query(BankTransferMatch).count() == 1


def test_non_completed_rows_are_skipped(seeded):
    order = service.create_order(_user(), "upload-pass-1", session=seeded)
    summary = import_bank_rows([_row(order, status="PENDING")], session=seeded)

    assert summary["skipped"] == 1
    assert seeded.query(BankTransferMatch).count() == 0


def test_second_row_for_same_order_is_manual_review(seeded):
    order = service.create_order(_user(), "upload-pass-1", session=seeded)
    first = _row(order)
    second = dict(first)
    second["Transaction ID"] = "tx-second"

    summary = import_bank_rows([first, second], session=seeded)

    assert summary["matched"] == 1
    assert summary["manual_review"] == 1
    assert seeded.query(BankTransferMatch).count() == 2


def test_paid_order_is_not_matched_again(seeded):
    order = service.create_order(_user(), "upload-pass-1", session=seeded)
    service.confirm_payment(
        order,
        amount_minor=order.amount_minor,
        currency="EUR",
        provider_event_id="evt-up-front",
        session=seeded,
    )

    summary = import_bank_rows([_row(order)], session=seeded)

    assert summary["matched"] == 0
    assert summary["manual_review"] == 1
    assert "already" in seeded.query(BankTransferMatch).one().note
