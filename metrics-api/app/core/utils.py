from datetime import datetime, timezone

from starlette.requests import Request


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime | None) -> str | None:
    """datetime -> '2026-11-02T20:00:00Z' (siempre UTC)."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def client_ip(request: Request) -> str:
    """IP del cliente. Detrás de un proxy (Caddy) viene en X-Forwarded-For."""
    fwd = request.headers.get("x-forwarded-for")
    return fwd.split(",")[-1].strip() if fwd else (request.client.host if request.client else "unknown")
