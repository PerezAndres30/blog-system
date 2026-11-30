"""Consultas a MongoDB. Aquí vive todo lo que sabe de agregaciones; no hay reglas de negocio."""
from datetime import datetime

from app.core import database


def _stats_pipeline(match: dict) -> list[dict]:
    # Primero se agrupa por (post, sesión) y luego por post: así las sesiones únicas no dependen de un $addToSet gigante.
    return [
        {"$match": match},
        {"$group": {"_id": {"p": "$post_id", "s": "$session_id"}, "n": {"$sum": 1}, "last": {"$max": "$created_at"}}},
        {"$group": {"_id": "$_id.p", "views": {"$sum": "$n"}, "unique": {"$sum": 1}, "last": {"$max": "$last"}}},
    ]


class ViewRepository:
    def __init__(self, col=None):
        self._col = col

    @property
    def col(self):
        return self._col if self._col is not None else database.collection()

    async def add(self, post_id: int, session_id: str, event: str, created_at: datetime) -> None:
        await self.col.insert_one({"post_id": post_id, "session_id": session_id, "event": event, "created_at": created_at})

    async def has_visit_since(self, post_id: int, session_id: str, since: datetime) -> bool:
        doc = await self.col.find_one({"post_id": post_id, "session_id": session_id, "created_at": {"$gte": since}}, {"_id": 1})
        return doc is not None

    async def stats_row(self, post_id: int) -> dict | None:
        rows = await self.col.aggregate(_stats_pipeline({"post_id": post_id})).to_list(length=1)
        return rows[0] if rows else None

    async def ranking_rows(self, limit: int) -> list[dict]:
        pipeline = _stats_pipeline({}) + [{"$sort": {"views": -1, "_id": 1}}, {"$limit": limit}]
        return await self.col.aggregate(pipeline).to_list(length=limit)

    async def daily_rows(self, post_id: int, since: datetime) -> list[dict]:
        pipeline = [
            {"$match": {"post_id": post_id, "created_at": {"$gte": since}}},
            {"$group": {"_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$created_at"}}, "views": {"$sum": 1}}},
            {"$sort": {"_id": 1}},
        ]
        return await self.col.aggregate(pipeline).to_list(length=400)
