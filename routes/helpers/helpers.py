"""
Helper functions for handling None values in routes and templates
"""
from datetime import datetime
from decimal import Decimal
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


def safe_decimal(value, default=None):
    """Return value as Decimal, or default if None or invalid."""
    if default is None:
        default = Decimal("0")
    try:
        if value is None:
            return default
        return Decimal(str(value))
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

def get_user_data(user_id):
    """Get user data and associated tracks"""
    from blockchain_models import db, User, Track
    user = User.query.get(user_id)  # Fetch the user by ID
    if user:
        # Return a dictionary with user data and associated tracks
        user_tracks = Track.query.filter_by(user_id=user.id).all()
        return {
            'user_id': user.id,
            'tracks': [track.id for track in user_tracks]
        }
    return None

def tracks_data_for_user(user):
    """Get tracks data for a specific user"""
    if user is None:
        return []
    from blockchain_models import Track
    user_tracks = Track.query.filter_by(user_id=user.id).all()
    if not user_tracks:
        return []
    return [(track, user) for track in user_tracks]

def all_tracks_data():
    """
    Query all tracks along with their owners (users).
    Returns a list of tuples: (Track, User)
    """
    from blockchain_models import db, Track, User
    results = (
        db.session.query(Track, User)
        .join(User, Track.user_id == User.id)
        .all()
    )
    return results

def compute_received_tokens(track):
    safe_playtime = max(track.playtime or 0, 0)

    playtime_mccc = round(safe_playtime * 0.00000000361, 10)
    playtime_fuel = round(safe_playtime * 0.0000000045313, 10)
    playtime_gas = round(safe_playtime * -0.0000000131, 10)

    # Interaction counts
    likes = track.like_count or 0
    boosts = track.boost_count or 0
    follows = track.track_followers_count or 0
    downloads = track.downloads_count or 0
    comments = track.comment_count or 0

    # Interaction McCC (receiver)
    mccc = playtime_mccc \
        + likes * 0.00016 \
        + boosts * 0.00016 \
        + follows * 0.025 \
        + downloads * 0.231 \
        + comments * 0.00016

    # Interaction Fuel (receiver)
    fuel = playtime_fuel \
        + likes * 0.00620 \
        + boosts * 0.00120 \
        + follows * 0.00120 \
        + downloads * 0.00120 \
        + comments * 0.00370

    # Interaction Gas (receiver)
    gas = playtime_gas \
        + likes * -0.00280 \
        + boosts * 0.00220 \
        + follows * -0.00280 \
        + downloads * -0.00280 \
        + comments * -0.00280

    return {
        "McCC": round(mccc, 10),
        "Fuel": round(fuel, 10),
        "Gas": round(gas, 10)
    }

def compute_given_tokens(track):
    # Playtime contributions (listener)
    safe_playtime = max(track.playtime or 0, 0)

    playtime_mccc = round(safe_playtime * 0.0000003521316, 10)
    playtime_fuel = round(safe_playtime * -0.0000007, 10)
    playtime_gas = round(safe_playtime * 0.0000003, 10)

    # Interaction counts
    likes = track.like_count or 0
    boosts = track.boost_count or 0
    follows = track.track_followers_count or 0
    downloads = track.downloads_count or 0
    comments = track.comment_count or 0

    # Interaction McCC (sender)
    mccc = playtime_mccc \
        + likes * 0.00023 \
        + boosts * 0.00023 \
        + follows * -0.025 \
        + downloads * -0.231 \
        + comments * 0.00023

    # Interaction Fuel (sender)
    fuel = playtime_fuel \
        + likes * -0.00850 \
        + boosts * -0.00350 \
        + follows * -0.00380 \
        + downloads * -0.00350 \
        + comments * -0.00100

    # Interaction Gas (sender)
    gas = playtime_gas \
        + likes * 0.00120 \
        + boosts * -0.00380 \
        + follows * 0.00120 \
        + downloads * 0.00120 \
        + comments * -0.00130

    return {
        "McCC": round(mccc, 10),
        "Fuel": round(fuel, 10),
        "Gas": round(gas, 10)
    }

def print_user_tracks(username):
    """Print tracks for a given username (debug function)"""
    from blockchain_models import User
    user = User.query.filter_by(username=username).first()

    if user is None:
        print("User not found")
    else:
        # Now safe to call tracks_data_for_user
        for track, owner in tracks_data_for_user(user):
            print(track.id, owner.username)