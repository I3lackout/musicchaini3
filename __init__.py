# --- Eventlet Monkey Patching (must be before any other imports) ---
try:
    import eventlet
    eventlet.monkey_patch()
    print("🔧 Eventlet monkey patching applied for WebSocket support")
except ImportError:
    print("⚠️ Eventlet not available, WebSocket support may be limited")

import os
import sys
from pathlib import Path
from importlib import import_module
import importlib.util
from flask import Flask, Blueprint
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_bcrypt import Bcrypt
from flask_mail import Mail
from flask_cors import CORS
from flask_migrate import Migrate
from flask_session import Session
from flask_caching import Cache
from flask_talisman import Talisman

# --- Initialize extensions (no app yet) ---
db = SQLAlchemy()
bcrypt = Bcrypt()
login_manager = LoginManager()
mail = Mail()
cors = CORS()
migrate = Migrate()
session = Session()
cache = Cache()
talisman = Talisman()

MODULE_DIR = Path(__file__).resolve().parent
_candidate_root = MODULE_DIR
if not (_candidate_root / "blueprint_files").is_dir():
    _candidate_root = MODULE_DIR.parent
PROJECT_ROOT = _candidate_root
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

DEFAULT_MYSQL_URI = os.getenv("DEFAULT_MYSQL_URI")

_BLUEPRINT_MODULES = [
    ("blueprint_files.charts_bp", "charts_bp"),
    ("blueprint_files.search_bp", "search_bp"),
    ("blueprint_files.notifications_bp", "notifications_bp"),
    ("blueprint_files.more_bp", "more_bp"),
    ("blueprint_files.aboutus_bp", "aboutus_bp"),
    ("blueprint_files.blog_bp", "blog_bp"),
    ("blueprint_files.copyright_bp", "copyright_bp"),
    ("blueprint_files.creators_bp", "creators_bp"),
    ("blueprint_files.dapp_bp", "dapp_bp"),
    ("blueprint_files.development_bp", "development_bp"),
    ("blueprint_files.membership_bp", "membership_bp"),
    ("blueprint_files.support_bp", "support_bp"),
    ("blueprint_files.backpage_bp", "backpage_bp"),
    ("blueprint_files.tac_bp", "tac_bp"),
    ("blueprint_files.cookies_bp", "cookies_bp"),
    ("blueprint_files.dataprivacy_bp", "dataprivacy_bp"),
    ("blueprint_files.faqs_bp", "faqs_bp"),
    ("blueprint_files.impressum_bp", "impressum_bp"),
    ("blueprint_files.likes_bp", "likes_bp"),
    ("blueprint_files.insights_bp", "insights_bp"),
    ("blueprint_files.effectificienty_bp", "effectificienty_bp"),
    ("blueprint_files.whotofollow_bp", "whotofollow_bp"),
    ("blueprint_files.marketing_bp", "marketing_bp"),
    ("blueprint_files.whotocollaborate_bp", "whotocollaborate_bp"),
    ("blueprint_files.partnership_bp", "partnership_bp"),
    ("blueprint_files.indepth_bp", "indepth_bp"),
    ("blueprint_files.logout_bp", "logout_bp"),
    ("blueprint_files.mccc_bp", "mccc_bp"),
    ("blueprint_files.attention_bp", "attention_bp"),
    ("blueprint_files.on_chain_bp", "on_chain_bp"),
    ("blueprint_files.ix3_bp", "ix3_bp"),
]


def _import_blueprint_module(module_path: str):
    """Try importing module_path, falling back to musicchaini3.module_path."""
    def _resolve_from_filesystem(target: str):
        parts = target.split(".")
        rel_parts = Path(*parts) if parts else None
        candidates = []
        if rel_parts:
            candidates.append(rel_parts)
        if target.startswith("musicchaini3.") and len(parts) > 1:
            candidates.append(Path(*parts[1:]))
        elif not target.startswith("musicchaini3.") and rel_parts:
            candidates.append(Path("musicchaini3").joinpath(*parts))

        seen = set()
        for base in (MODULE_DIR, PROJECT_ROOT):
            for rel in candidates:
                candidate = (base / rel).with_suffix(".py")
                if candidate in seen or not candidate.exists():
                    continue
                seen.add(candidate)
                spec = importlib.util.spec_from_file_location(target, candidate)
                if not spec or not spec.loader:
                    continue
                module = importlib.util.module_from_spec(spec)
                sys.modules[target] = module
                spec.loader.exec_module(module)
                return module
        return None

    try:
        return import_module(module_path)
    except ModuleNotFoundError as exc:
        missing = getattr(exc, "name", "") or ""
        if missing and missing not in {module_path, module_path.split(".")[0]}:
            raise

        if not module_path.startswith("musicchaini3."):
            try:
                return import_module(f"musicchaini3.{module_path}")
            except ModuleNotFoundError as inner_exc:
                inner_missing = getattr(inner_exc, "name", "") or ""
                if inner_missing and inner_missing not in {
                    module_path,
                    f"musicchaini3.{module_path}",
                    "musicchaini3",
                }:
                    raise

        loaded = _resolve_from_filesystem(module_path)
        if loaded:
            return loaded
        raise


def _register_known_blueprints(app: Flask) -> None:
    """Register individual blueprints, skipping any that fail to import."""
    for module_path, attr_name in _BLUEPRINT_MODULES:
        try:
            module = _import_blueprint_module(module_path)
            blueprint = getattr(module, attr_name, None)
        except Exception as exc:
            print(f"⚠️  Skipping blueprint {module_path}: {exc}")
            continue

        if isinstance(blueprint, Blueprint):
            app.register_blueprint(blueprint)
        else:
            print(
                f"⚠️  Module {module_path} does not expose a Blueprint named '{attr_name}'"
            )


def _import_local_blueprint_package():
    """Load the project's `blueprint_files` package directly from disk."""
    blueprint_pkg = PROJECT_ROOT / "blueprint_files" / "__init__.py"
    if not blueprint_pkg.exists():
        raise FileNotFoundError(f"{blueprint_pkg} not found")
    spec = importlib.util.spec_from_file_location(
        "blueprint_files",
        blueprint_pkg,
        submodule_search_locations=[str(blueprint_pkg.parent)],
    )
    if not spec or not spec.loader:
        raise ImportError("Could not create import spec for blueprint_files")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _ensure_critical_blueprint(app: Flask, blueprint_name: str, module_path: str, attr_name: str) -> None:
    """Guarantee that essential blueprints (ix3, on_chain, me3r) are registered."""
    if blueprint_name in app.blueprints:
        return
    try:
        module = _import_blueprint_module(module_path)
        blueprint = getattr(module, attr_name, None)
    except Exception as exc:
        print(f"⚠️  Critical blueprint {module_path} unavailable: {exc}")
        return

    if isinstance(blueprint, Blueprint):
        app.register_blueprint(blueprint)
    else:
        print(f"⚠️  Critical module {module_path} lacks blueprint '{attr_name}'")


def create_app():
    """Create and configure the MusicChain-iThree Flask app."""
    app = Flask(__name__)
    database_uri = (
        os.environ.get("SQLALCHEMY_DATABASE_URI")
        or os.environ.get("DATABASE_URL")
        or DEFAULT_MYSQL_URI
    )
    if not database_uri:
        raise RuntimeError(
            "DATABASE_URL or DEFAULT_MYSQL_URI must be set. "
            "Refusing to start without an explicit database URI."
        )

    # --- Base configuration ---
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "super-secret-key"),
        SQLALCHEMY_DATABASE_URI=database_uri,
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SESSION_TYPE=os.environ.get("SESSION_TYPE", "filesystem"),
        SESSION_PERMANENT=False,
        SESSION_USE_SIGNER=True,
        SESSION_FILE_DIR=os.path.join(os.getcwd(), "flask_session"),
        CACHE_TYPE="SimpleCache",
        CACHE_DEFAULT_TIMEOUT=300,
    )

    # --- Ensure session dir exists ---
    session_dir = app.config["SESSION_FILE_DIR"]
    os.makedirs(session_dir, exist_ok=True)

    # --- Safety fallback for SESSION_TYPE ---
    session_type = str(app.config.get("SESSION_TYPE", "")).lower()
    if session_type in ("null", "none", ""):
        print("⚠️  Invalid SESSION_TYPE detected — defaulting to 'filesystem'")
        app.config["SESSION_TYPE"] = "filesystem"

    # --- Initialize extensions ---
    db.init_app(app)
    bcrypt.init_app(app)
    login_manager.init_app(app)
    from blockchain_models import User
    from musicchain.security.session_security import install_session_security

    install_session_security(app, login_manager, db.session, User)
    mail.init_app(app)
    cors.init_app(app)
    migrate.init_app(app, db)
    session.init_app(app)
    cache.init_app(app)
    talisman.init_app(app)

    # --- Register routes safely ---
    try:
        main_module = _import_local_blueprint_package()
        main_bp = getattr(main_module, "bp", None)
        if not isinstance(main_bp, Blueprint):
            raise AttributeError("blueprint_files.bp is missing or not a Blueprint")
        app.register_blueprint(main_bp)
    except Exception as e:
        print(f"⚠️  Could not import aggregated routes: {e}")
        _register_known_blueprints(app)
    finally:
        _ensure_critical_blueprint(app, "me3r", "blueprint_files.me3r_bp", "me3r_bp")
        _ensure_critical_blueprint(app, "ix3_bp", "blueprint_files.ix3_bp", "ix3_bp")
        _ensure_critical_blueprint(app, "on_chain_bp", "blueprint_files.on_chain_bp", "on_chain_bp")

    # --- Development mode auto DB create ---
    if os.environ.get("FLASK_ENV") == "development":
        with app.app_context():
            try:
                db.create_all()
                print("🧱 Database tables checked/created automatically (dev mode).")
            except Exception as e:
                print(f"⚠️  DB init skipped: {e}")

    # --- Diagnostics ---
    print("✅ Flask app initialized.")
    print(f"   → SESSION_TYPE: {app.config['SESSION_TYPE']}")
    print(f"   → Session dir: {session_dir}")
    print("   → Database configured from environment")
    print(f"   → Loaded from: {__file__}")

    return app


# --- App instance for WSGI/CLI ---
app = create_app()
