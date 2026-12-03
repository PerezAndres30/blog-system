import time
from collections import defaultdict, deque


class SlidingWindow:
    """Límite por clave (IP) en memoria. Con varias réplicas cada una cuenta por separado."""

    def __init__(self):
        self.hits: dict[str, deque] = defaultdict(deque)

    def hit(self, key: str, limit: int, window: int = 60) -> int:
        """Devuelve 0 si se permite, o los segundos que faltan para reintentar."""
        now = time.monotonic()
        q = self.hits[key]
        while q and now - q[0] > window:
            q.popleft()
        if len(q) >= limit:
            return max(1, int(window - (now - q[0])))
        q.append(now)
        return 0

    def reset(self):
        self.hits.clear()


track_limiter = SlidingWindow()
traffic_limiter = SlidingWindow()
