"""Flask application factory.

Deliberately imports nothing beyond Flask and app.config at module
level: importing the `app` package (e.g. `from app.utils.validators
import ...` in a unit test) must never require SQLAlchemy, Redis, or
any other optional dependency to be installed. Everything that does
need those packages is imported lazily inside create_app()/_init_extensions().
"""
from __future__ import annotations

import logging

from flask import Flask, jsonify, request

from app.config import get_config


def create_app(env_name: str | None = None) -> Flask:
    app = Flask(__name__)
    config_cls = get_config(env_name)
    app.config.from_object(config_cls)

    _configure_logging(app)
    _init_extensions(app)
    _register_blueprints(app)
    _register_middleware(app)

    from app.api.errors import register_error_handlers
    register_error_handlers(app)

    @app.get("/health")
    def health():
        return jsonify({"status": "ok"})

    return app


def _configure_logging(app: Flask) -> None:
    logging.basicConfig(
        level=logging.INFO,
        format='{"timestamp":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s","message":"%(message)s"}',
    )


def _init_extensions(app: Flask) -> None:
    from app.extensions import db, migrate
    db.init_app(app)
    migrate.init_app(app, db)

    try:
        import redis
        from rq import Queue
        redis_conn = redis.Redis.from_url(app.config["REDIS_URL"])
        app.extensions["rq_queue"] = Queue("mediavault", connection=redis_conn)
    except ImportError:
        app.logger.warning(
            "redis/rq not installed; background job enqueueing is unavailable "
            "in this environment. See PROJECT_REPORT.md."
        )
        app.extensions["rq_queue"] = None

    try:
        from flask_limiter import Limiter
        from flask_limiter.util import get_remote_address
        limiter = Limiter(
            get_remote_address, app=app,
            default_limits=[app.config["RATELIMIT_DEFAULT"]],
            storage_uri=app.config["RATELIMIT_STORAGE_URI"],
        )
        app.extensions["limiter"] = limiter
    except ImportError:
        app.logger.warning("flask-limiter not installed; rate limiting is disabled.")


def _register_blueprints(app: Flask) -> None:
    from app.api import ALL_BLUEPRINTS
    for blueprint in ALL_BLUEPRINTS:
        app.register_blueprint(blueprint)


def _register_middleware(app: Flask) -> None:
    @app.before_request
    def reject_oversized_request():
        max_bytes = app.config.get("MAX_UPLOAD_SIZE_BYTES")
        if max_bytes and request.content_length and request.content_length > max_bytes:
            from app.utils.validators import ValidationError
            raise ValidationError("Request body exceeds the maximum permitted size.")

    @app.after_request
    def set_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        # Internal storage paths/credentials are never reflected in any
        # response header or body; see services/storage for the boundary.
        return response
