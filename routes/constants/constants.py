# Application constants
# This file contains all the constant definitions used throughout the application

from decimal import Decimal
from types import SimpleNamespace
from datetime import timedelta

# =============================================================================
# USER ROLE CONSTANTS
# =============================================================================

IRON_TIER_STUB = SimpleNamespace(badge="Iron")

USER_RELATION_PRIORITY = ["label", "contributor", "creator", "crypter", "activist"]

REFERRAL_ROLE = "contributor"
REFERRAL_BONUS = Decimal("2.31")

ROLE_COMBINATIONS = {
    "activist": ["activist"],
    "creator": ["creator"],
    "contributor": ["contributor", "creator", "activist"],
    "label": ["label"],
    "crypter": ["crypter"],
}

USER_RELATION_METADATA = {
    "activist": {
        "display_name": "Activist Listener",
        "description": "Fans who primarily listen, interact and fuel the community without claiming uploads.",
        "perk": "Claim a 310% boost on listening resources for 31 days once you join the first 310 activists.",
        "promo": "Activists get fast resource boosts to recognize community-first listeners."
    },
    "creator": {
        "display_name": "Creator",
        "description": "Creators who upload tracks and cultivate attention across the MusicChain feed.",
        "perk": "Among the first 103 creators you earn an 8.76 McCC welcome present on upload.",
        "promo": "Creators unlock the 8.76 McCC Welcome gift and priority exposure."
    },
    "contributor": {
        "display_name": "Contributor",
        "description": "Creators who also actively listen, promote and reward other artists.",
        "perk": "Share the 8.67 McCC welcome present with fellow contributors and earn reciprocal boosts.",
        "promo": "Contributors get collaborative access to community drops alongside creator gifter perks."
    },
    "label": {
        "display_name": "Label Partner",
        "description": "Labels that curate artists and upload on behalf of their rosters.",
        "perk": "Upload for signed members, manage curated drops and keep a tighter control over releases.",
        "promo": "Labels get a dedicated onboarding lane that mirrors creator perks with roster tools."
    },
    "crypter": {
        "display_name": "Crypter Investor",
        "description": "Crypto-first members that trade, stake and support artists via the MusicChain economy.",
        "perk": "First 31 crypters enjoy roughly 80% off their first five shop buys.",
        "promo": "Crypters receive deep shop discounts and priority asset drops."
    },
}

ROLE_ALIAS_MAP = {
    "artist": "creator",
    "creator": "creator",
    "uploader": "creator",
    "contributor": "contributor",
    "label": "label",
    "activist": "activist",
    "listener": "activist",
    "fan": "activist",
    "crypter": "crypter",
    "investor": "crypter",
    "trader": "crypter",
    "collector": "crypter",
}

# =============================================================================
# PROMOTION CONSTANTS
# =============================================================================

PROMO_ROLE_CHOICES = ["activist", "creator", "contributor", "crypter"]
PROMO_SLOTS = {"creator": 103, "crypter": 31, "activist": 310, "contributor": 130}

# =============================================================================
# ADVERTISING CONSTANTS
# =============================================================================

AD_REWARD_MODES = {
    "mccc": {
        "label": "McCC only",
        "resources": ("mccc",)
    },
    "fuel": {
        "label": "FUEL only",
        "resources": ("fuel",)
    },
    "gas": {
        "label": "GAS only",
        "resources": ("gas",)
    },
    "mccc_fuel": {
        "label": "McCC + FUEL",
        "resources": ("mccc", "fuel")
    },
    "mccc_gas": {
        "label": "McCC + GAS",
        "resources": ("mccc", "gas")
    },
    "fuel_gas": {
        "label": "FUEL + GAS",
        "resources": ("fuel", "gas")
    },
    "all": {
        "label": "All resources",
        "resources": ("mccc", "fuel", "gas")
    }
}

# =============================================================================
# SYSTEM CONSTANTS
# =============================================================================

MUSICCHAIN_SYSTEM_USERNAME = "MusicChain"

# =============================================================================
# CRYPTO AND ADVERTISING CONSTANTS
# =============================================================================

ETHEREUM_WALLET = "0xDA3B0CB4313C715af190cb5267cD6a97a0790F96"
BITCOIN_WALLET = "bc1qll2af3mjgu3mafw6nfjfgxfutkymwr0d9tctnz"
# ERC-20 USDT on Ethereum uses the same address as ETH.
USDT_WALLET = ETHEREUM_WALLET
CRYPTO_WALLET = ETHEREUM_WALLET
MUSICCHAIN_WALLET = ETHEREUM_WALLET


def wallet_for_coin(coin: str) -> str:
    """Return MusicChain receive address for a crypto top-up coin."""
    key = (coin or "ethereum").strip().lower()
    if key == "bitcoin":
        return BITCOIN_WALLET
    if key in ("tether", "usdt"):
        return USDT_WALLET
    return ETHEREUM_WALLET

AIA_POINTS_PER_SECOND = 0.25
AIA_MIN_SECONDS = 6
AIA_PER_EXCHANGE = 1000.0
AIA_SECONDS = 4000.0  # 4000 sec = ~66.7 minutes
CHAIN_BURN_RATIO = 0.18
ADVERTISER_EXTRA_BURN_RATIO = 0.13
AD_DAILY_CLAIM_LIMIT = 3

SUPPORTED_CRYPTOAD_REWARD_MODES = {
    "reward": "Reward",
    "burn": "Burn",
    "mint": "Mint",
}

# Resource generation rates per second
MCCC_PER_SEC = {'listener': Decimal('0.0000003521316'), 'creator': Decimal('0.00000000361'), 'chain': Decimal('0.00000000301')}
FUEL_PER_SEC = {'listener': Decimal('-0.0000007'), 'creator': Decimal('0.0000000045313'), 'chain': Decimal('0.0000000274')}
GAS_PER_SEC = {'listener': Decimal('0.0000003'), 'creator': Decimal('-0.0000000131'), 'chain': Decimal('0.0000000381')}

# Resource generation rates per like
MCCC_PER_LIKE = {'listener': Decimal('0.00023'), 'creator': Decimal('0.00016'), 'chain': Decimal('0.0000466')}
FUEL_PER_LIKE = {'listener': Decimal('-0.00850'), 'creator': Decimal('0.00620'), 'chain': Decimal('0.0012')}
GAS_PER_LIKE = {'listener': Decimal('-0.00380'), 'creator': Decimal('0.00220'), 'chain': Decimal('0.0012')}

# Resource generation rates per boost
MCCC_PER_BOOST = {'listener': Decimal('0.00023'), 'creator': Decimal('0.00016'), 'chain': Decimal('0.000046')}
FUEL_PER_BOOST = {'listener': Decimal('-0.00350'), 'creator': Decimal('0.00120'), 'chain': Decimal('0.0012')}
GAS_PER_BOOST = {'listener': Decimal('-0.00380'), 'creator': Decimal('0.00220'), 'chain': Decimal('0.0012')}

# Live session creation base costs
LIVE_SESSION_CREATE_BASE = {
    "creator": {
        "mccc": Decimal("0.0130"),
        "fuel": Decimal("0.0045"),
        "gas": Decimal("-0.3900"),
    },
    "chain": {
        "mccc": Decimal("0.0031"),
        "fuel": Decimal("0.0185"),
        "gas": Decimal("0.0720"),
    },
}

LIVE_SESSION_CREATE_REASON = "live_session_create"
LIVE_SESSION_WATCH_REASON = "live_session_watch"

# Resource generation rates per track follow
MCCC_PER_TRACK_FOLLOW = {'listener': Decimal('-0.025'), 'creator': Decimal('0.025'), 'chain': Decimal('0.000466')}
FUEL_PER_TRACK_FOLLOW = {'listener': Decimal('-0.00350'), 'creator': Decimal('0.00120'), 'chain': Decimal('0.0012')}
GAS_PER_TRACK_FOLLOW = {'listener': Decimal('0.00120'), 'creator': Decimal('-0.00280'), 'chain': Decimal('0.0012')}

# Resource generation rates per download
MCCC_PER_DOWNLOAD = {'listener': Decimal('-0.231'), 'creator': Decimal('0.231'), 'chain': Decimal('0.076')}
FUEL_PER_DOWNLOAD = {'listener': Decimal('-0.00350'), 'creator': Decimal('0.00120'), 'chain': Decimal('0.0166')}
GAS_PER_DOWNLOAD = {'listener': Decimal('0.00120'), 'creator': Decimal('-0.00280'), 'chain': Decimal('0.0166')}

# Resource generation rates per comment
MCCC_PER_COMMENT = {'listener': Decimal('0.00023'), 'creator': Decimal('0.00016'), 'chain': Decimal('0.000466')}
FUEL_PER_COMMENT = {'listener': Decimal('-0.00100'), 'creator': Decimal('0.00370'), 'chain': Decimal('0.0012')}
GAS_PER_COMMENT = {'listener': Decimal('-0.00130'), 'creator': Decimal('-0.00030'), 'chain': Decimal('0.0012')}

# Daily claim amounts and intervals
DAILY_MCCC_AMOUNT = 0.01
DAILY_PIA_AMOUNT = 2
DAILY_TIA_AMOUNT = 2
DAILY_FUEL_AMOUNT = 0.02
DAILY_GAS_AMOUNT = 0.0333

# Time intervals
CLAIM_COOLDOWN = timedelta(hours=24)
GENERATION_INTERVAL = timedelta(days=3)  # Adjust the interval as needed

# Generation amounts
MCCC_PER_GEN = 0.0431
PINTERACTIONS_PER_GEN = 4
TINTERACTIONS_PER_GEN = 6
FUEL_PER_GEN = 0.03
GAS_PER_GEN = 0.06

# ITC conversion constants
MCCC_PER_ITC = 103  # 103 MCCC = 1 ITC
ITHREE_COIN_CAP = 1_300_030_030_030_300_030_003  # Max ITC supply
MCCC_ITC_MIN_LOT = Decimal("7")
ITC_FUEL_REQUIRED = Decimal("64")
ITC_GAS_REQUIRED = Decimal("65")
ITC_EUR_VALUE = Decimal("1862.03")

# Value calculations
INTERACTION_VALUE = 0.013  # Total points per interaction
BURN_RATE = 0.18

# Share rates
FUEL_SHARE_ACTIVE = 0.331
GAS_SHARE_ACTIVE = 0.113
GAS_SHARE_PASSIVE = 0.264
FUEL_SHARE_PASSIVE = 0.111

# Active → Passive transfer fee structure
FUEL_COST_SENDER = 0.004
GAS_GAIN_SENDER = 0.002
FUEL_GAIN_RECEIVER = 0.004
GAS_COST_RECEIVER = 0.002

# Burn rates
BURN_RATE_FUEL = 0.008
BURN_RATE_GAS = 0.005

# TIER_MULTIPLIERS = (MCCC, PIA/TIA, FUEL, GAS)
TIER_MULTIPLIERS = {
    "Iron":      (1.0,  1.0,  1.0,  1.0,  1.0),
    "Bronze":    (1.3,  1.5,  1.5,  1.3,  2.5),
    "Silver":    (1.7,  2.0,  2.0,  1.7,  3.75),
    "Gold":      (2.5,  3.0,  3.0,  2.5,  5.1),
    "Platinum":  (3.1,  3.5,  3.5,  3.1,  7.3),
    "Emerald":   (3.9,  4.0,  4.0,  3.9, 10.3),
    "Diamond":   (4.5,  5.0,  5.0,  4.5, 14.3),
    "Saphir":    (5.2,  5.5,  5.5,  5.2, 19.3),
    "Pearl":     (6.1,  6.5,  6.5,  6.3, 25.0),
}

# Tier system constants
TIER_ORDER = ["Iron", "Bronze", "Silver", "Gold", "Platinum", "Emerald", "Diamond", "Saphir", "Pearl"]

TIER_ALIAS_MAP = {
    "platin": "Platinum",
    "platinium": "Platinum",
    "gold+": "Gold",
    "sapphire": "Saphir",
    "saphire": "Saphir",
    "emerald+": "Emerald",
    "diamond": "Diamond",
    "pearl": "Pearl",
}

# Upgrade requirements
UPGRADE_INSTANT_ITC_COST = Decimal("0.0013")  # 0.13% of one ITC
UPGRADE_INSTANT_MIN_FOLLOWERS = 5000
UPGRADE_INSTANT_MIN_LISTENINGS = 200_000
UPGRADE_INSTANT_MIN_UPLOADS = 1
UPGRADE_ONCHAIN_MIN_LISTENINGS = 13_000
UPGRADE_ONCHAIN_MIN_INTERACTIONS = 13_000
UPGRADE_ONCHAIN_MIN_PLAYTIME_SECONDS = 780_000  # 13,000 minutes

TIER_FLAG_FIELDS = {
    "Iron": "membership_iron",
    "Bronze": "membership_bronze",
    "Silver": "membership_silver",
    "Gold": "membership_gold",
    "Platinum": "membership_platinum",
    "Emerald": "membership_emerald",
    "Diamond": "membership_diamond",
    "Saphir": "membership_saphir",
    "Pearl": "membership_pearl",
}

# Stream interaction system
STREAM_INTERACTION_TOKENS = ("mccc", "fuel", "gas")
STREAM_INTERACTION_PRECISION = Decimal("0.0000000001")
STREAM_INTERACTION_ACTIONS = {
    "love": {
        "label": "Send Love ❤️",
        "icon": "❤️",
        "description": "Light appreciation pulse for the host.",
        "cooldown": 12,
        "viewer": {
            "mccc": Decimal("-0.00034"),
            "fuel": Decimal("-0.0060"),
            "gas": Decimal("-0.0021"),
        },
        "host": {
            "mccc": Decimal("0.00029"),
            "fuel": Decimal("0.0018"),
            "gas": Decimal("0.0014"),
        },
        "chain": {
            "mccc": Decimal("0.00005"),
            "fuel": Decimal("0.0006"),
            "gas": Decimal("0.0004"),
        },
        "points": 1.0,
    },
    "boost": {
        "label": "Boost ⚡",
        "icon": "⚡",
        "description": "Bigger push that also feeds chain reserves.",
        "cooldown": 20,
        "viewer": {
            "mccc": Decimal("-0.00105"),
            "fuel": Decimal("-0.0125"),
            "gas": Decimal("-0.0042"),
        },
        "host": {
            "mccc": Decimal("0.00081"),
            "fuel": Decimal("0.0031"),
            "gas": Decimal("0.0027"),
        },
        "chain": {
            "mccc": Decimal("0.00015"),
            "fuel": Decimal("0.0011"),
            "gas": Decimal("0.0008"),
        },
        "points": 2.0,
    },
    "tip": {
        "label": "Tip 💸",
        "icon": "💸",
        "description": "High-impact support for spotlight moments.",
        "cooldown": 45,
        "viewer": {
            "mccc": Decimal("-0.00330"),
            "fuel": Decimal("-0.0220"),
            "gas": Decimal("-0.0095"),
        },
        "host": {
            "mccc": Decimal("0.00270"),
            "fuel": Decimal("0.0051"),
            "gas": Decimal("0.0048"),
        },
        "chain": {
            "mccc": Decimal("0.00041"),
            "fuel": Decimal("0.0017"),
            "gas": Decimal("0.0012"),
        },
        "points": 4.0,
    },
}

STREAM_INTERACTION_DEFAULT_ACTION = "love"
STREAM_INTERACTION_RATE_LIMIT = 6  # per window per user per session
STREAM_INTERACTION_WINDOW_SECONDS = 60

# =============================================================================
# STREAMING PLATFORM CONFIGURATIONS
# # Moved from app.py during refactoring - lines ~4100-4200
# =============================================================================
STREAMING_PLATFORMS = {
    "youtube": {
        "name": "YouTube",
        "base_url": "https://www.youtube.com",
        "api_endpoint": "https://www.youtube.com/oembed",
        "supported_formats": ["video", "audio"],
        "requires_auth": False,
        "rate_limit": 100,  # requests per hour
        "icon": "📺",
        "color": "#FF0000"
    },
    "twitch": {
        "name": "Twitch",
        "base_url": "https://www.twitch.tv",
        "api_endpoint": "https://api.twitch.tv/helix",
        "supported_formats": ["video", "audio"],
        "requires_auth": True,
        "rate_limit": 120,
        "icon": "🎮",
        "color": "#9146FF"
    },
    "soundcloud": {
        "name": "SoundCloud",
        "base_url": "https://soundcloud.com",
        "api_endpoint": "https://soundcloud.com/oembed",
        "supported_formats": ["audio"],
        "requires_auth": False,
        "rate_limit": 200,
        "icon": "🎵",
        "color": "#FF5500"
    },
    "spotify": {
        "name": "Spotify",
        "base_url": "https://open.spotify.com",
        "api_endpoint": "https://api.spotify.com/v1",
        "supported_formats": ["audio"],
        "requires_auth": True,
        "rate_limit": 100,
        "icon": "🎶",
        "color": "#1DB954"
    },
    "apple_music": {
        "name": "Apple Music",
        "base_url": "https://music.apple.com",
        "api_endpoint": "https://api.music.apple.com/v1",
        "supported_formats": ["audio"],
        "requires_auth": True,
        "rate_limit": 100,
        "icon": "🍎",
        "color": "#FA243C"
    },
    "bandcamp": {
        "name": "Bandcamp",
        "base_url": "https://bandcamp.com",
        "api_endpoint": None,
        "supported_formats": ["audio", "video"],
        "requires_auth": False,
        "rate_limit": 50,
        "icon": "🎸",
        "color": "#1DAFCC"
    },
    "vimeo": {
        "name": "Vimeo",
        "base_url": "https://vimeo.com",
        "api_endpoint": "https://api.vimeo.com",
        "supported_formats": ["video"],
        "requires_auth": True,
        "rate_limit": 100,
        "icon": "🎬",
        "color": "#00AD4E"
    },
    "mixcloud": {
        "name": "Mixcloud",
        "base_url": "https://mixcloud.com",
        "api_endpoint": "https://api.mixcloud.com",
        "supported_formats": ["audio"],
        "requires_auth": False,
        "rate_limit": 100,
        "icon": "🎧",
        "color": "#52C8AA"
    }
}

# SCP Configuration for Streaming Websites
SCP_STREAMING_CONFIG = {
    "enabled": True,
    "max_file_size": 500 * 1024 * 1024,  # 500MB
    "allowed_extensions": {'.mp4', '.webm', '.mp3', '.wav', '.ogg', '.m4a', '.aac', '.flac'},
    "temp_directory": "temp/scp_downloads",
    "cleanup_interval": 3600,  # 1 hour in seconds
    "max_concurrent_downloads": 5,
    "user_rate_limit": {
        "free_tier": 10,  # downloads per day
        "premium_tier": 100
    }
}

SUPPORTED_CRYPTO_TARGETS = {
    "BTC": {"label": "Bitcoin", "icon": "₿"},
    "ETH": {"label": "Ethereum", "icon": "Ξ"},
    "USDT": {"label": "Tether (USDT)", "icon": "₮"},
}

DEFAULT_CRYPTO_EXCHANGE_RATES = {
    # Rates represent how much target asset you receive per 1 unit of source asset
    "money": {  # Euros
        "BTC": Decimal("0.0000150"),
        "ETH": Decimal("0.000220"),
        "USDT": Decimal("1.08"),  # assumes EUR → USDT
    },
    "mccc": {
        "BTC": Decimal("0.00000045"),
        "ETH": Decimal("0.0000065"),
        "USDT": Decimal("0.0325"),
    },
    "itc": {
        "BTC": Decimal("0.00000009"),
        "ETH": Decimal("0.0000013"),
        "USDT": Decimal("0.0061"),
    },
}

CRYPTO_SOURCE_LABELS = {
    "money": {"label": "Euro Balance", "unit": "€"},
    "mccc": {"label": "McCC Balance", "unit": "McCC"},
    "itc": {"label": "ITC Balance", "unit": "ITC"},
}

# =============================================================================
# FILE UPLOAD CONFIGURATIONS
# # Moved from app.py during refactoring - lines ~1695-1707
# =============================================================================

LIVE_MEDIA_ALLOWED_EXTENSIONS = {
    'video': {'.mp4', '.webm', '.mov', '.mkv', '.avi'},
    'audio': {'.mp3', '.wav', '.ogg', '.m4a', '.aac', '.flac', '.opus'}
}

AD_ALLOWED_EXTENSIONS = {
    'video': {'.mp4', '.webm', '.mov', '.mkv', '.avi', '.flv'},
    'audio': {'.mp3', '.wav', '.ogg', '.m4a', '.opus'},
    'banner': {'.jpg', '.jpeg', '.png', '.gif', '.webp'}
}

#Normal Multi_Search-Engine-CONSTANTS To Search The Whole DApp!


SEARCH_PAGE_INDEX = [
    {
        "label": "🎵 MusicChain Frontpage",
        "endpoint": "musicchain",
        "description": "Landing hub with trending tracks, boosts, and community highlights.",
        "keywords": ["musicchain", "frontpage", "home", "index", "feed"],
    },
    {
        "label": "🚀 Welcome Frontpage",
        "endpoint": "frontpage",
        "description": "First look at MusicChain happenings and featured launches.",
        "keywords": ["frontpage", "welcome", "start", "overview", "news"],
    },
    {
        "label": "⚠️ MusicChain Disclaimer",
        "endpoint": "disclaimer",
        "description": "Legal, responsibility, and transparency notes for the platform.",
        "keywords": ["disclaimer", "legal", "policy", "terms", "notice"],
    },
    {
        "label": "🧱 Track Blockchain",
        "endpoint": "track_blockchain",
        "description": "Explore TrackChain blocks, subblocks, and boosted track history.",
        "keywords": ["track", "block", "blockchain", "trackchain", "chain"],
    },
    {
        "label": "🧱 I3lockchain Explorer",
        "endpoint": "I3lockchain_view",
        "description": "Inspect I3 Blocks, ITC SubBlocks, and minting activity.",
        "keywords": ["i3", "i3lockchain", "i3lockchain-view", "i3lockchain view", "itc", "pentablock", "blockchain", "lockchain"],
    },
    {
        "label": "📢 Advertising Hub",
        "endpoint": "advertising",
        "description": "Browse active advertising campaigns and viewer rewards.",
        "keywords": ["advertising", "ads", "campaigns", "sponsorship", "promo"],
    },
    {
        "label": "🛠️ Advertising Manager",
        "endpoint": "advertising_manage",
        "description": "Launch, edit, and monitor your own advertising campaigns.",
        "keywords": ["advertising", "manage", "campaign", "creator", "sponsor"],
    },
    {
        "label": "💼 Ad Exchange",
        "endpoint": "advertising_exchange",
        "description": "Redeem AIA rewards and discover premium sponsor offers.",
        "keywords": ["advertising", "exchange", "aia", "rewards"],
    },
    {
        "label": "📚 Library",
        "endpoint": "library",
        "description": "Full track library with genre filters and discovery tools.",
        "keywords": ["library", "tracks", "catalog", "collection"],
    },
    {
        "label": "💜 Favourite Recordings",
        "endpoint": "favourite_recordings",
        "description": "Your saved and favourited recordings across MusicChain.",
        "keywords": ["favourite", "favorites", "liked", "recordings"],
    },
    {
        "label": "📡 Live Stream",
        "endpoint": "stream",
        "description": "Jump into MusicChain stream mode for continuous playback.",
        "keywords": ["stream", "radio", "live"],
    },
    {
        "label": "💰 Cash & Claims",
        "endpoint": "cash",
        "description": "Claim daily McCC, generation rewards, and manage resources.",
        "keywords": ["cash", "claim", "rewards", "mccc", "fuel", "gas"],
    },
    {
        "label": "🔝 Top Chainers",
        "endpoint": "top_chainers",
        "description": "Track the most influential chainers across the network.",
        "keywords": ["top", "chainers", "leaderboard", "rank"],
    },
    {
        "label": "⚡ Upgrade Instantly Membership",
        "endpoint": "upgrade_instantly_membership",
        "description": "Fast-track your account to Diamond/Saphir/Pearl tiers.",
        "keywords": ["upgrade", "membership", "instant", "diamond", "saphir"],
    },
    {
        "label": "💱 ITC Exchange Offer",
        "endpoint": "itc_exchange",
        "description": "Swap €250 or McCC into ITC to back UpgradeInstantly contracts.",
        "keywords": ["exchange", "itc", "fiat", "swap", "conversion"],
    },
    {
        "label": "🗂️ MusicChain Index",
        "endpoint": "index",
        "description": "Index of tracks with filtering across artists and genres.",
        "keywords": ["index", "catalog", "list", "tracks"],
    },
    {
        "label": "📊 Dashboard Overview",
        "description": "Personal analytics, boosts, and chain health indicators.",
        "keywords": ["dashboard", "analytics", "stats", "overview"],
    },
    {
        "label": "📝 Sign Up",
        "endpoint": "signup",
        "description": "Create your MusicChain account and join the ecosystem.",
        "keywords": ["signup", "register", "join", "account"],
    },
    {
        "label": "🔑 Login",
        "endpoint": "login",
        "description": "Access your MusicChain account and dashboard.",
        "keywords": ["login", "sign in", "access", "account"],
    },
    {
        "label": "🚪 Logout",
        "endpoint": "logout",
        "description": "Sign out of your MusicChain session securely.",
        "keywords": ["logout", "sign out", "exit"],
    },
    {
        "label": "🎟️ Membership Tiers",
        "endpoint": "membership",
        "description": "Compare tier multipliers, perks, and upgrade paths.",
        "keywords": ["membership", "tiers", "upgrade", "benefits"],
    },
    {
        "label": "🛒 Resource Shop",
        "endpoint": "shop",
        "description": "Purchase McCC, Fuel, Gas, and interaction bundles.",
        "keywords": ["shop", "store", "resource", "buy", "bundle"],
    },
    {
        "label": "🤝 Trading Market",
        "endpoint": "trading_market",
        "description": "Peer-to-peer trades for McCC, Fuel, Gas, PIA, and TIA.",
        "keywords": ["trade", "market", "exchange", "peer"],
    },
    {
        "label": "🎬 Live Sessions",
        "endpoint": "live_session",
        "description": "Discover live audio/video sessions and interact in real time.",
        "keywords": ["live", "session", "stream", "sia", "broadcast"],
    },
    {
        "label": "🎧 MusicChain Radio",
        "endpoint": "radio",
        "description": "Continuous personalised playback based on your favourites.",
        "keywords": ["radio", "playlist", "continuous", "playback"],
    },
    {
        "label": "🧪 MusicChain Fuel Lab",
        "endpoint": "musicchainfuel",
        "description": "Deep dive into FUEL economics, usage, and supply metrics.",
        "keywords": ["fuel", "economy", "resource", "analytics"],
    },
    {
        "label": "🧪 MusicChain Gas Hub",
        "endpoint": "musicchaingas",
        "description": "Analyse GAS reserves, flows, and sustainability mechanisms.",
        "keywords": ["gas", "resource", "economy", "analytics"],
    },
    {
        "label": "📈 In-Depth Score Board",
        "endpoint": "in_depth_score_board",
        "description": "Daily chain-wide stats, claims, and interaction totals.",
        "keywords": ["scoreboard", "daily", "stats", "claims"],
    },
    {
        "label": "🏦 MusicChain iThree Balances",
        "endpoint": "musicchainiThree",
        "description": "Global McCC, Fuel, Gas, and ITC treasury overview.",
        "keywords": ["itre", "balances", "treasury", "musicchain"],
    },
    {
        "label": "📨 Support Center",
        "endpoint": "support.support",
        "description": "Reach the MusicChain support hub for help and guidance.",
        "keywords": ["support", "help", "contact", "assistance"],
    },
    {
        "label": "📜 Terms & Conditions",
        "endpoint": "tac.tac",
        "description": "Review MusicChain usage terms and governance policies.",
        "keywords": ["terms", "conditions", "policy", "legal"],
    },
    {
        "label": "🔐 Data Privacy",
        "endpoint": "dataprivacy.dataprivacy",
        "description": "Understand how MusicChain handles and protects your data.",
        "keywords": ["privacy", "data", "gdpr", "protection"],
    },
    {
        "label": "🍪 Cookies Settings",
        "endpoint": "cookies.cookies",
        "description": "Manage MusicChain cookie preferences and categories.",
        "keywords": ["cookies", "preferences", "consent"],
    },
    {
        "label": "❓ Frequently Asked Questions",
        "endpoint": "faqs.faqs",
        "description": "Browse common MusicChain questions and detailed answers.",
        "keywords": ["faq", "questions", "help", "answers"],
    },
    {
        "label": "ℹ️ Impressum",
        "endpoint": "impressum.impressum",
        "description": "Company details and formal contact information.",
        "keywords": ["impressum", "contact", "legal", "company"],
    },
    {
        "label": "🔙 Backpage Farewell",
        "endpoint": "backpage.backpage",
        "description": "See-you-soon landing page when leaving MusicChain.",
        "keywords": ["backpage", "farewell", "goodbye", "outro"],
    },
    {
        "label": "💬 Discord Community",
        "endpoint": "discord",
        "description": "Join the MusicChain Discord server for live community chat.",
        "keywords": ["discord", "community", "chat", "server"],
    },
]


# Example conversion rates
CONVERSION_RATES = {
    ('mccc', 'fuel'): 3,
    ('mccc', 'gas'): 12,
    ('fuel', 'mccc'): 0.33,
    ('gas', 'mccc'): 0.0825,
    ('fuel', 'gas'): 4.0,
    ('gas', 'fuel'): 0.25
}

# Consolidated resource generation rates - removed duplicates
RESOURCE_RATES = {
    'mccc': {
        'creator': {
            'per_sec': 0.00000000361,
            'like_count': 0.00016,
            'boost_count': 0.00016,
            'track_followers_count': 0.025,
            'downloads_count': 0.231,
            'comment_count': 0.00016,
        },
        'listener': {
            'per_sec': 0.0000003521316,
            'like_count': 0.00023,
            'boost_count': 0.00023,
            'track_followers_count': -0.025,
            'downloads_count': -0.231,
            'comment_count': 0.00023,
        },
        'chain': {
            'per_sec': 0.00000000301,
            'like_count': 0.00120,
            'boost_count': 0.00120,
            'track_followers_count': 0.00120,
            'downloads_count': 0.00120,
            'comment_count': 0.00120,
        }
    },
    'fuel': {
        'creator': {
            'per_sec': 0.0000000045313,
            'like_count': 0.00620,
            'boost_count': 0.00120,
            'track_followers_count': 0.00120,
            'downloads_count': 0.00120,
            'comment_count': 0.00370,
        },
        'listener': {
            'per_sec': -0.0000007,
            'like_count': -0.00850,
            'boost_count': -0.00350,
            'track_followers_count': -0.00380,
            'downloads_count': -0.00350,
            'comment_count': -0.00100,
        },
        'chain': {
            'per_sec': 0.0000000274,
            'like_count': 0.00120,
            'boost_count': 0.00120,
            'track_followers_count': 0.00120,
            'downloads_count': 0.00120,
            'comment_count': 0.00120,
        }
    },
    'gas': {
        'creator': {
            'per_sec': -0.0000000131,
            'like_count': -0.00280,
            'boost_count': 0.00220,
            'track_followers_count': -0.00280,
            'downloads_count': -0.00280,
            'comment_count': -0.00280,
        },
        'listener': {
            'per_sec': 0.00000000361,
            'like_count': 0.00120,
            'boost_count': -0.00380,
            'track_followers_count': 0.00120,
            'downloads_count': 0.00120,
            'comment_count': -0.00130,
        },
        'chain': {
            'per_sec': 0.0000000381,
            'like_count': 0.00120,
            'boost_count': 0.00120,
            'track_followers_count': 0.00120,
            'downloads_count': 0.00120,
            'comment_count': 0.00120,
        }
    }
}

ITC_SUBBLOCKS_PER_BLOCK = 30
ITC_BLOCKS_PER_MAIN_BLOCK = 13