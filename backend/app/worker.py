"""Dedicated worker: python -m app.worker"""
import logging
import time
import uuid
from app.database import SessionLocal, init_db
from app.services.job_service import run_one, heartbeat

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def main() -> None:
    init_db()
    worker_id = str(uuid.uuid4())
    logger.info("MedGuard worker started: %s", worker_id)
    while True:
        try:
            with SessionLocal() as db:
                heartbeat(db, worker_id)
                job = run_one(db, worker_id)
            if job is None:
                time.sleep(2)
        except Exception:
            logger.exception("Worker loop failed; retrying")
            time.sleep(5)


if __name__ == "__main__":
    main()
