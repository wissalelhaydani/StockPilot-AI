import os
from datetime import timedelta


class BaseConfig:
    SECRET_KEY = os.getenv("SECRET_KEY", "stockpilot-dev-secret-key")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "stockpilot-dev-jwt-secret")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(
        minutes=int(os.getenv("JWT_ACCESS_TOKEN_EXPIRES_MINUTES", "480"))
    )
    JWT_TOKEN_LOCATION = ["headers"]
    JWT_HEADER_NAME = "Authorization"
    JWT_HEADER_TYPE = "Bearer"

    DB_HOST = os.getenv("DB_HOST", "db")
    DB_PORT = os.getenv("DB_PORT", "3306")
    DB_NAME = os.getenv("DB_NAME", "stockpilot_db")
    DB_USER = os.getenv("DB_USER", "stockpilot_app")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "stockpilot_dev_pass")

    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}?charset=utf8mb4",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 280,
        "pool_size": 10,
        "max_overflow": 20,
    }

    API_TITLE = "StockPilot AI API"
    API_VERSION = "v1"
    OPENAPI_VERSION = "3.0.3"
    OPENAPI_URL_PREFIX = "/api"
    OPENAPI_SWAGGER_UI_PATH = "/docs"
    OPENAPI_SWAGGER_UI_URL = "https://cdn.jsdelivr.net/npm/swagger-ui-dist/"

    APP_CURRENCY = os.getenv("APP_CURRENCY", "MAD")
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    ML_ARTIFACT_DIR = os.getenv(
        "ML_ARTIFACT_DIR",
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "ml", "artifacts"),
    )
    ML_DEFAULT_HORIZON_DAYS = int(os.getenv("ML_DEFAULT_HORIZON_DAYS", "14"))
    ML_MIN_HISTORY_DAYS = int(os.getenv("ML_MIN_HISTORY_DAYS", "30"))
    MAX_LOGIN_ATTEMPTS = 5
    LOCKOUT_MINUTES = 15


class DevelopmentConfig(BaseConfig):
    DEBUG = True


class ProductionConfig(BaseConfig):
    DEBUG = False


class TestingConfig(BaseConfig):
    TESTING = True
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = os.getenv("TEST_DATABASE_URL", "sqlite:///:memory:")
    SQLALCHEMY_ENGINE_OPTIONS = {}
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=1)


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}
