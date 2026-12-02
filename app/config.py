"""Environment-driven configuration. Never hardcode secrets or credentials here —
every sensitive value is read from the environment (see .env.example).
"""
import os


def _bool_env(name: str, default: bool) -> bool:
    val = os.environ.get(name)
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on")


class BaseConfig:
    SECRET_KEY = os.environ.get("SECRET_KEY", "")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", "postgresql+psycopg2://mediavault:mediavault@localhost:5432/mediavault"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")

    STORAGE_BACKEND = os.environ.get("STORAGE_BACKEND", "local")  # "local" | "minio"
    LOCAL_STORAGE_ROOT = os.environ.get("LOCAL_STORAGE_ROOT", "./storage_data")
    LOCAL_STORAGE_BASE_URL = os.environ.get("LOCAL_STORAGE_BASE_URL", "http://localhost:5000/files")

    MINIO_ENDPOINT = os.environ.get("MINIO_ENDPOINT", "localhost:9000")
    MINIO_ACCESS_KEY = os.environ.get("MINIO_ACCESS_KEY", "")
    MINIO_SECRET_KEY = os.environ.get("MINIO_SECRET_KEY", "")
    MINIO_BUCKET = os.environ.get("MINIO_BUCKET", "mediavault")
    MINIO_SECURE = _bool_env("MINIO_SECURE", True)

    MAX_UPLOAD_SIZE_BYTES = int(os.environ.get("MAX_UPLOAD_SIZE_BYTES", 100 * 1024 * 1024))
    DEFAULT_ORG_STORAGE_LIMIT_BYTES = int(
        os.environ.get("DEFAULT_ORG_STORAGE_LIMIT_BYTES", 10 * 1024 * 1024 * 1024)
    )
    SHARE_LINK_DEFAULT_TTL_HOURS = int(os.environ.get("SHARE_LINK_DEFAULT_TTL_HOURS", 168))

    RATELIMIT_DEFAULT = os.environ.get("RATELIMIT_DEFAULT", "200 per minute")
    RATELIMIT_STORAGE_URI = os.environ.get("RATELIMIT_STORAGE_URI", REDIS_URL)

    JSON_SORT_KEYS = False

    def get(self, key, default=None):
        return getattr(self, key, default)

    def __getitem__(self, key):
        return getattr(self, key)


class DevelopmentConfig(BaseConfig):
    DEBUG = True


class TestingConfig(BaseConfig):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "TEST_DATABASE_URL", "postgresql+psycopg2://mediavault:mediavault@localhost:5432/mediavault_test"
    )
    STORAGE_BACKEND = "local"
    LOCAL_STORAGE_ROOT = os.environ.get("TEST_STORAGE_ROOT", "./.test_storage")


class ProductionConfig(BaseConfig):
    DEBUG = False


CONFIG_BY_NAME = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}


def get_config(env_name: str | None = None):
    env_name = env_name or os.environ.get("FLASK_ENV", "development")
    return CONFIG_BY_NAME.get(env_name, DevelopmentConfig)
