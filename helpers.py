"""
Helper functions for handling None values in routes and templates
"""
from datetime import datetime
from decimal import Decimal


def safe_float(value, default=0.0):
    """Return value as float, or default if None or invalid. Handles Decimal."""
    try:
        if value is None:
            return default
        # Convert Decimal to float first
        if isinstance(value, Decimal):
            return float(value)
        # Try to convert to float
        return float(value)
    except (TypeError, ValueError, AttributeError):
        return default


def safe_int(value, default=0):
    """Return value as int, or default if None or invalid"""
    try:
        if value is None:
            return default
        return int(value)
    except (TypeError, ValueError):
        return default


def safe_str(value, default=""):
    """Return value as str, or default if None"""
    if value is None:
        return default
    return str(value)


def safe_datetime_iso(value):
    """Return datetime as ISO format string, or None if value is None"""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    return None


def safe_add(*values, default=0.0):
    """Safely add multiple values, treating None as default. Handles Decimal and float."""
    total = 0.0
    for value in values:
        if value is None:
            continue
        # Convert to float for safe addition
        try:
            if isinstance(value, Decimal):
                total += float(value)
            else:
                total += float(value)
        except (ValueError, TypeError):
            total += default
    return total


def safe_dict_get(dictionary, key, default=None):
    """Safely get value from dictionary, returning default if key missing or value is None"""
    if dictionary is None:
        return default
    value = dictionary.get(key)
    return value if value is not None else default


def format_balance(value, precision=13):
    """Format a balance value with specified precision, handling None"""
    return f"%.{precision}f" % safe_float(value)


def format_datetime(value, format_str="%Y-%m-%d %H:%M:%S"):
    """Format a datetime value, handling None"""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.strftime(format_str)
    return None


class SafeBalance:
    """Helper class for handling balance calculations with None safety"""
    
    def __init__(self, mccc=None, fuel=None, gas=None, itc=None):
        self.mccc = safe_float(mccc)
        self.fuel = safe_float(fuel)
        self.gas = safe_float(gas)
        self.itc = safe_float(itc)
    
    @property
    def total(self):
        """Calculate total balance safely"""
        return safe_add(self.mccc, self.fuel, self.gas, self.itc)
    
    def to_dict(self):
        """Convert to dictionary with safe values"""
        return {
            'mccc_balance': self.mccc,
            'fuel_balance': self.fuel,
            'gas_balance': self.gas,
            'itc_balance': self.itc,
            'total_balance': self.total
        }
    
    def to_template_dict(self, precision=13):
        """Convert to dictionary with formatted values for templates"""
        return {
            'mccc_balance': format_balance(self.mccc, precision),
            'fuel_balance': format_balance(self.fuel, precision),
            'gas_balance': format_balance(self.gas, precision),
            'itc_balance': format_balance(self.itc, precision),
            'total_balance': format_balance(self.total, precision)
        }
