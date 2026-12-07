from __future__ import annotations

from types import SimpleNamespace

from economics.catalog import DEFAULT_CATALOG, list_catalog, seed_catalog
from economics.pricing import (
    MAX_PRICE_FACTOR_BPS,
    MEMBERSHIP_DISCOUNT_BPS,
    MIN_PRICE_FACTOR_BPS,
    quote_price,
    quote_product,
)


def _user(badge="Iron", user_id=1):
    return SimpleNamespace(id=user_id, badge=badge)


def test_quote_never_exceeds_base_and_respects_floor():
    base = 1498
    for badge in MEMBERSHIP_DISCOUNT_BPS:
        quote = quote_price(base, membership_tier=badge, activity_score=0.0)
        amount = quote["amount_minor"]
        assert isinstance(amount, int)
        assert amount <= base
        assert amount >= base * MIN_PRICE_FACTOR_BPS // 10000
        factor = amount * 10000 / base
        assert MIN_PRICE_FACTOR_BPS <= factor <= MAX_PRICE_FACTOR_BPS


def test_higher_membership_is_never_more_expensive():
    iron = quote_price(11999, membership_tier="Iron")["amount_minor"]
    gold = quote_price(11999, membership_tier="Gold")["amount_minor"]
    pearl = quote_price(11999, membership_tier="Pearl")["amount_minor"]
    assert iron >= gold >= pearl


def test_pricing_is_deterministic_for_same_inputs():
    first = quote_price(3999, membership_tier="Gold", activity_score=0.0)
    second = quote_price(3999, membership_tier="Gold", activity_score=0.0)
    assert first == second


def test_seed_catalog_creates_products_and_is_idempotent(session):
    first = seed_catalog(session)
    assert len(first["created"]) == len(DEFAULT_CATALOG)

    second = seed_catalog(session)
    assert second["created"] == []
    assert len(second["skipped"]) == len(DEFAULT_CATALOG)

    products = list_catalog(session)
    assert len(products) == len(DEFAULT_CATALOG)


def test_coming_soon_products_are_not_purchasable(session):
    seed_catalog(session)
    products = {product.sku: product for product in list_catalog(session)}

    assert products["upload-pass-1"].is_purchasable
    assert products["ithree-account"].is_coming_soon
    assert not products["ithree-account"].is_purchasable


def test_quote_product_returns_structured_breakdown(session):
    seed_catalog(session)
    product = next(p for p in list_catalog(session) if p.sku == "creator-bundle")
    quote = quote_product(product, user=_user("Gold"))

    assert quote["sku"] == "creator-bundle"
    assert quote["amount_minor"] <= product.base_price_minor
    assert quote["currency"] == "EUR"
    assert quote["membership_discount_bps"] > 0
    assert "guard_rails" in quote
