# Cryptocurrency and Exchange Rate Blueprint
# This file contains crypto-related constants and helper functions

from decimal import Decimal, InvalidOperation
from uuid import uuid4
from flask import current_app, url_for, has_app_context
from werkzeug.routing import BuildError
import logging

# Import constants from modular constants module (fallback for legacy `constants` shim)
try:
    from routes.constants.constants import (
        AD_REWARD_MODES,
        SUPPORTED_CRYPTO_TARGETS,
        DEFAULT_CRYPTO_EXCHANGE_RATES,
        CRYPTO_SOURCE_LABELS,
    )
except ImportError:
    from constants import (
        AD_REWARD_MODES,
        SUPPORTED_CRYPTO_TARGETS,
        DEFAULT_CRYPTO_EXCHANGE_RATES,
        CRYPTO_SOURCE_LABELS,
    )

# =============================================================================
# CRYPTO FUNCTIONS
# =============================================================================

def normalize_reward_mode(mode: str) -> str:
    key = (mode or "").lower().strip()
    return key if key in AD_REWARD_MODES else "mccc"


def get_crypto_exchange_rate_table():
    """Return configured crypto exchange rates as Decimal mappings."""
    configured = current_app.config.get("CRYPTO_EXCHANGE_RATES")
    base = configured or DEFAULT_CRYPTO_EXCHANGE_RATES
    rate_table = {}
    for source_key, targets in base.items():
        rate_table[source_key] = {}
        for target_key, value in targets.items():
            try:
                rate_table[source_key][target_key] = Decimal(str(value))
            except (InvalidOperation, TypeError, ValueError):
                rate_table[source_key][target_key] = Decimal("0")
    return rate_table


def generate_exchange_reference() -> str:
    return uuid4().hex[:12].upper()


def determine_reward_mode_from_values(
    reward_mccc: float,
    reward_fuel: float,
    reward_gas: float,
    fallback: str = "mccc"
) -> str:
    active_resources = []
    if (reward_mccc or 0) > 0:
        active_resources.append("mccc")
    if (reward_fuel or 0) > 0:
        active_resources.append("fuel")
    if (reward_gas or 0) > 0:
        active_resources.append("gas")

    if len(active_resources) == 3:
        return "all"
    if not active_resources:
        return normalize_reward_mode(fallback)

    canonical = [res for res in ("mccc", "fuel", "gas") if res in active_resources]
    key = "_".join(canonical)
    return key if key in AD_REWARD_MODES else normalize_reward_mode(fallback)


def parse_float_field(raw_value, default=0.0):
    """Parse form float inputs, accepting both comma and dot decimals."""
    if raw_value is None or raw_value == "":
        return float(default)
    if isinstance(raw_value, (int, float)):
        return float(raw_value)
    normalized = str(raw_value).strip().replace(" ", "").replace(",", ".")
    if normalized == "":
        return float(default)
    return float(normalized)
