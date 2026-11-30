from dataclasses import dataclass


@dataclass(frozen=True)
class DailyViewsData:
    date: str
    views: int


@dataclass(frozen=True)
class PostStatsData:
    post_id: int
    views: int
    unique_sessions: int
    last_view_at: str | None
