from enum import Enum
from typing import Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel

class JobStatus(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"

class IndexingJob(BaseModel):
    status: JobStatus = JobStatus.IDLE
    message: str = "Ready"
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    details: Dict[str, Any] = {}

class JobManager:
    _instance = None
    _job_state: IndexingJob = IndexingJob()

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(JobManager, cls).__new__(cls)
        return cls._instance

    def start_job(self):
        self._job_state = IndexingJob(
            status=JobStatus.RUNNING, 
            message="Starting indexing job...",
            start_time=datetime.now()
        )

    def update_progress(self, message: str, details: Dict[str, Any] = None):
        self._job_state.message = message
        if details:
            self._job_state.details.update(details)

    def complete_job(self, details: Dict[str, Any] = None):
        self._job_state.status = JobStatus.COMPLETED
        self._job_state.message = "Indexing completed successfully"
        self._job_state.end_time = datetime.now()
        if details:
            self._job_state.details.update(details)

    def fail_job(self, error: str):
        self._job_state.status = JobStatus.FAILED
        self._job_state.message = f"Failed: {error}"
        self._job_state.end_time = datetime.now()

    def get_status(self) -> IndexingJob:
        return self._job_state

job_manager = JobManager()
