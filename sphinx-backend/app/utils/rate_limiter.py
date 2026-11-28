"""
RateLimiter — Thread-safe in-memory sliding-window request throttling.

Provides IP and account-level rate limiting for authentication, password recovery,
and patient registration endpoints. Does not require external caching infrastructure
for development deployments.
"""
import time
import threading
from collections import defaultdict
from typing import Tuple


class RateLimiter:
    def __init__(self):
        self._lock = threading.Lock()
        # key -> list of float timestamps
        self._history = defaultdict(list)

    def is_allowed(self, key: str, max_requests: int, window_seconds: int) -> Tuple[bool, int]:
        """
        Evaluates whether request from key is allowed under max_requests per window_seconds.
        Returns (is_allowed: bool, retry_after_seconds: int).
        """
        now = time.time()
        cutoff = now - window_seconds

        with self._lock:
            # Filter timestamps outside rolling window
            valid_timestamps = [t for t in self._history[key] if t > cutoff]
            self._history[key] = valid_timestamps

            if len(valid_timestamps) >= max_requests:
                earliest = valid_timestamps[0]
                retry_after = max(1, int(earliest + window_seconds - now))
                return False, retry_after

            self._history[key].append(now)
            return True, 0

    def reset(self, key: str = None):
        """Resets rate limit records for a given key or all keys (useful in tests)."""
        with self._lock:
            if key:
                self._history.pop(key, None)
            else:
                self._history.clear()


# Shared singletons for specific throttling domains
login_ip_limiter = RateLimiter()          # e.g., 20 attempts per minute per IP
forgot_pw_ip_limiter = RateLimiter()      # e.g., 5 attempts per 10 minutes per IP
register_ip_limiter = RateLimiter()       # e.g., 10 registrations per 15 minutes per IP
