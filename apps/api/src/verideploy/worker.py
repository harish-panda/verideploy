"""The separate worker process (ADR 0029).

Run with ``python -m verideploy.worker``. It polls for queued evaluation jobs every
``VERIDEPLOY_WORKER_POLL_SECONDS`` and runs the full maintenance cycle (audit sealing,
monitoring collection and a heartbeat) every ``VERIDEPLOY_MONITORING_INTERVAL_SECONDS``.
Pair it with ``VERIDEPLOY_JOB_DISPATCH=worker`` and ``VERIDEPLOY_BACKGROUND_ENABLED=false`` on
the API replicas, so the API only answers requests. Several workers may run at once: job
claims, audit sealing and monitoring leases each let exactly one process do each piece of
work. SIGTERM finishes the current step, then exits.
"""

import logging
import signal
import sys
import time

from verideploy.config import get_settings
from verideploy.maintenance import run_cycle, run_jobs_once
from verideploy.migrations import upgrade_database

logger = logging.getLogger("verideploy.worker")


class Stopper:
    def __init__(self):
        self.stopping = False

    def stop(self, signum, _frame):
        logger.info("Received signal %s; finishing the current step", signum)
        self.stopping = True


def main(max_cycles: int | None = None) -> int:
    settings = get_settings()
    logging.basicConfig(
        level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s %(message)s"
    )
    settings.assert_safe_for_environment()
    upgrade_database()
    # Migrations load alembic.ini's logging, which sets the root logger to WARN; restore ours.
    logging.getLogger("verideploy").setLevel(settings.log_level)
    stopper = Stopper()
    signal.signal(signal.SIGTERM, stopper.stop)
    signal.signal(signal.SIGINT, stopper.stop)
    logger.info(
        "Worker started (poll %ss, cycle %ss)",
        settings.worker_poll_seconds,
        settings.monitoring_interval_seconds,
    )
    next_cycle = 0.0
    cycles = 0
    while not stopper.stopping:
        if time.monotonic() >= next_cycle:
            result = run_cycle("worker", collect=settings.monitoring_enabled)
            logger.info("Maintenance cycle %s", result)
            ran = result["jobs"]
            next_cycle = time.monotonic() + settings.monitoring_interval_seconds
            cycles += 1
            if max_cycles is not None and cycles >= max_cycles:
                break
        else:
            ran = run_jobs_once()
        # Keep draining while there is work; only an empty queue waits for the next poll.
        if ran == 0:
            time.sleep(settings.worker_poll_seconds)
    logger.info("Worker stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
