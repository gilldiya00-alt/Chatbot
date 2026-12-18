
import time


MAX_RETRIES = 3

RETRYABLE_STATUS_CODES = {
    408,
    429,
    500,
    502,
    503,
    504,
}

RETRYABLE_ERROR_NAMES = {
    "APIConnectionError",
    "APITimeoutError",
    "RateLimitError",
    "InternalServerError",
    "TimeoutError",
    "ConnectionError",
}


def is_retryable_error(error):
    """Check whether an API error is temporary."""

    error_name = type(error).__name__

    if error_name in RETRYABLE_ERROR_NAMES:
        return True

    status_code = getattr(error, "status_code", None)

    return status_code in RETRYABLE_STATUS_CODES


def retry_call(function, *args, **kwargs):
    """Retry an API request when a temporary error occurs."""

    for attempt in range(MAX_RETRIES):

        try:
            return function(*args, **kwargs)

        except Exception as error:

            if not is_retryable_error(error):
                raise

            if attempt == MAX_RETRIES - 1:
                raise

            wait_time = 2 ** attempt

            print(
                f"Temporary API error: {error}\n"
                f"Retrying in {wait_time} second(s)... "
                f"Attempt {attempt + 2}/{MAX_RETRIES}"
            )

            time.sleep(wait_time)
