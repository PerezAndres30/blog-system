"""Endpoint GET /api/posts/{id}/stats (el CMS consulta a la API de Métricas)."""
import httpx
import pytest

from app.core.config import settings
from app.services import metrics_service

GOOD = {"data": {"postStats": {"postId": 1, "views": 4, "uniqueSessions": 3, "lastViewAt": "2026-11-02T20:00:00Z",
                               "daily": [{"date": "2026-11-02", "views": 4}]}}}


class FakeResp:
    def __init__(self, status=200, body=None):
        self.status_code, self._body = status, body

    def json(self):
        if self._body is None:
            raise ValueError("no json")
        return self._body


@pytest.fixture()
def metrics(monkeypatch):
    monkeypatch.setattr(settings, "metrics_url", "http://metrics.test/graphql")
    monkeypatch.setattr(settings, "metrics_api_key", "k-metrics")
    seen = {}

    def fake_post(url, json=None, headers=None, timeout=None):
        seen.update(url=url, json=json, headers=headers)
        return seen.get("resp") or FakeResp(200, GOOD)

    monkeypatch.setattr(metrics_service.httpx, "post", fake_post)
    return seen


def make_post(client, auth):
    return client.post("/api/posts", json={"title": "Hola", "body_md": "x"}, headers=auth).json()["id"]


def test_stats_ok_y_la_api_key_viaja_solo_al_servidor(client, auth, metrics):
    pid = make_post(client, auth)
    r = client.get(f"/api/posts/{pid}/stats", headers=auth)
    assert r.status_code == 200
    assert r.json() == {"post_id": 1, "views": 4, "unique_sessions": 3, "last_view_at": "2026-11-02T20:00:00Z",
                        "daily": [{"date": "2026-11-02", "views": 4}]}
    assert metrics["headers"] == {"X-API-Key": "k-metrics"} and metrics["json"]["variables"] == {"postId": pid}
    assert "k-metrics" not in r.text  # nunca se devuelve la clave


def test_stats_requiere_jwt(client, auth, metrics):
    pid = make_post(client, auth)
    assert client.get(f"/api/posts/{pid}/stats").status_code == 401
    assert client.get(f"/api/posts/{pid}/stats", headers={"X-API-Key": "dev-api-key"}).status_code == 401


def test_stats_de_post_inexistente_404(client, auth, metrics):
    assert client.get("/api/posts/999/stats", headers=auth).status_code == 404


def test_stats_sin_configurar_503(client, auth, monkeypatch):
    monkeypatch.setattr(settings, "metrics_url", "")
    pid = make_post(client, auth)
    r = client.get(f"/api/posts/{pid}/stats", headers=auth)
    assert r.status_code == 503 and r.json()["error"]["code"] == "SERVICE_UNAVAILABLE"


def test_stats_metricas_caida_503(client, auth, metrics, monkeypatch):
    def boom(*a, **k):
        raise httpx.ConnectError("sin conexión")

    monkeypatch.setattr(metrics_service.httpx, "post", boom)
    pid = make_post(client, auth)
    assert client.get(f"/api/posts/{pid}/stats", headers=auth).status_code == 503


@pytest.mark.parametrize("resp", [FakeResp(401, {"errors": [{"message": "x"}]}), FakeResp(200, {"errors": [{"message": "x"}], "data": None}),
                                  FakeResp(500, None), FakeResp(200, {"data": {"postStats": None}})])
def test_stats_respuestas_malas_de_metricas_503(client, auth, metrics, resp):
    metrics["resp"] = resp
    pid = make_post(client, auth)
    assert client.get(f"/api/posts/{pid}/stats", headers=auth).status_code == 503
