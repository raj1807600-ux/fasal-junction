import os
from datetime import timedelta

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    """Application configuration supporting SQLite initially and seamless MySQL migration."""

    SECRET_KEY = os.environ.get("SECRET_KEY") or "fasaljunction-2026-dev-secret-change-in-prod"

    # SQLite default; switch DATABASE_URL to e.g.
    # mysql+pymysql://user:pass@localhost:3306/fasal_junction?charset=utf8mb4
    database_url = os.environ.get("DATABASE_URL")
    if database_url:
        if database_url.startswith("postgres://"):
            database_url = database_url.replace("postgres://", "postgresql://", 1)
        SQLALCHEMY_DATABASE_URI = database_url
    else:
        instance_dir = os.path.join(BASE_DIR, "instance")
        os.makedirs(instance_dir, exist_ok=True)
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{os.path.join(instance_dir, 'fasal_junction.db')}"

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
    }

    # Secure session configuration
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = timedelta(days=7)

    # File upload settings
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 MB max image size
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

    # Platform constants
    PLATFORM_NAME = "Fasal Junction"
    SIH_CODE = "SIH26033"
    ENABLE_DEMO_MODE = os.environ.get("ENABLE_DEMO_MODE", "1") == "1"
    DEFAULT_PLATFORM_FEE_PCT = 2.0  # Transparent 2% platform upkeep vs 35-50% middleman markup
