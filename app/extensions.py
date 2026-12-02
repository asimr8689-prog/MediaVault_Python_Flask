"""Shared extension instances, created once and bound to the app in create_app().

NOTE: SQLAlchemy, Flask-Migrate and redis-py are not installed in the
sandbox this project was built in (no network access to PyPI). This
module, and every module that imports from it, has therefore never
been executed — see PROJECT_REPORT.md for exactly what was and was
not verified, and for the alternative real verification performed
(raw SQL applied directly against a live PostgreSQL server, raw Redis
commands against a live Redis server).
"""
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()
migrate = Migrate()

_redis_client = None


def get_redis(config=None):
    global _redis_client
    if _redis_client is None:
        import redis
        _redis_client = redis.Redis.from_url(config["REDIS_URL"], decode_responses=True)
    return _redis_client
