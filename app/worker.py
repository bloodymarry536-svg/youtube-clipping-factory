import logging
import time

from .config import settings
from .db import claim_next_job, complete_job, fail_job, init_db, set_job_for_review, wait_for_source
from .pipeline import process_job

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("factory-worker")

def run_forever() -> None:
    init_db()
    log.info("Worker started; polling every %s seconds", settings.worker_poll_seconds)
    while True:
        job = claim_next_job()
        if job is None:
            time.sleep(max(1, settings.worker_poll_seconds))
            continue
        log.info("Processing job %s", job["id"])
        try:
            result = process_job(job)
            if result.get("status") == "awaiting_source":
                wait_for_source(job["id"], result)
                log.info("Job %s is waiting for an authorized source-media file", job["id"])
            elif result.get("status") == "review":
                set_job_for_review(job["id"], result)
                log.info("Job %s is waiting for human review", job["id"])
            else:
                complete_job(job["id"], result)
                log.info("Job %s completed", job["id"])
        except Exception as exc:
            log.exception("Job %s failed", job["id"])
            fail_job(job["id"], str(exc))

if __name__ == "__main__":
    run_forever()
