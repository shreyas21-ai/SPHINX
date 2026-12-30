import os
from datetime import timedelta
from dotenv import load_dotenv

basedir = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(basedir, '.env'), override=True)


class Config:
    """Base Configuration Class"""
    SECRET_KEY = os.environ.get('SECRET_KEY', 'default-dev-secret-key-must-change')
    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY', 'default-jwt-secret-key-must-change')
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=2)
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=30)

    # Cryptographic settings
    SPHINX_AES_SECRET_KEY = os.environ.get('SPHINX_AES_SECRET_KEY')
    SPHINX_HMAC_SECRET_KEY = os.environ.get('SPHINX_HMAC_SECRET_KEY')

    # Database
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Bootstrap settings
    BOOTSTRAP_ADMIN_EMAIL = os.environ.get('BOOTSTRAP_ADMIN_EMAIL', 'admin@sphinxhealth.com')
    BOOTSTRAP_ADMIN_PASSWORD = os.environ.get('BOOTSTRAP_ADMIN_PASSWORD', 'AdminSecurePass123!')

    # SMTP / Transactional Email settings
    SMTP_HOST = os.environ.get('SMTP_HOST')
    SMTP_PORT = int(os.environ.get('SMTP_PORT', 587))
    SMTP_USER = os.environ.get('SMTP_USER')
    SMTP_PASSWORD = os.environ.get('SMTP_PASSWORD')
    SMTP_USE_TLS = os.environ.get('SMTP_USE_TLS', 'true').lower() in ('true', '1', 'yes')
    SMTP_USE_SSL = os.environ.get('SMTP_USE_SSL', 'false').lower() in ('true', '1', 'yes')
    MAIL_FROM = os.environ.get('MAIL_FROM', 'noreply@sphinxhealth.com')
    FRONTEND_URL = os.environ.get('FRONTEND_URL', 'http://localhost:3000').rstrip('/')
    CORS_ORIGINS = os.environ.get(
        'CORS_ORIGINS',
        'https://sphinx-two.vercel.app,http://localhost:3000,http://127.0.0.1:3000'
    )
    MAIL_BACKEND = os.environ.get('MAIL_BACKEND')
    EMAIL_DEV_FALLBACK = os.environ.get('EMAIL_DEV_FALLBACK', 'true').lower() in ('true', '1', 'yes')
    SMTP_TIMEOUT = int(os.environ.get('SMTP_TIMEOUT', 25))


def _build_mysql_engine_options(require_ca_env_only: bool = False) -> dict:
    """Builds SQLAlchemy engine options with pool resilience and verified TLS."""
    options: dict = {
        'pool_pre_ping': True,
        'pool_recycle': 280,
    }
    env_ca = os.environ.get('DB_SSL_CA')
    default_ca = '/etc/ssl/certs/ca-certificates.crt'
    ca_path = env_ca or (default_ca if not require_ca_env_only and os.path.exists(default_ca) else None)
    if ca_path:
        options['connect_args'] = {
            'ssl': {
                'ca': ca_path,
                'check_hostname': True,
            }
        }
    return options


class DevelopmentConfig(Config):
    """Development Configuration"""
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL', 'mysql+pymysql://root:root@localhost:3306/sphinx')
    if os.environ.get('DB_SSL_CA'):
        SQLALCHEMY_ENGINE_OPTIONS = _build_mysql_engine_options(require_ca_env_only=True)


class TestingConfig(Config):
    """Testing Configuration"""
    TESTING = True
    DEBUG = True
    _test_db = os.environ.get('TEST_DATABASE_URL', 'mysql+pymysql://root:root@localhost:3306/sphinx_test')
    SQLALCHEMY_DATABASE_URI = _test_db
    # Use deterministic 32-byte test keys for tests if env is not set
    SPHINX_AES_SECRET_KEY = os.environ.get('SPHINX_AES_SECRET_KEY', 'MTIzNDU2Nzg5MDEyMzQ1Njc4OTAxMjM0NTY3ODkwMTI=')
    SPHINX_HMAC_SECRET_KEY = os.environ.get('SPHINX_HMAC_SECRET_KEY', 'MTIzNDU2Nzg5MDEyMzQ1Njc4OTAxMjM0NTY3ODkwMTI=')
    # Set READ COMMITTED for MySQL; omit for SQLite
    if not _test_db.startswith('sqlite'):
        SQLALCHEMY_ENGINE_OPTIONS = {
            'isolation_level': 'READ COMMITTED'
        }
    # In automated test suite, default to local spool unless overridden by test
    SMTP_HOST = None
    MAIL_BACKEND = 'file'


class ProductionConfig(Config):
    """Production Configuration"""
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL')
    SQLALCHEMY_ENGINE_OPTIONS = _build_mysql_engine_options(require_ca_env_only=False)


config_by_name = {
    'development': DevelopmentConfig,
    'testing': TestingConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}
