from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.utils import api_error
from app.db.session import get_db
from app.models import Job
from app.schemas.api import JobOut


router = APIRouter()


@router.get("/jobs/{job_id}", response_model=JobOut)
def get_job(job_id: str, db: Session = Depends(get_db)) -> Job:
    job = db.get(Job, job_id)
    if not job:
        raise api_error(404, "job_not_found", "Job not found.")
    return job
