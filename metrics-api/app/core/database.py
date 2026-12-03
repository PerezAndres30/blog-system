"""Acceso a MongoDB (colección `views`: un documento por visita)."""
from motor.motor_asyncio import AsyncIOMotorClient

from app.core.config import settings

_collection = None


def collection():
    if _collection is None:
        raise RuntimeError("La base de datos no está inicializada")
    return _collection


def set_collection(col) -> None:
    """Las pruebas inyectan aquí una colección simulada (mongomock)."""
    global _collection
    _collection = col


def connect() -> AsyncIOMotorClient:
    client = AsyncIOMotorClient(settings.mongo_url, serverSelectionTimeoutMS=5000)
    set_collection(client[settings.mongo_db]["views"])
    return client


async def ensure_indexes() -> None:
    col = collection()
    await col.create_index([("post_id", 1), ("created_at", -1)])
    await col.create_index([("post_id", 1), ("session_id", 1), ("created_at", -1)])
    await ensure_retention(col)


async def ensure_retention(col) -> None:
    """Índice TTL según VIEW_RETENTION_DAYS. Se rehace si el plazo cambia y se quita si se desactiva."""
    wanted = settings.retention_days * 86400 if settings.retention_days > 0 else None
    current = (await col.index_information()).get("views_ttl")
    if current and current.get("expireAfterSeconds") != wanted:
        await col.drop_index("views_ttl")
        current = None
    if wanted and not current:
        await col.create_index([("created_at", 1)], name="views_ttl", expireAfterSeconds=wanted)
