import time
from collections import defaultdict, deque
from threading import Lock
from fastapi import HTTPException, Request, status


class SlidingWindowRateLimiter:
    def __init__(self, max_requests: int, window_seconds: int):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str) -> None:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            q = self._hits[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= self.max_requests:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Rate limit exceeded ({self.max_requests} requests per {self.window_seconds}s).",
                )
            q.append(now)


upload_rate_limiter = SlidingWindowRateLimiter(max_requests=20, window_seconds=60)
train_rate_limiter = SlidingWindowRateLimiter(max_requests=10, window_seconds=60)


def rate_limit_upload(request: Request) -> None:
    ip = request.client.host if request.client else "unknown"
    upload_rate_limiter.check(f"upload:{ip}")


def rate_limit_train(request: Request) -> None:
    ip = request.client.host if request.client else "unknown"
    train_rate_limiter.check(f"train:{ip}")
