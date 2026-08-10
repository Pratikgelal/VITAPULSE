"""config.py — Dev/Prod/Test configurations"""
import os
from datetime import timedelta
from dotenv import load_dotenv

# Load environment variables from .env file (if exists)
load_dotenv()


class Config:
    # Use SECRET_KEY from .env; if not set, use a fixed default (but you should set it!)
    SECRET_KEY = os.environ.get(
        'SECRET_KEY', 'vitapulse-secret-2026-change-in-prod-fixed')
    PERMANENT_SESSION_LIFETIME = timedelta(days=7)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    DATABASE_URL = os.environ.get('DATABASE_URL')
    UPLOAD_FOLDER = os.path.join(os.path.dirname(
        __file__), 'app', 'static', 'uploads')
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024
    APP_NAME = 'VitaPulse'

    # Google OAuth
    GOOGLE_CLIENT_ID = os.environ.get('GOOGLE_CLIENT_ID', '')
    GOOGLE_CLIENT_SECRET = os.environ.get('GOOGLE_CLIENT_SECRET', '')
    GOOGLE_REDIRECT_URI = os.environ.get(
        'GOOGLE_REDIRECT_URI', 'http://localhost:5000/auth/google/callback')

    # Groq API (AI Health Assistant)
    GROQ_API_KEY = os.environ.get('GROQ_API_KEY', '')

    # ── SMTP / Email (forgot-password OTP, contact form + support alerts) ──
    MAIL_SERVER = os.environ.get('MAIL_SERVER', 'smtp.gmail.com')
    MAIL_PORT = int(os.environ.get('MAIL_PORT', 587))
    MAIL_USE_TLS = os.environ.get(
        'MAIL_USE_TLS', 'True').lower() in ('1', 'true', 'yes')
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME', '')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD', '')
    MAIL_DEFAULT_SENDER = os.environ.get(
        'MAIL_DEFAULT_SENDER', '') or os.environ.get('MAIL_USERNAME', '')
    ADMIN_EMAIL = os.environ.get(
        'ADMIN_EMAIL', '') or os.environ.get('MAIL_USERNAME', '')

    # OTP settings (forgot password)
    OTP_LENGTH = 6
    OTP_EXPIRY_SECONDS = 120          # 2 minutes
    OTP_MAX_ATTEMPTS = 5

    DEBUG = False


class DevelopmentConfig(Config):
    DEBUG = True
    SESSION_COOKIE_SECURE = False


class ProductionConfig(Config):
    DEBUG = False
    SESSION_COOKIE_SECURE = True


class TestingConfig(Config):
    TESTING = True
    DB_NAME = 'vitapulse_test'


_map = {
    'development': DevelopmentConfig,
    'production':  ProductionConfig,
    'testing':     TestingConfig,
    'default':     DevelopmentConfig,
}


def get_config(env: str = None):
    env = env or os.environ.get('FLASK_ENV', 'default')
    return _map.get(env, DevelopmentConfig)
