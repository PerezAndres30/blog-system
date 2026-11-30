from datetime import datetime, timezone
from typing import Annotated

from pydantic import PlainSerializer


def _iso_utc(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


UtcDatetime = Annotated[datetime, PlainSerializer(_iso_utc, return_type=str)]
SLUG_PATTERN = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"
