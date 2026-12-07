
# Initialize Flask app
app = Flask(__name__, static_url_path='/static', static_folder='static', template_folder='templates')

# Fix MIME types for JavaScript files
import mimetypes
mimetypes.add_type('application/javascript', '.js')
mimetypes.add_type('text/css', '.css')

# app.add_url_rule('/promotion', endpoint='promotion', view_func=promotion, methods=['GET', 'POST'])  # Commented out since promotion function is commented out
# Note: ProxyFix removed as it conflicts with Socket.IO WebSocket handling
# app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

# Initialize Socket.IO for live sessions
if SOCKETIO_AVAILABLE:
    # Use eventlet for proper WebSocket support
    try:
        import eventlet
        async_mode = 'eventlet'
        print("🔧 Using eventlet async_mode for Socket.IO")
    except ImportError:
        async_mode = 'threading'
        print("⚠️ Eventlet not available, falling back to threading mode")
    
    # Configure Socket.IO for both local and production environments
    # Enable Redis message queue for production scaling
    try:
        import redis
        # Detect environment
        is_production = os.environ.get('FLASK_ENV') == 'production' or os.environ.get('PYTHONUNBUFFERED') == '1'
        
        if is_production:
            # Production Redis server
            redis_host = os.environ.get('REDIS_HOST', '127.0.0.1')
            redis_port = int(os.environ.get('REDIS_PORT', 6380))  # Your server uses 6380
            redis_password = os.environ.get('REDIS_PASSWORD')
        else:
            # Local development
            redis_host = 'localhost'
            redis_port = 6380
            redis_password = None
            
        redis_client = redis.Redis(
            host=redis_host, 
            port=redis_port, 
            password=redis_password,
            db=0,
            socket_connect_timeout=5
        )
        redis_client.ping()  # Test connection
        message_queue = f"redis://{redis_host}:{redis_port}/0"
        print(f"🔧 Running in {'production' if is_production else 'development'} mode with Redis at {redis_host}:{redis_port}")
    except Exception as e:
        message_queue = None
        print(f"⚠️ Redis not available, running in single-worker mode: {e}")
    
    socketio = SocketIO(
        app, 
        cors_allowed_origins="*", 
        async_mode=async_mode,
        message_queue=message_queue,  # Add message queue
        logger=True,  # Enable logging for debugging
        engineio_logger=True,  # Enable engine.io logging
        ping_timeout=60,
        ping_interval=25,
        max_http_buffer_size=1e8,  # 100 MB
        allow_upgrades=True,  # Allow WebSocket upgrade
        http_compression=True,
        compression_threshold=1024,
        cookie=None,  # Disable cookies for CORS
        socketio_path='/socket.io'  # Explicit path
    )
    app.logger.info(f"🔌 Socket.IO initialized for live sessions (async_mode={async_mode})")
else:
    # Use dummy socketio if not available
    socketio = DummySocketIO()
    app.logger.warning("⚠️ Socket.IO not available, using dummy implementation")

# Socket-to-user mapping for WebRTC direct messaging
socket_to_user = {}  # Maps socket ID to user identifier
user_to_sockets = {}  # Maps user identifier to list of socket IDs
host_sid_by_session = {}  # NEW: Maps session_id to host socket ID

# Initialize Automation API (if available)
try:
    from automation_api import init_automation_api
    from automation_suite import get_automation_suite
    # Initialize with real automation suite
    automation_suite = get_automation_suite()
    workflow_engine = automation_suite.workflow_engine
    init_automation_api(app, automation_suite, workflow_engine)
    app.logger.info("🤖 Automation API initialized with real suite")
except ImportError as e:
    app.logger.warning(f"⚠️ Automation API not available: {e}")
except Exception as e:
    app.logger.error(f"❌ Failed to initialize Automation API: {e}")

# Initialize KAI API
try:
    from kai_api import init_kai_api
    init_kai_api(app)
    app.logger.info("🤖 KAI API initialized")
except ImportError as e:
    app.logger.warning(f"⚠️ KAI API not available: {e}")
except Exception as e:
    app.logger.error(f"❌ Failed to initialize KAI API: {e}")