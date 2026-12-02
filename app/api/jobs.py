from flask import Blueprint, g, jsonify, request

from app.api.auth_decorators import login_required
from app.models.job import ProcessingJob

jobs_bp = Blueprint("jobs", __name__, url_prefix="/api/v1/jobs")


def _serialize(job: ProcessingJob) -> dict:
    return {
        "id": str(job.id),
        "asset_id": str(job.asset_id) if job.asset_id else None,
        "job_type": job.job_type,
        "status": job.status,
        "attempts": job.attempts,
        "max_attempts": job.max_attempts,
        "error_message": job.error_message,
        "started_at": job.started_at.isoformat() if job.started_at else None,
        "finished_at": job.finished_at.isoformat() if job.finished_at else None,
        "created_at": job.created_at.isoformat(),
    }


@jobs_bp.get("")
@login_required
def list_jobs():
    query = ProcessingJob.query.filter_by(organization_id=g.current_user.organization_id)
    status = request.args.get("status")
    if status:
        query = query.filter_by(status=status)
    jobs = query.order_by(ProcessingJob.created_at.desc()).limit(200).all()
    return jsonify([_serialize(j) for j in jobs])


@jobs_bp.get("/<uuid:job_id>")
@login_required
def get_job(job_id):
    job = ProcessingJob.query.get(job_id)
    if job is None or str(job.organization_id) != str(g.current_user.organization_id):
        from app.services.asset_service import AssetNotFoundError
        raise AssetNotFoundError(str(job_id))
    return jsonify(_serialize(job))
