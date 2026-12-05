"""Bounded sliding-window rate limiter and trusted-proxy client IP extraction."""
from __future__ import annotations

import ipaddress
import threading
import time
from collections import deque

from fastapi import HTTPException, Request

from app.core.config import get_settings

_LOCK = threading.Lock()
_BUCKETS: dict[str, deque[float]] = {}
_MAX_KEYS = 4096


def _is_trusted_proxy(host: str) -> bool:
    settings = get_settings()
    trusted = settings.trusted_proxies
    if host in trusted:
        return True
    try:
        ip = ipaddress.ip_address(host)
        for entry in trusted:
            if "/" in entry:
                if ip in ipaddress.ip_network(entry, strict=False):
                    return True
    except ValueError:
        pass
    return False


def extract_client_ip(request: Request) -> str:
    """Return the client IP, honoring X-Forwarded-For only from explicitly trusted proxies.

    Takes the rightmost untrusted hop in X-Forwarded-For so attackers cannot spoof
    arbitrary left-most headers, while legitimate Next.js / reverse proxies preserve
    individual user IPs instead of collapsing all users onto 127.0.0.1.
    """
    peer = request.client.host if request.client else "unknown"
    forwarded = request.headers.get("x-forwarded-for", "").strip()
    if forwarded and _is_trusted_proxy(peer):
        hops = [hop.strip() for hop in forwarded.split(",") if hop.strip()]
        for hop in reversed(hops):
            if not _is_trusted_proxy(hop):
                return hop
        if hops:
            return hops[0]
    real_ip = request.headers.get("x-real-ip", "").strip()
    if real_ip and _is_trusted_proxy(peer):
        return real_ip
    return peer


def check_rate_limit(bucket: str, key: str, limit: int, window_seconds: int = 60) -> None:
    """Enforce a bounded in-memory sliding-window rate limit."""
    now = time.monotonic()
    cutoff = now - window_seconds
    composite = f"{bucket}:{key}"
    with _LOCK:
        if len(_BUCKETS) >= _MAX_KEYS and composite not in _BUCKETS:
            # Evict stale buckets first, then oldest key
            stale = [k for k, dq in _BUCKETS.items() if not dq or dq[-1] < cutoff]
            for k in stale:
                _BUCKETS.pop(k, None)
            while len(_BUCKETS) >= _MAX_KEYS:
                _BUCKETS.pop(next(iter(_BUCKETS)))
        dq = _BUCKETS.setdefault(composite, deque())
        while dq and dq[0] < cutoff:
            dq.popleft()
        if len(dq) >= limit:
            raise HTTPException(429, "Too many requests; please wait and try again later")
        dq.append(now)


def reset_rate_limits() -> None:
    """Clear rate limiter state (for tests)."""
    with _LOCK:
        _BUCKETS.clear()
