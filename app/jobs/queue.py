"""Background job enqueueing with duplicate-processing prevention.

Uses RQ (Redis Queue). Deduplication is enforced at the database level
via ProcessingJob.dedup_key (unique constraint) rather than trusting
Redis alone, so a duplicate enqueue attempt — e.g. two requests for the
same asset's thumbnail arriving close together — is caught even if it
races past an in-memory check.
"""
from __future__ import annotations

from datetime import UTC

from app.extensions import db
from app.models.job import ProcessingJob


class DuplicateJobError(Exception):
    pass


def make_dedup_key(job_type: str, asset_id) -> str:
    return f"{job_type}:{asset_id}"


def enqueue_job(rq_queue, job_type: str, organization_id, asset_id, func, *func_args,
                 max_attempts: int = 3) -> ProcessingJob:
    dedup_key = make_dedup_key(job_type, asset_id)
    existing = (
        ProcessingJob.query.filter_by(dedup_key=dedup_key)
        .filter(ProcessingJob.status.in_(["queued", "started"]))
        .first()
    )
    if existing is not None:
        raise DuplicateJobError(
            f"A {job_type} job for asset {asset_id} is already {existing.status}."
        )

    job_row = ProcessingJob(
        organization_id=organization_id,
        asset_id=asset_id,
        job_type=job_type,
        dedup_key=dedup_key,
        status="queued",
        max_attempts=max_attempts,
    )
    db.session.add(job_row)
    db.session.commit()

    rq_job = rq_queue.enqueue(func, str(job_row.id), *func_args, job_timeout=600)
    job_row.rq_job_id = rq_job.id
    db.session.add(job_row)
    db.session.commit()
    return job_row


def mark_started(job_row: ProcessingJob) -> None:
    from datetime import datetime
    job_row.status = "started"
    job_row.attempts += 1
    job_row.started_at = datetime.now(UTC)
    db.session.add(job_row)
    db.session.commit()


def mark_finished(job_row: ProcessingJob, result: dict) -> None:
    from datetime import datetime
    job_row.status = "finished"
    job_row.result = result
    job_row.finished_at = datetime.now(UTC)
    db.session.add(job_row)
    db.session.commit()


def mark_failed(job_row: ProcessingJob, error_message: str) -> bool:
    """Returns True if the job will be retried (attempts < max_attempts)."""
    from datetime import datetime
    job_row.error_message = error_message[:2000]
    if job_row.attempts < job_row.max_attempts:
        job_row.status = "retrying"
        db.session.add(job_row)
        db.session.commit()
        return True
    job_row.status = "failed"
    job_row.finished_at = datetime.now(UTC)
    db.session.add(job_row)
    db.session.commit()
    return False
