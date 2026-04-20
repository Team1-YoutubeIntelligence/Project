import threading
import time


class CollectionCancelledError(RuntimeError):
    """Raised when a running collection job is cancelled."""


_cancel_event = threading.Event()


def clear_cancel_request() -> None:
    _cancel_event.clear()


def request_cancel() -> None:
    _cancel_event.set()


def is_cancel_requested() -> bool:
    return _cancel_event.is_set()


def raise_if_cancelled() -> None:
    if is_cancel_requested():
        raise CollectionCancelledError("Collection job cancelled by user.")


def sleep_with_cancel(seconds: float, interval: float = 0.5) -> None:
    """Sleep in short intervals so cancellation can interrupt long waits."""
    end_time = time.time() + max(seconds, 0)
    while time.time() < end_time:
        raise_if_cancelled()
        remaining = end_time - time.time()
        time.sleep(min(interval, remaining))