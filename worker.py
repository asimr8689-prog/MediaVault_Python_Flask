"""RQ worker entry point: `python worker.py`.

Runs inside the Flask application context so job tasks can use the
SQLAlchemy session and current_app.config exactly as request handlers do.
"""
import redis
from rq import Connection, Queue, Worker

from app import create_app

app = create_app()

if __name__ == "__main__":
    redis_conn = redis.Redis.from_url(app.config["REDIS_URL"])
    with app.app_context():
        with Connection(redis_conn):
            worker = Worker([Queue("mediavault")])
            worker.work()
