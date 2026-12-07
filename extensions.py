import warnings
from flask_sqlalchemy import SQLAlchemy
from flask_mail import Mail
from flask_wtf import CSRFProtect
from sqlalchemy.orm import (
    joinedload, aliased, selectinload, relationship, Session,
    sessionmaker, validates, mapper
)

try:
    from flask_bcrypt import Bcrypt
except ModuleNotFoundError:
    from werkzeug.security import generate_password_hash, check_password_hash
    try:
        import bcrypt as _native_bcrypt
    except ModuleNotFoundError:
        _native_bcrypt = None

    class Bcrypt:  # type: ignore[override]
        """Lightweight fallback when flask_bcrypt is unavailable."""

        def __init__(self, app=None):
            if app is not None:
                self.init_app(app)
            warnings.warn(
                "flask_bcrypt not installed; using werkzeug.security fallback.",
                RuntimeWarning,
            )

        def init_app(self, app):
            self.app = app

        def generate_password_hash(self, password, rounds=None):
            password = password.encode("utf-8") if isinstance(password, str) else password
            if _native_bcrypt:
                salt = _native_bcrypt.gensalt(rounds or 12)
                return _native_bcrypt.hashpw(password, salt).decode("utf-8")
            return generate_password_hash(password.decode("utf-8"))

        def check_password_hash(self, password_hash, password):
            if not password_hash:
                return False

            password_bytes = password.encode("utf-8") if isinstance(password, str) else password
            hash_str = (
                password_hash.decode("utf-8", "ignore")
                if isinstance(password_hash, (bytes, bytearray))
                else str(password_hash)
            )

            is_bcrypt_hash = hash_str.startswith(("$2a$", "$2b$", "$2y$", "$2x$"))

            if is_bcrypt_hash:
                if _native_bcrypt:
                    try:
                        return _native_bcrypt.checkpw(password_bytes, hash_str.encode("utf-8"))
                    except ValueError:
                        return False
                warnings.warn(
                    "bcrypt hash detected but python-bcrypt is unavailable; password check failed.",
                    RuntimeWarning,
                )
                return False

            try:
                password_text = password_bytes.decode("utf-8")
            except UnicodeDecodeError:
                password_text = password.decode() if isinstance(password, bytes) else password

            try:
                return check_password_hash(hash_str, password_text)
            except ValueError:
                return False

db = SQLAlchemy()
bcrypt = Bcrypt()
mail = Mail()
csrf = CSRFProtect()
