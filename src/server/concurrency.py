from __future__ import annotations

import threading
from collections.abc import Callable, Iterable


class ConcurrencyMiddleware:
    """WSGI middleware that limits the number of concurrent requests.

    Uses a threading.Semaphore to gate access to the wrapped WSGI app.
    When all slots are occupied, additional requests block until a slot
    frees up — they are queued, not rejected.
    """

    def __init__(self, app: Callable, max_workers: int) -> None:
        self.app = app
        self.semaphore = threading.Semaphore(max_workers)

    def __call__(
        self,
        environ: dict,
        start_response: Callable,
    ) -> Iterable[bytes]:
        self.semaphore.acquire()
        try:
            return self.app(environ, start_response)
        finally:
            self.semaphore.release()
