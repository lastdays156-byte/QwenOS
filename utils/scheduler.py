"""
QwenOS Background Scheduler Daemon
Handles scheduled tasks, job persistence, and execution.
"""

import time
import logging
import json
from typing import Dict, List, Optional, Callable
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
import threading

logger = logging.getLogger(__name__)

@dataclass
class ScheduledJob:
    id: str
    name: str
    scheduled_time: str  # ISO format
    task_type: str
    task_params: Dict
    repeat_interval: Optional[int] = None  # seconds, None for one-time
    created_at: str = ""
    last_run: Optional[str] = None
    status: str = "pending"  # pending, running, completed, failed
    
    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.now().isoformat()

class SchedulerDaemon:
    def __init__(self, lmdb_env):
        self.lmdb_env = lmdb_env
        self.jobs: Dict[str, ScheduledJob] = {}
        self.running = False
        self.thread = None
        self.check_interval = 5  # seconds
        
    def start(self):
        """Start the background scheduler thread."""
        self.running = True
        self.thread = threading.Thread(target=self._run_loop, daemon=True)
        self.thread.start()
        logger.info("Scheduler daemon started")
        
    def stop(self):
        """Stop the scheduler."""
        self.running = False
        if self.thread:
            self.thread.join()
        logger.info("Scheduler daemon stopped")
        
    def _run_loop(self):
        """Main loop: check for due jobs every check_interval seconds."""
        while self.running:
            try:
                self._check_and_execute_jobs()
            except Exception as e:
                logger.error(f"Scheduler error: {e}")
            time.sleep(self.check_interval)
    
    def _check_and_execute_jobs(self):
        """Check all jobs and execute those that are due."""
        now = datetime.now()
        
        for job_id, job in list(self.jobs.items()):
            if job.status == "running":
                continue
                
            scheduled = datetime.fromisoformat(job.scheduled_time)
            
            if scheduled <= now and job.status == "pending":
                self._execute_job(job)
    
    def _execute_job(self, job: ScheduledJob):
        """Execute a single job."""
        logger.info(f"Executing job {job.id}: {job.name}")
        job.status = "running"
        job.last_run = datetime.now().isoformat()
        
        try:
            # TODO: Integrate with Task Executor from core/engine.py
            # For now, just log
            logger.info(f"Job {job.id} task_type={job.task_type} params={job.task_params}")
            
            job.status = "completed"
            
            # Handle repeat
            if job.repeat_interval:
                next_run = datetime.now() + timedelta(seconds=job.repeat_interval)
                job.scheduled_time = next_run.isoformat()
                job.status = "pending"
                logger.info(f"Job {job.id} rescheduled for {job.scheduled_time}")
            else:
                # One-time job: remove after completion
                del self.jobs[job.id]
                
        except Exception as e:
            logger.error(f"Job {job.id} failed: {e}")
            job.status = "failed"
    
    def add_job(self, job: ScheduledJob):
        """Add a new job to the scheduler."""
        self.jobs[job.id] = job
        self._persist_job(job)
        logger.info(f"Job {job.id} added: {job.name} at {job.scheduled_time}")
        
    def remove_job(self, job_id: str):
        """Remove a job."""
        if job_id in self.jobs:
            del self.jobs[job_id]
            self._delete_job(job_id)
            logger.info(f"Job {job_id} removed")
    
    def list_jobs(self) -> List[ScheduledJob]:
        """List all jobs."""
        return list(self.jobs.values())
    
    def _persist_job(self, job: ScheduledJob):
        """Persist job to LMDB."""
        # TODO: Implement LMDB storage
        logger.debug(f"Persisting job {job.id} to LMDB")
        
    def _delete_job(self, job_id: str):
        """Delete job from LMDB."""
        logger.debug(f"Deleting job {job_id} from LMDB")
    
    def load_jobs(self):
        """Load jobs from LMDB on startup."""
        # TODO: Implement LMDB loading
        logger.info("Loading jobs from LMDB (not implemented yet)")

# Example Usage
if __name__ == "__main__":
    # Mock LMDB env
    lmdb_env = None
    
    scheduler = SchedulerDaemon(lmdb_env)
    scheduler.start()
    
    # Add a test job (runs in 10 seconds)
    job = ScheduledJob(
        id="test-1",
        name="Test Job",
        scheduled_time=(datetime.now() + timedelta(seconds=10)).isoformat(),
        task_type="echo",
        task_params={"message": "Hello from scheduler"}
    )
    scheduler.add_job(job)
    
    # Keep running for demo
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        scheduler.stop()
