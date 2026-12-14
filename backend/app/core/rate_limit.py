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
                    headers={"Retry-After": str(self.window_seconds)},
                )
            q.append(now)


class LockoutRateLimiter:
    """Tracks failed auth attempts per key (IP and account) with temporary lockout."""

    def __init__(self, max_failures: int = 5, window_seconds: int = 300, lockout_seconds: int = 300):
        self.max_failures = max_failures
        self.window_seconds = window_seconds
        self.lockout_seconds = lockout_seconds
        self._failures: dict[str, deque[float]] = defaultdict(deque)
        self._locked_until: dict[str, float] = {}
        self._lock = Lock()

    def ensure_not_locked(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            until = self._locked_until.get(key)
            if until and until > now:
                remaining = max(1, int(until - now))
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many failed attempts. Please try again later.",
                    headers={"Retry-After": str(remaining)},
                )
            if until and until <= now:
                self._locked_until.pop(key, None)

    def record_failure(self, key: str) -> None:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            q = self._failures[key]
            while q and q[0] < cutoff:
                q.popleft()
            q.append(now)
            if len(q) >= self.max_failures:
                self._locked_until[key] = now + self.lockout_seconds
                q.clear()

    def reset(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)
            self._locked_until.pop(key, None)


upload_rate_limiter = SlidingWindowRateLimiter(max_requests=20, window_seconds=60)
train_rate_limiter = SlidingWindowRateLimiter(max_requests=10, window_seconds=60)
auth_ip_limiter = SlidingWindowRateLimiter(max_requests=30, window_seconds=60)
auth_lockout = LockoutRateLimiter(max_failures=5, window_seconds=300, lockout_seconds=300)


def get_client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def rate_limit_upload(request: Request) -> None:
    upload_rate_limiter.check(f"upload:{get_client_ip(request)}")


def rate_limit_train(request: Request) -> None:
    train_rate_limiter.check(f"train:{get_client_ip(request)}")


def rate_limit_auth_ip(request: Request) -> None:
    auth_ip_limiter.check(f"auth_ip:{get_client_ip(request)}")
