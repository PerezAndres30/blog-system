"""Idempotency-Key y límite de tráfico."""
from app.core.config import settings
from app.core.rate_limit import traffic_limiter

API = {"X-API-Key": "dev-builder-key"}


def test_misma_clave_no_repite_el_build(client, fakes):
    h = {**API, "Idempotency-Key": "b1"}
    first = client.post("/build/start", json={}, headers=h)
    again = client.post("/build/start", json={}, headers=h)
    assert first.status_code == again.status_code == 202
    assert first.json() == again.json()
    assert fakes["built"] == 1


def test_misma_clave_con_otros_datos(client):
    h = {**API, "Idempotency-Key": "b1"}
    client.post("/build/start", json={}, headers=h)
    assert client.post("/build/start", json={"deploy": False}, headers=h).status_code == 422


def test_limite_general(client, monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_per_second", 2)
    traffic_limiter.reset()
    assert [client.get("/docs").status_code for _ in range(3)] == [200, 200, 429]
