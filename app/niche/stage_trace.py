"""Observe stage boundaries without AI, polling or additional media processing.

Completion means the stage returned, not that every claim is independently true.
The trace is diagnostic, not a resumable checkpoint or publication approval.
"""
import logging
from time import monotonic

logger = logging.getLogger(__name__)


class StageTrace:
    def __init__(self, clock=monotonic):
        self.clock = clock
        self.events = []
        self._started = None

    def begin(self, stage):
        if self._started is not None:
            raise RuntimeError("Previous stage not closed")
        event = {"stage": stage, "status": "running"}
        self.events.append(event)
        self._started = self.clock()
        logger.info('Stage started: %s', stage)

    def finish(self, status="completed", *, evidence=None):
        if self._started is None:
            raise RuntimeError("No active stage")
        if status not in ("completed", "failed", "rejected"):
            raise ValueError("Unsupported stage status")
        event = self.events[-1]
        event.update(status=status, elapsed_s=round(max(0, self.clock()-self._started), 3))
        if evidence is not None:
            event["evidence"] = evidence
        self._started = None
        logger.info('Stage ended: %s status=%s elapsed_s=%s', event['stage'], status, event['elapsed_s'])

    def advance(self, stage, *, evidence=None):
        if self._started is not None:
            self.finish(evidence=evidence)
        self.begin(stage)

    def fail_if_running(self):
        if self._started is not None:
            self.finish("failed")
