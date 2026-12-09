import time
import random

from collections.abc import Callable

from groq import (
    RateLimitError,
    APITimeoutError,
    APIConnectionError,
    APIStatusError,
)


def is_transient_error(error: Exception) -> bool:

    if isinstance(
        error,
        (
            RateLimitError,
            APITimeoutError,
            APIConnectionError,
        ),
    ):
        return True

    if isinstance(error, APIStatusError):
        return error.status_code in {
            408, 429, 500, 502, 503, 504
        }

    return False


def execute_with_retry(
    operation: Callable,
    max_attempts: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 10.0,
):

    if max_attempts < 1:
        raise ValueError("Invalid retry attempt count.")

    if base_delay < 0 or max_delay < 0:
        raise ValueError("Invalid retry delay.")

    for attempt in range(1, max_attempts + 1):

        try:
            return operation()

        except Exception as error:

            if (
                attempt == max_attempts
                or not is_transient_error(error)
            ):
                raise

            delay = min(
                base_delay * (2 ** (attempt - 1))
                + random.uniform(0, 0.25),
                max_delay,
            )

            time.sleep(delay)
