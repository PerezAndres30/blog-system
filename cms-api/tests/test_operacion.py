"""Idempotency-Key, límites de tráfico y enmascaramiento en logs."""
import logging

from app.core.config import settings
from app.core.rate_limit import traffic_limiter

POST = {"title": "Uno", "body_md": "texto"}


def test_misma_clave_no_duplica(client, auth):
    h = {**auth, "Idempotency-Key": "k1"}
    first, again = client.post("/api/posts", json=POST, headers=h), client.post("/api/posts", json=POST, headers=h)
    assert first.status_code == again.status_code == 201
    assert first.json() == again.json()
    assert client.get("/api/posts", headers=auth).json()["count"] == 1


def test_misma_clave_con_otros_datos(client, auth):
    h = {**auth, "Idempotency-Key": "k1"}
    client.post("/api/posts", json=POST, headers=h)
    assert client.post("/api/posts", json={**POST, "title": "Otro"}, headers=h).status_code == 422


def test_un_fallo_libera_la_clave(client, auth):
    client.post("/api/posts", json=POST, headers=auth)
    h = {**auth, "Idempotency-Key": "k2"}
    assert client.post("/api/posts", json=POST, headers=h).status_code == 409  # slug repetido
    assert client.post("/api/posts", json=POST, headers=h).status_code == 409  # no queda «en proceso»


def test_limite_de_login_y_correo_enmascarado(client, caplog):
    bad = {"email": "admin@test.com", "password": "mala"}
    with caplog.at_level(logging.WARNING, logger="cms.auth"):
        codes = [client.post("/auth/login", json=bad).status_code for _ in range(settings.login_rate_per_min)]
    assert set(codes) == {401}
    assert "a***@test.com" in caplog.text and "admin@test.com" not in caplog.text
    r = client.post("/auth/login", json=bad)
    assert r.status_code == 429 and int(r.headers["Retry-After"]) >= 1
    assert r.json()["error"]["code"] == "TOO_MANY_REQUESTS"


def test_limite_general(client, monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_per_second", 2)
    traffic_limiter.reset()
    codes = [client.get("/docs").status_code for _ in range(3)]
    assert codes == [200, 200, 429]
    assert client.get("/health").status_code == 200
