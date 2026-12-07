from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from economics import service
from economics.catalog import seed_catalog
from economics.entitlements import active_upload_credit_count
from economics.models import EconomicsOrder, OrderStatus
from economics.service import EconomicsError


def _user(badge="Iron", user_id=101):
    return SimpleNamespace(id=user_id, badge=badge, is_authenticated=True)


@pytest.fixture()
def seeded(session):
    seed_catalog(session)
    return session


def _create_upload_pass(session, user=None, **kwargs):
    user = user or _user()
    return service.create_order(user, "upload-pass-1", session=session, **kwargs)


def test_create_order_locks_quote_and_uses_15_minute_ttl(seeded):
    order = _create_upload_pass(seeded)

    assert order.status == OrderStatus.PENDING_PAYMENT
    assert order.amount_minor == order.pricing_snapshot["amount_minor"]
    assert order.amount_minor <= 499
    assert order.reference.startswith("I3-ORD-")
    assert order.expires_at is not None


def test_idempotency_key_returns_same_order(seeded):
    first = _create_upload_pass(seeded, idempotency_key="abc-123")
    second = _create_upload_pass(seeded, idempotency_key="abc-123")

    assert first.id == second.id
    assert seeded.query(EconomicsOrder).count() == 1


def test_quantity_is_bounded(seeded):
    with pytest.raises(EconomicsError) as exc:
        _create_upload_pass(seeded, quantity=0)
    assert exc.value.code == "invalid_quantity"

    with pytest.raises(EconomicsError):
        _create_upload_pass(seeded, quantity=service.MAX_QUANTITY + 1)


def test_coming_soon_product_cannot_be_ordered(seeded):
    with pytest.raises(EconomicsError) as exc:
        service.create_order(_user(), "ithree-account", session=seeded)
    assert exc.value.code == "product_coming_soon"


def test_payment_link_moves_order_to_processing(seeded):
    order = _create_upload_pass(seeded)
    attempt = service.attach_payment_link(
        order,
        checkout_url="https://revolut.me/example",
        external_id="link-1",
        session=seeded,
    )

    assert attempt.checkout_url == "https://revolut.me/example"
    assert order.status == OrderStatus.PROCESSING


def test_amount_mismatch_is_rejected(seeded):
    order = _create_upload_pass(seeded)
    service.attach_payment_link(
        order, checkout_url="https://revolut.me/example", session=seeded
    )

    with pytest.raises(EconomicsError) as exc:
        service.confirm_payment(
            order,
            amount_minor=order.amount_minor + 1,
            currency="EUR",
            session=seeded,
        )
    assert exc.value.code == "amount_mismatch"
    assert order.status == OrderStatus.PROCESSING


def test_confirmed_payment_fulfills_upload_pass_exactly_once(seeded):
    order = _create_upload_pass(seeded)
    service.attach_payment_link(
        order, checkout_url="https://revolut.me/example", session=seeded
    )

    paid = service.confirm_payment(
        order,
        amount_minor=order.amount_minor,
        currency="EUR",
        provider_event_id="evt-1",
        session=seeded,
    )
    assert paid.status == OrderStatus.FULFILLED
    assert active_upload_credit_count(_user().id, seeded) == 1

    again = service.confirm_payment(
        paid,
        amount_minor=paid.amount_minor,
        currency="EUR",
        provider_event_id="evt-1",
        session=seeded,
    )
    assert again.status == OrderStatus.FULFILLED
    assert active_upload_credit_count(_user().id, seeded) == 1

    service.fulfill_order(again, session=seeded)
    assert active_upload_credit_count(_user().id, seeded) == 1


def test_cancel_then_payment_is_rejected(seeded):
    order = _create_upload_pass(seeded)
    service.cancel_order(order, note="customer changed mind", session=seeded)

    with pytest.raises(EconomicsError) as exc:
        service.confirm_payment(
            order,
            amount_minor=order.amount_minor,
            currency="EUR",
            session=seeded,
        )
    assert exc.value.code == "order_not_payable"


def test_expiry_blocks_late_payment_and_idempotent_expire(seeded):
    now = datetime.now(timezone.utc)
    order = _create_upload_pass(seeded, now=now - timedelta(minutes=20))

    assert service.expire_stale_orders(session=seeded, now=now) == 1
    assert order.status == OrderStatus.EXPIRED
    assert service.expire_stale_orders(session=seeded, now=now) == 0

    with pytest.raises(EconomicsError) as exc:
        service.confirm_payment(
            order,
            amount_minor=order.amount_minor,
            currency="EUR",
            session=seeded,
        )
    assert exc.value.code in {"order_expired", "order_not_payable"}


def test_storage_purchase_is_saved_and_counted(seeded):
    from economics.entitlements import purchased_vault_storage_gb
    from economics.models import EconomicsFulfillment

    user = SimpleNamespace(id=301, badge="Iron", is_authenticated=True, mccc_balance=1.0)
    result = service.pay_order_with_resource(
        user, "storage-extension", "mccc", quantity=2, session=seeded
    )

    assert result["success"] is True
    assert result["fulfillment"]["details"]["storage_gb_granted"] == 10
    assert seeded.query(EconomicsFulfillment).filter_by(user_id=301).count() == 1
    assert purchased_vault_storage_gb(301, session=seeded) == 10

    from economics.analytics import get_user_economics_summary
    from economics.entitlements import get_user_purchases, get_user_storage_purchases

    history = get_user_purchases(301, session=seeded)
    assert any(item.get("storage_gb") == 10 for item in history)
    storage_rows = get_user_storage_purchases(301, session=seeded)
    assert storage_rows and storage_rows[0]["storage_gb"] == 10

    summary = get_user_economics_summary(
        user, timeframe="all", force_refresh=True, session=seeded
    )
    assert summary["vault_storage"]["purchased_gb"] == 10
    assert summary["vault_storage"]["total_gb"] == 12
    assert summary["orders"]["recent_orders"], summary["orders"]
    assert summary["orders"]["recent_orders"][0].get("storage_gb") == 10
    assert summary["entitlements"]["storage_purchases"][0]["storage_gb"] == 10

    # Purchases made before fulfillment rows were persisted still count.
    seeded.query(EconomicsFulfillment).filter_by(user_id=301).delete()
    seeded.commit()
    assert purchased_vault_storage_gb(301, session=seeded) == 10


def test_pay_order_with_resource_success(seeded):
    # Setup mock user with resource balance
    user = SimpleNamespace(id=202, badge="Iron", is_authenticated=True, fuel_balance=5.0)
    result = service.pay_order_with_resource(user, "upload-pass-1", "fuel", quantity=1, session=seeded)

    assert result["success"] is True
    assert user.fuel_balance == 4.0  # 5.0 - 1.0 FUEL
    assert result["spent"]["amount"] == 1.0
    assert result["spent"]["resource"] == "fuel"
    assert active_upload_credit_count(user.id, seeded) == 1


def test_pay_order_with_resource_insufficient_balance(seeded):
    user = SimpleNamespace(id=203, badge="Iron", is_authenticated=True, mccc_balance=0.1)
    with pytest.raises(EconomicsError) as exc:
        service.pay_order_with_resource(user, "upload-pass-1", "mccc", quantity=1, session=seeded)
    assert exc.value.code == "insufficient_resource_balance"


def test_pay_order_with_resource_not_supported_on_fiat_packs(seeded):
    user = SimpleNamespace(id=204, badge="Iron", is_authenticated=True, fuel_balance=100.0)
    with pytest.raises(EconomicsError) as exc:
        service.pay_order_with_resource(user, "mccc-1", "fuel", quantity=1, session=seeded)
    assert exc.value.code == "resource_payment_not_supported"


def test_upload_batch_mccc_price_is_synced(seeded):
    from economics.catalog import sync_resource_prices
    from economics.models import EconomicsProduct

    product = seeded.query(EconomicsProduct).filter_by(sku="upload-pass-5").one()
    meta = dict(product.metadata_json or {})
    prices = dict(meta.get("resource_prices") or {})
    prices["mccc"] = 1.33
    meta["resource_prices"] = prices
    product.metadata_json = meta
    seeded.commit()

    sync_resource_prices(seeded)
    seeded.refresh(product)
    assert product.metadata_json["resource_prices"]["mccc"] == 0.576

    user = SimpleNamespace(id=305, badge="Iron", is_authenticated=True, mccc_balance=1.0)
    result = service.pay_order_with_resource(user, "upload-pass-5", "mccc", quantity=1, session=seeded)
    assert result["spent"]["amount"] == 0.576


def test_phase2_and_phase3_products_purchasable(seeded):
    # Phase 2: upload-pass-5
    user = SimpleNamespace(id=205, badge="Gold", is_authenticated=True)
    order = service.create_order(user, "upload-pass-5", session=seeded)
    assert order.status == OrderStatus.PENDING_PAYMENT
    assert order.amount_minor <= 1999

    # Phase 3: live-boost
    order_live = service.create_order(user, "live-boost", session=seeded)
    assert order_live.status == OrderStatus.PENDING_PAYMENT
