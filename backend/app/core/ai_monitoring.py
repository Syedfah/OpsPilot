import os
import time
import logging

from langchain_core.callbacks import BaseCallbackHandler
from langsmith import Client, tracing_context

from app.workflows.monitoring import log_event


logger = logging.getLogger(__name__)

ALLOWED_OPERATIONS = {
    "invoice_extraction",
    "policy_answer",
}

ALLOWED_METRICS = {
    "duration_seconds",
    "input_tokens",
    "output_tokens",
    "total_tokens",
    "token_usage_available",
    "status",
}


class TokenUsageCollector(BaseCallbackHandler):

    def __init__(self):

        self.input_tokens = 0
        self.output_tokens = 0
        self.total_tokens = 0
        self.available = False

    def on_llm_end(self, response, **kwargs):

        try:

            found = False

            for group in response.generations:

                for generation in group:

                    message = getattr(
                        generation,
                        "message",
                        None,
                    )

                    usage = getattr(
                        message,
                        "usage_metadata",
                        None,
                    )

                    if usage:

                        self.input_tokens += int(
                            usage.get("input_tokens", 0)
                        )

                        self.output_tokens += int(
                            usage.get("output_tokens", 0)
                        )

                        self.total_tokens += int(
                            usage.get("total_tokens", 0)
                        )

                        found = True

            if not found:

                usage = (
                    response.llm_output or {}
                ).get("token_usage")

                if usage:

                    self.input_tokens += int(
                        usage.get("prompt_tokens", 0)
                    )

                    self.output_tokens += int(
                        usage.get("completion_tokens", 0)
                    )

                    self.total_tokens += int(
                        usage.get("total_tokens", 0)
                    )

                    found = True

            self.available = self.available or found

        except Exception:

            logger.warning(
                "Unable to collect LLM token metadata."
            )

    def metrics(self):

        return {
            "input_tokens": (
                self.input_tokens if self.available else None
            ),
            "output_tokens": (
                self.output_tokens if self.available else None
            ),
            "total_tokens": (
                self.total_tokens if self.available else None
            ),
            "token_usage_available": self.available,
        }


def publish_safe_metrics(operation, metrics):

    if os.getenv(
        "OPSPILOT_LANGSMITH_ENABLED", "false"
    ).lower() != "true":

        return False

    if operation not in ALLOWED_OPERATIONS:
        return False

    api_key = os.getenv("LANGSMITH_API_KEY")

    if not api_key:
        return False

    safe_metrics = {}

    for key in ALLOWED_METRICS:

        value = metrics.get(key)

        if key == "status":

            if value in ("success", "failed"):
                safe_metrics[key] = value

        elif value is None or isinstance(
            value, (int, float, bool)
        ):

            safe_metrics[key] = value

    try:

        client = Client(
            api_key=api_key,
            auto_batch_tracing=False,
        )

        client.create_run(
            name=operation,
            run_type="chain",
            inputs={"operation": operation},
            outputs=safe_metrics,
            project_name=os.getenv(
                "LANGSMITH_PROJECT",
                "opspilot-observability",
            ),
            end_time=__import__(
                "datetime"
            ).datetime.now(
                __import__("datetime").timezone.utc
            ),
        )

        return True

    except Exception as exc:

        logger.warning(
            "LangSmith reporting unavailable: %s",
            type(exc).__name__,
        )

        return False


def invoke_monitored(chain, payload, operation):

    if operation not in ALLOWED_OPERATIONS:

        raise ValueError(
            "Unsupported monitoring operation."
        )

    collector = TokenUsageCollector()

    started = time.perf_counter()
    status = "failed"

    try:

        # Do not automatically transmit raw AI inputs
        # or outputs through LangSmith tracing.
        with tracing_context(enabled=False):

            result = chain.invoke(
                payload,
                config={
                    "callbacks": [collector],
                },
            )

        status = "success"

        return result

    finally:

        metrics = {
            "status": status,
            "duration_seconds": round(
                time.perf_counter() - started, 4
            ),
            **collector.metrics(),
        }

        try:

            log_event(
                "llm_invocation",
                operation=operation,
                **metrics,
            )

            publish_safe_metrics(
                operation,
                metrics,
            )

        except Exception:

            logger.warning(
                "AI monitoring reporting failed."
            )
