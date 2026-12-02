"""Requires Flask-SQLAlchemy/SQLAlchemy/psycopg2 + PostgreSQL + Redis/RQ — see
conftest.py. Also exercises app/jobs/queue.py's DB-level dedup guard.
"""
import io

import pytest

from app.jobs.queue import DuplicateJobError, enqueue_job, mark_failed, mark_finished, mark_started
from app.models.job import ProcessingJob
from tests.integration.conftest import auth_headers


def test_upload_enqueues_a_thumbnail_job(client, app, editor_user):
    headers = auth_headers(app, editor_user)
    client.post(
        "/api/v1/assets", data={"file": (io.BytesIO(b"image bytes"), "a.jpg")},
        content_type="multipart/form-data", headers=headers,
    )
    resp = client.get("/api/v1/jobs", headers=headers)
    jobs = resp.get_json()
    assert any(j["job_type"] == "thumbnail" for j in jobs)


def test_duplicate_enqueue_is_rejected(app, editor_user):
    pytest.importorskip("rq")
    import fakeredis
    from rq import Queue

    queue = Queue(connection=fakeredis.FakeStrictRedis(), is_async=False)

    def noop(job_id, config):
        pass

    import uuid
    asset_id = uuid.uuid4()
    enqueue_job(queue, "thumbnail", editor_user.organization_id, asset_id, noop, {})
    with pytest.raises(DuplicateJobError):
        enqueue_job(queue, "thumbnail", editor_user.organization_id, asset_id, noop, {})


def test_job_lifecycle_transitions(app):
    import uuid
    job = ProcessingJob(
        organization_id=uuid.uuid4(), asset_id=uuid.uuid4(), job_type="thumbnail",
        dedup_key=f"thumbnail:{uuid.uuid4()}", max_attempts=2,
    )
    from app.extensions import db
    db.session.add(job)
    db.session.commit()

    mark_started(job)
    assert job.status == "started"
    assert job.attempts == 1

    will_retry = mark_failed(job, "boom")
    assert will_retry is True
    assert job.status == "retrying"

    mark_started(job)
    will_retry_again = mark_failed(job, "boom again")
    assert will_retry_again is False
    assert job.status == "failed"


def test_job_marks_finished_with_result(app):
    import uuid
    job = ProcessingJob(
        organization_id=uuid.uuid4(), asset_id=uuid.uuid4(), job_type="metadata",
        dedup_key=f"metadata:{uuid.uuid4()}",
    )
    from app.extensions import db
    db.session.add(job)
    db.session.commit()

    mark_started(job)
    mark_finished(job, {"width": 100, "height": 100})
    assert job.status == "finished"
    assert job.result == {"width": 100, "height": 100}
    assert job.finished_at is not None
