DEFAULT_MYSQL_URI = os.getenv(
    "DEFAULT_MYSQL_URI",
    "mysql+pymysql://MusicChainiThreeUser:TestZ123@localhost/MusicChainDatabase",
)

# Database Config
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError

preferred_db = os.getenv("DATABASE_URL", DEFAULT_MYSQL_URI)
# Quick probe: ensure we can connect; fail fast if not
try:
    probe_engine = create_engine(preferred_db, pool_pre_ping=True)
    conn = probe_engine.connect()
    conn.close()
except Exception as exc:
    raise RuntimeError(
        f"Unable to connect to configured database URI '{preferred_db}'. "
        "Set DATABASE_URL or DEFAULT_MYSQL_URI to a reachable MySQL instance."
    ) from exc

preferred_db = os.getenv("DATABASE_URL", 'mysql+pymysql://MusicChainiThreeUser:TestZ123@localhost/MusicChainDatabase')
app.config['SQLALCHEMY_DATABASE_URI'] = preferred_db

app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SQLALCHEMY_POOL_RECYCLE'] = 3600
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
        "pool_size": 20,           # reduced number of persistent connections
        "pool_recycle": 1800,      # recycle connections after 30 min
        "pool_pre_ping": True        # validate connections before use
    }
default_graphql = os.getenv("GRAPHQL_ENDPOINT", "https://api.thegraph.com/subgraphs/name/musicchain/musicchain")
app.config["GRAPHQL_ENDPOINT"] = default_graphql
app.config["SESSION_TYPE"] = "filesystem"
# Initialize Extensions
db.init_app(app)
#register_waf(app)

buffer_handler = BufferHandler()
buffer_handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))

# server logs - using simple file handler instead
import logging
from logging.handlers import RotatingFileHandler
server_db_handler = RotatingFileHandler('logs/server.log', maxBytes=10485760, backupCount=5)
server_db_handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
logging.getLogger().addHandler(server_db_handler)

# MotorX logs - using simple file handler instead
motorx_db_handler = RotatingFileHandler('logs/motorx.log', maxBytes=10485760, backupCount=5)
motorx_db_handler.setFormatter(logging.Formatter("[MOTORX] %(asctime)s [%(levelname)s] %(message)s"))
logging.getLogger().addHandler(motorx_db_handler)

# --- Root logger configuration ---
root_logger = logging.getLogger()
root_logger.setLevel(logging.INFO)

# remove all old handlers
for h in list(root_logger.handlers):
    root_logger.removeHandler(h)

root_logger.addHandler(buffer_handler)

# Optional console output
console_handler = logging.StreamHandler()
console_handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
root_logger.addHandler(console_handler)

logging.getLogger("sqlalchemy").setLevel(logging.WARNING)
logging.getLogger("mysql").setLevel(logging.WARNING)
logging.getLogger("werkzeug").setLevel(logging.WARNING)

attach_buffer_to_flask_logger(app)

# Attach a shared solver instance to current_app for SSE access
with app.app_context():
    current_app.motorx_solver = MotorXProblemSolver(db=db, logger=current_app.logger)
    try:
        ensure_advertising_view_schema()
    except Exception as exc:
        current_app.logger.warning("⚠️ Failed to ensure advertising_view schema integrity: %s", exc)
    try:
        ensure_advertising_campaign_schema()
    except Exception as exc:
        current_app.logger.warning("⚠️ Failed to ensure advertising_campaign schema integrity: %s", exc)







csrf.init_app(app)

# Ensure URI is set (prefers MySQL, falls back to SQLite)
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

app.motorx_solver = MotorXProblemSolver(db, app.logger)

# Base Config
app.config['ENV'] = os.getenv("FLASK_ENV", "development")
app.config['DEBUG'] = app.config['ENV'] == "development"
app.config['SECRET_KEY'] = os.getenv("SECRET_KEY", "fallback-default-key")

# Static/Upload
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'static', 'uploads')
AudioSegment.converter = "/usr/bin/ffmpeg"
app.config['UPLOAD_FOLDER'] = os.getenv("UPLOAD_FOLDER", UPLOAD_FOLDER)

AD_UPLOAD_SUBDIR = os.path.join('ads')
AD_UPLOAD_FOLDER = os.path.join(app.static_folder, AD_UPLOAD_SUBDIR)
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(AD_UPLOAD_FOLDER, exist_ok=True)
app.config['AD_UPLOAD_FOLDER'] = AD_UPLOAD_FOLDER

LIVE_MEDIA_SUBDIR = os.path.join('live_sessions')
LIVE_MEDIA_FOLDER = os.path.join(app.config['UPLOAD_FOLDER'], LIVE_MEDIA_SUBDIR)
os.makedirs(LIVE_MEDIA_FOLDER, exist_ok=True)
app.config['LIVE_MEDIA_FOLDER'] = LIVE_MEDIA_FOLDER

LIVE_MEDIA_ALLOWED_EXTENSIONS = {
    'video': {'.mp4', '.webm', '.mov', '.mkv', '.avi'},
    'audio': {'.mp3', '.wav', '.ogg', '.m4a', '.aac', '.flac', '.opus'}
}

app.config['LIVE_STREAM_INGEST_BASE'] = os.getenv('LIVE_STREAM_INGEST_BASE')
app.config['LIVE_STREAM_PLAYBACK_BASE'] = os.getenv('LIVE_STREAM_PLAYBACK_BASE')

AD_ALLOWED_EXTENSIONS = {
    'video': {'.mp4', '.webm', '.mov', '.mkv', '.avi', '.flv'},
    'audio': {'.mp3', '.wav', '.ogg', '.m4a', '.opus'},
    'banner': {'.jpg', '.jpeg', '.png', '.gif', '.webp'}
}



# Session Config (Redis)
app.config['SESSION_TYPE'] = 'redis'
app.config['SESSION_PERMANENT'] = False
app.config['SESSION_USE_SIGNER'] = True
app.config['SESSION_KEY_PREFIX'] = "flask_session:"
app.config['SESSION_REDIS'] = redis.Redis(host='localhost', port=6380, db=0)
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=24)
app.config['MAX_CONTENT_LENGTH'] = 200 * 1024 * 1024
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SECURE'] = app.config['ENV'] == 'production'
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['SECRET_KEY'] = "super-secret-key"
app.config['SESSION_COOKIE_NAME'] = "musicchain_session"
app.config['SESSION_COOKIE_EXPIRES'] = False
app.config['WTF_CSRF_TIME_LIMIT'] = 130 * 60  # 130 minutes
app.config['WTF_CSRF_ENABLED'] = True  # Explicitly enable CSRF
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(minutes=130)
app.permanent_session_lifetime = timedelta(minutes=130)

# Redis Cache Configuration for Event-Driven Architecture
try:
    from config.redis_config import configure_redis
    from routes.interactions.track_interactions_async import track_interactions_async_bp
    
    # Configure Redis cache
    app = configure_redis(app)
    app.logger.info("Redis cache configured successfully")
    
    # Register async blueprint
    app.register_blueprint(track_interactions_async_bp, url_prefix='/async')
    app.logger.info("Async interactions blueprint registered")
    
    # Register CLUB blueprint
    try:
        from routes.club.club_routes import club_bp
        app.register_blueprint(club_bp, url_prefix='/club')
        app.logger.info("CLUB blueprint registered")
    except ImportError as e:
        app.logger.warning(f"CLUB blueprint not available: {e}")
    
    # Register CLUB graph visualization blueprint
    try:
        from routes.club.club_graph_routes import club_graph_bp
        app.register_blueprint(club_graph_bp, url_prefix='/club/graph')
        app.logger.info("CLUB graph blueprint registered")
    except ImportError as e:
        app.logger.warning(f"CLUB graph blueprint not available: {e}")
    
    # Register elite circle and physics API endpoints
    try:
        from routes.club.elite_circles_bp import elite_circles_bp
        app.register_blueprint(elite_circles_bp, url_prefix='/club/elite')
        app.logger.info("Elite circles blueprint registered")
    except ImportError as e:
        app.logger.warning(f"Elite circles blueprint not available: {e}")
    
    # Register society simulation API endpoints
    try:
        from routes.club.society_simulation_bp import society_simulation_bp
        app.register_blueprint(society_simulation_bp, url_prefix='/club/society')
        app.logger.info("Society simulation blueprint registered")
    except ImportError as e:
        app.logger.warning(f"Society simulation blueprint not available: {e}")
    
except ImportError as e:
    app.logger.warning(f"Redis cache or async routes not available: {e}")
except Exception as e:
    app.logger.error(f"Failed to configure Redis cache: {e}")

import sys

app.config['MAIL_SERVER'] = 'localhost'
app.config['MAIL_PORT'] = 25
app.config['MAIL_USE_TLS'] = False
app.config['MAIL_USE_SSL'] = False
app.config['MAIL_USERNAME'] = None
app.config['MAIL_PASSWORD'] = None
app.config['MAIL_DEFAULT_SENDER'] = 'no-reply@musicchaini3.com'
app.config['MAIL_SUPPRESS_SEND'] = False
app.config['MAIL_DEBUG'] = True

CORS(app, supports_credentials=True, origins=["http://musicchaini3.com", "https://musicchaini3.com", "http://localhost:5000", "https://localhost:5000", "http://127.0.0.1:5000", "https://127.0.0.1:5000"])

# Redis + Caching
cache = Cache(app, config={'CACHE_TYPE': 'simple'})

# Security - Caddy handles SSL termination, so disable force_https
talisman = Talisman(app, content_security_policy=None, force_https=False)

# URL Configuration - Set the correct server domain
app.config['PREFERRED_URL_SCHEME'] = 'https'
app.config['SERVER_NAME'] = 'musicchaini3.com'

csrf.init_app(app)

# Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app.config['REMEMBER_COOKIE_DURATION'] = timedelta(days=7)

app.config.update(
    SECRET_KEY='your-secret',
    PERMANENT_SESSION_LIFETIME=timedelta(hours=3),
    WTF_CSRF_TIME_LIMIT=6 * 60 * 60,
    REMEMBER_COOKIE_DURATION=timedelta(days=7),
)
app.config.setdefault("SESSION_TIMEOUT_MINUTES", 60)
app.config.setdefault("DISABLE_SESSION_TIMEOUT", True)

# Register Flask decorators from helpers_complete
app.before_request(keep_session_fresh)
app.context_processor(inject_safe_csrf)

# Ensure Celery configuration is set
app.config.update(
    BROKER_URL='redis://localhost:6380/0',  # Correct key for broker URL
    RESULT_BACKEND='redis://localhost:6380/0',  # Correct key for result backend
    TASK_SERIALIZER='json',
    RESULT_SERIALIZER='json',
    ACCEPT_CONTENT=['json'],
    TIMEZONE='UTC',
    ENABLE_UTC=True
)

LEVELS = {
    "green": 0,
    "yellow": 1,
    "orange": 2,
    "red": 3,
}

with app.app_context():
    blockchain = Blockchaini3()
    app.blockchain = blockchain
    print("✅ Blockchain instance attached to app.")

# bcrypt = Bcrypt(app)
migrate = Migrate(app, db)
login_manager = LoginManager(app)
login_manager.login_view = 'login'



def log_to_musicchain(event: str, user_id=None, reason=None, **kwargs):
    """Log events to MusicChainLog database table"""
    try:
        if has_app_context():
            print(f"🔍 log_to_musicchain called: event={event}, user_id={user_id}, reason={reason}")
            # Use system user ID (1) for unauthenticated calls
            effective_user_id = user_id if user_id else 1
            log_entry = MusicChainLog(
                user_id=effective_user_id,
                track_id=None,  # API calls don't have track_id
                fuel_delta=0.0,  # API calls don't affect fuel
                mccc_delta=0.0,  # API calls don't affect mccc
                gas_delta=0.0,   # API calls don't affect gas
                itc_delta=0.0,   # API calls don't affect itc
                reason=reason or event,
                timestamp=datetime.utcnow()
            )
            db.session.add(log_entry)
            db.session.commit()
            print(f"✅ Successfully logged to MusicChainLog: {event}")
        else:
            print("❌ No app context in log_to_musicchain")
    except Exception as e:
        app.logger.error(f"Failed to log to MusicChainLog: {e}")
        print(f"❌ Failed to log to MusicChainLog: {e}")
        db.session.rollback()

# API call logging decorator
print("🚀🚀🚀 APP LOADING WITH DECORATOR FIXES! 🚀🚀🚀")

def log_api_call(func):
    """Decorator to log API calls to MusicChainLog"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        # Log API call before execution
        try:
            print("🔥🔥🔥 DECORATOR CALLED! 🔥🔥🔥")
            print("🔍 Trying to get current_user...")
            
            # Import current_user locally to avoid circular import issues
            from flask_login import current_user
            
            user_id = current_user.id if current_user and current_user.is_authenticated else None
            print(f"🔍 Got user_id: {user_id}")
            
            print(f"🔍 About to call log_to_musicchain...")
            log_to_musicchain("api_request", user_id=user_id, reason="api_call")
            print("🔍 log_to_musicchain call completed")
        except Exception as e:
            app.logger.error(f"Failed to log API call: {e}")
            print(f"❌ Failed to log API call in decorator: {e}")
            import traceback
            print(f"❌ Traceback: {traceback.format_exc()}")
        
        # Execute the original function
        return func(*args, **kwargs)
    return wrapper
