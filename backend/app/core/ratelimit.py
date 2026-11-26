"""Tiny in-memory per-user limiter (single process). Use a shared store (Redis) if you scale out."""
import time
from collections import defaultdict, deque
from fastapi import Depends, HTTPException
from .auth import User, current_user

_hits = defaultdict(deque)


def limit(name: str, per_minute: int):
    def dep(user: User = Depends(current_user)):
        q, now = _hits[(name, user.id)], time.time()
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= per_minute:
            raise HTTPException(429, "Too many requests. Please slow down.")
        q.append(now)
    return dep
