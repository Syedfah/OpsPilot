import logging
import json
import time

from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path
from app.workflows.supervisor_state import SupervisorState


BASE_DIR = Path(__file__).resolve().parents[2]
LOG_DIR = BASE_DIR / "logs"

LOG_DIR.mkdir(parents=True, exist_ok=True)

logger = logging.getLogger("opspilot.workflow")
logger.setLevel(logging.INFO)
logger.propagate = False

if not logger.handlers:

    handler = RotatingFileHandler(
        LOG_DIR / "workflow.log",
        maxBytes=5 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )

    handler.setFormatter(
        logging.Formatter("%(message)s")
    )

    logger.addHandler(handler)


def log_event(event: str, **details):

    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event": event,
        **details,
    }

    logger.info(
        json.dumps(payload, ensure_ascii=False)
    )


def monitored_node(name, function):


    def execute(state: SupervisorState) -> dict:

        started = time.perf_counter()

        context = {
            "workflow_id": state.get("workflow_id"),
            "document_id": state.get("document_id"),
            "node": name,
        }

        log_event("node_started", **context)

        try:

            result = function(state)

        except Exception as exc:

            elapsed = round(
                time.perf_counter() - started, 4
            )

            log_event(
                "node_failed",
                **context,
                duration_seconds=elapsed,
                error_type=type(exc).__name__,
            )

            return {
                "status": "failed",
                "errors": [f"{name} execution failed."],
                "node_metrics": [{
                    "node": name,
                    "status": "failed",
                    "duration_seconds": elapsed,
                }],
                "payment_authorized": False,
            }

        elapsed = round(
            time.perf_counter() - started, 4
        )

        status = result.get("status", "completed")

        metric = {
            "node": name,
            "status": status,
            "duration_seconds": elapsed,
        }

        log_event(
            "node_finished",
            **context,
            status=status,
            duration_seconds=elapsed,
        )

        return {
            **result,
            "node_metrics": [metric],
        }

    return execute

