"""Payment provider abstraction.

V1 implements a manual Revolut Pro adapter: the admin creates a fixed-amount
payment link/invoice in Revolut, attaches it to the order here, and later
confirms the received payment. A future Revolut Business Merchant API adapter
can implement the same interface without changing order or fulfillment logic.
"""

from __future__ import annotations

from typing import Any

from extensions import db

from .models import (
    OrderStatus,
    PaymentAttempt,
    PaymentAttemptStatus,
    PaymentMethod,
)


class PaymentProvider:
    name = "base"
    supports_webhooks = False
    supports_api_checkout = False

    def create_payment_request(
        self,
        order: Any,
        *,
        checkout_url: str,
        external_id: str | None = None,
        method: str = PaymentMethod.CARD_LINK,
        session=None,
    ) -> PaymentAttempt:
        raise NotImplementedError

    def verify_payment(
        self,
        attempt: PaymentAttempt,
        *,
        amount_minor: int,
        currency: str,
    ) -> bool:
        raise NotImplementedError


class RevolutProManualProvider(PaymentProvider):
    name = "revolut_pro_manual"
    supports_webhooks = False
    supports_api_checkout = False

    def create_payment_request(
        self,
        order: Any,
        *,
        checkout_url: str,
        external_id: str | None = None,
        method: str = PaymentMethod.CARD_LINK,
        session=None,
    ) -> PaymentAttempt:
        session = session or db.session
        if not checkout_url:
            raise ValueError("checkout_url is required")

        if external_id:
            existing = (
                session.query(PaymentAttempt)
                .filter_by(
                    order_id=order.id,
                    provider=self.name,
                    external_id=external_id,
                )
                .first()
            )
            if existing is not None:
                return existing

        attempt = PaymentAttempt(
            order_id=order.id,
            provider=self.name,
            method=method,
            external_id=external_id,
            checkout_url=checkout_url,
            amount_minor=order.amount_minor,
            currency=order.currency,
            status=PaymentAttemptStatus.PENDING,
        )
        session.add(attempt)

        if order.status == OrderStatus.PENDING_PAYMENT:
            order.status = OrderStatus.PROCESSING

        session.commit()
        return attempt

    def verify_payment(
        self,
        attempt: PaymentAttempt,
        *,
        amount_minor: int,
        currency: str,
    ) -> bool:
        """Manual adapter only checks structural consistency.

        A human must still verify the transaction inside Revolut before the
        admin confirmation endpoint is called. This method never treats a
        browser redirect as proof of payment.
        """
        return (
            int(amount_minor) == int(attempt.amount_minor)
            and str(currency).upper() == str(attempt.currency).upper()
        )


PROVIDERS: dict[str, PaymentProvider] = {
    RevolutProManualProvider.name: RevolutProManualProvider(),
}


def get_provider(name: str) -> PaymentProvider:
    try:
        return PROVIDERS[name]
    except KeyError as exc:
        raise ValueError(f"Unknown payment provider: {name}") from exc
