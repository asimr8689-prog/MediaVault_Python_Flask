"""RQ worker task bodies.

Each function here is the entry point RQ calls on the worker process.
They open their own app context (workers run outside the request
cycle) and use the retry-aware job_row bookkeeping from queue.py.
"""
from __future__ import annotations

import tempfile

from app.extensions import db
from app.jobs.queue import mark_failed, mark_finished, mark_started
from app.models.asset import Asset
from app.models.job import ProcessingJob
from app.services import processing_service
from app.services.storage import get_storage_backend


def _get_job_and_asset(job_id: str):
    job_row = ProcessingJob.query.get(job_id)
    if job_row is None:
        raise LookupError(f"ProcessingJob {job_id} not found.")
    asset = Asset.query.get(job_row.asset_id)
    if asset is None:
        raise LookupError(f"Asset {job_row.asset_id} not found.")
    return job_row, asset


def generate_thumbnails_task(job_id: str, app_config: dict):
    """Download the source object, generate small/medium/large JPEG
    thumbnails, upload them back, and record the resulting keys on the
    asset. Retries (via RQ's own retry mechanism, configured at
    enqueue time) are safe: re-running simply overwrites the same
    thumbnail keys.
    """
    job_row, asset = _get_job_and_asset(job_id)
    mark_started(job_row)
    storage = get_storage_backend(app_config)
    try:
        asset.processing_status = "processing"
        db.session.add(asset)
        db.session.commit()

        with tempfile.NamedTemporaryFile(suffix=f".{asset.extension}") as tmp:
            tmp.write(storage.get_object(asset.storage_key))
            tmp.flush()

            if not processing_service.is_processable_image(asset.extension):
                asset.processing_status = "ready"
                db.session.add(asset)
                db.session.commit()
                mark_finished(job_row, {"skipped": "not an image"})
                return

            metadata = processing_service.extract_image_metadata(tmp.name)
            thumbnails = processing_service.generate_all_thumbnails(tmp.name)

            thumbnail_keys = {}
            for size_name, data in thumbnails.items():
                key = f"{asset.storage_key}.thumb.{size_name}.jpg"
                storage.put_object(key, data, content_type="image/jpeg")
                thumbnail_keys[size_name] = key

            asset.width = metadata.width
            asset.height = metadata.height
            asset.metadata_json = {
                "format": metadata.format, "mode": metadata.mode,
                "is_animated": metadata.is_animated, **metadata.extra,
            }
            asset.thumbnail_keys = thumbnail_keys
            asset.processing_status = "ready"
            db.session.add(asset)
            db.session.commit()

        mark_finished(job_row, {"thumbnail_keys": thumbnail_keys})
    except Exception as exc:  # noqa: BLE001 - job runner boundary, must not crash the worker
        asset.processing_status = "failed"
        db.session.add(asset)
        db.session.commit()
        will_retry = mark_failed(job_row, str(exc))
        if not will_retry:
            raise


def extract_document_metadata_task(job_id: str, app_config: dict):
    job_row, asset = _get_job_and_asset(job_id)
    mark_started(job_row)
    storage = get_storage_backend(app_config)
    try:
        with tempfile.NamedTemporaryFile(suffix=f".{asset.extension}") as tmp:
            tmp.write(storage.get_object(asset.storage_key))
            tmp.flush()
            metadata = processing_service.extract_document_metadata(tmp.name, asset.extension)
        asset.metadata_json = {**(asset.metadata_json or {}), **metadata}
        asset.processing_status = "ready"
        db.session.add(asset)
        db.session.commit()
        mark_finished(job_row, metadata)
    except Exception as exc:  # noqa: BLE001
        will_retry = mark_failed(job_row, str(exc))
        if not will_retry:
            raise
