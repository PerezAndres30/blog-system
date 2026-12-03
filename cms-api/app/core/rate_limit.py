"""Límite de tráfico por consumidor (ventana deslizante en memoria; cada proceso cuenta por separado)."""
import time
from collections import deque

from fastapi import Request


class SlidingWindow:
    def __init__(self):
        self.hits: dict[str, deque] = {}
        self._last_sweep = 0.0

    def hit(self, key: str, limit: int, window: float) -> int:
        """Devuelve 0 si se permite, o los segundos que faltan para reintentar. limit <= 0 desactiva el límite."""
        if limit <= 0:
            return 0
        now = time.monotonic()
        if now - self._last_sweep > 60:  # descarta consumidores inactivos para no crecer sin fin
            self.hits = {k: q for k, q in self.hits.items() if q and now - q[-1] < 60}
            self._last_sweep = now
        q = self.hits.setdefault(key, deque())
        while q and now - q[0] >= window:
            q.popleft()
        if len(q) >= limit:
            return max(1, int(window - (now - q[0])))
        q.append(now)
        return 0

    def reset(self):
        self.hits.clear()


def client_ip(request: Request) -> str:
    """Detrás de un proxy, la IP real es la ÚLTIMA de X-Forwarded-For (la que añadió el proxy)."""
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"


traffic_limiter = SlidingWindow()
login_limiter = SlidingWindow()
