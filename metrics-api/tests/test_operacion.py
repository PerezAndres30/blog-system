"""Retención de visitas y límite de tráfico general."""
import asyncio

from fastapi.testclient import TestClient
from mongomock_motor import AsyncMongoMockClient

from app.core import database as db
from app.core.config import settings
from app.core.rate_limit import traffic_limiter
from app.main import app


def test_indice_de_retencion(monkeypatch):
    async def scenario():
        col = AsyncMongoMockClient()["metrics"]["views"]
        seen = []
        for days in (0, 30, 90, 0):
            monkeypatch.setattr(settings, "retention_days", days)
            await db.ensure_retention(col)
            seen.append((await col.index_information()).get("views_ttl", {}).get("expireAfterSeconds"))
        return seen

    assert asyncio.run(scenario()) == [None, 30 * 86400, 90 * 86400, None]


def test_limite_general(monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_per_second", 2)
    traffic_limiter.reset()
    app.state.use_default_db = False
    db.set_collection(AsyncMongoMockClient()["metrics"]["views"])
    with TestClient(app) as client:
        codes = [client.post("/graphql", json={"query": "{ __typename }"}).status_code for _ in range(3)]
    traffic_limiter.reset()
    assert codes == [200, 200, 429]
