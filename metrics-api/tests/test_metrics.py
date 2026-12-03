import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from mongomock_motor import AsyncMongoMockClient

from app.core import database as db
from app.core.config import settings
from app.main import app
from app.core.rate_limit import track_limiter, traffic_limiter

KEY = {"X-API-Key": settings.api_key}
BROWSER = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Firefox/130.0", "Origin": "http://localhost:4321"}


@pytest.fixture()
def client():
    app.state.use_default_db = False
    db.set_collection(AsyncMongoMockClient()["metrics"]["views"])
    track_limiter.reset()
    traffic_limiter.reset()
    with TestClient(app) as c:
        yield c


def gql(client, query, headers=None):
    return client.post("/graphql", json={"query": query}, headers=headers or {})


def track(client, post_id=123, session=None, headers=BROWSER, event=None):
    ev = f', event: "{event}"' if event else ""
    q = f'mutation {{ track(postId: {post_id}, sessionId: "{session or uuid.uuid4()}"{ev}) {{ accepted }} }}'
    return gql(client, q, headers)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_track_acepta_y_guarda(client):
    r = track(client)
    assert r.status_code == 200 and r.json()["data"]["track"]["accepted"] is True


def test_misma_sesion_y_post_solo_cuenta_una_vez(client):
    s = str(uuid.uuid4())
    assert track(client, session=s).json()["data"]["track"]["accepted"] is True
    assert track(client, session=s).json()["data"]["track"]["accepted"] is False
    assert track(client, post_id=124, session=s).json()["data"]["track"]["accepted"] is True  # otro post sí


def test_visita_de_hace_mas_de_30_min_si_cuenta(client):
    s = str(uuid.uuid4())
    old = datetime.now(timezone.utc) - timedelta(minutes=45)
    from anyio.from_thread import start_blocking_portal
    with start_blocking_portal() as portal:
        portal.call(db.collection().insert_one, {"post_id": 123, "session_id": s, "event": "view", "created_at": old})
    assert track(client, session=s).json()["data"]["track"]["accepted"] is True


def test_validacion_400(client):
    for r in (track(client, post_id=0), track(client, session="no-es-uuid"), track(client, event="click")):
        assert r.status_code == 400 and r.json()["errors"][0]["extensions"]["code"] == "VALIDATION_ERROR"


def test_bots_no_se_cuentan(client):
    r = track(client, headers={"User-Agent": "Googlebot/2.1"})
    assert r.status_code == 200 and r.json()["data"]["track"]["accepted"] is False


def test_limite_por_ip_429(client):
    settings.track_rate_per_min = 3
    try:
        codes = [track(client).status_code for _ in range(4)]
        assert codes == [200, 200, 200, 429]
        r = track(client)
        assert r.headers["retry-after"] and r.json()["errors"][0]["extensions"]["code"] == "TOO_MANY_REQUESTS"
        # otra IP no se ve afectada
        assert track(client, headers=BROWSER | {"X-Forwarded-For": "9.9.9.9"}).status_code == 200
    finally:
        settings.track_rate_per_min = 30


def test_cors_solo_para_el_dominio_del_blog(client):
    ok = client.options("/graphql", headers={"Origin": "http://localhost:4321", "Access-Control-Request-Method": "POST"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:4321"
    bad = client.options("/graphql", headers={"Origin": "https://malo.com", "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in bad.headers


def test_queries_requieren_api_key_401(client):
    for q in ("{ postStats(postId: 1) { views } }", "{ ranking { postId } }"):
        r = gql(client, q)
        assert r.status_code == 401 and r.json()["errors"]
        assert gql(client, q, {"X-API-Key": "mala"}).status_code == 401


def test_postStats_y_daily(client):
    for _ in range(3):
        track(client)                       # 3 sesiones distintas, post 123
    s = str(uuid.uuid4())
    track(client, session=s)
    track(client, post_id=7)
    r = gql(client, "{ postStats(postId: 123) { postId views uniqueSessions lastViewAt daily { date views } } }", KEY).json()
    st = r["data"]["postStats"]
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    assert st["postId"] == 123 and st["views"] == 4 and st["uniqueSessions"] == 4
    assert st["lastViewAt"].endswith("Z") and st["daily"] == [{"date": today, "views": 4}]


def test_postStats_sin_visitas_devuelve_ceros(client):
    st = gql(client, "{ postStats(postId: 999) { views uniqueSessions lastViewAt daily { date } } }", KEY).json()["data"]["postStats"]
    assert st == {"views": 0, "uniqueSessions": 0, "lastViewAt": None, "daily": []}


def test_ranking_ordenado_y_limite(client):
    for pid, n in ((1, 1), (2, 3), (3, 2)):
        for _ in range(n):
            track(client, post_id=pid)
    r = gql(client, "{ ranking(limit: 2) { postId views } }", KEY).json()["data"]["ranking"]
    assert r == [{"postId": 2, "views": 3}, {"postId": 3, "views": 2}]
    assert gql(client, "{ ranking(limit: 0) { postId } }", KEY).status_code == 400


def test_graphql_solo_devuelve_lo_que_se_pide(client):
    track(client)
    st = gql(client, "{ postStats(postId: 123) { views } }", KEY).json()["data"]["postStats"]
    assert st == {"views": 1}


def test_lee_el_archivo_env_sin_pisar_variables_reales(tmp_path, monkeypatch):
    from app.core.config import _load_dotenv
    f = tmp_path / ".env"
    f.write_text('# comentario\nMETRICS_TEST_A=uno\nMETRICS_TEST_B="dos"\nMETRICS_TEST_C=tres\n\nsin-igual\n')
    monkeypatch.setenv("METRICS_TEST_C", "real")
    for k in ("METRICS_TEST_A", "METRICS_TEST_B"):
        monkeypatch.delenv(k, raising=False)
    _load_dotenv(f)
    import os
    assert os.environ["METRICS_TEST_A"] == "uno" and os.environ["METRICS_TEST_B"] == "dos"
    assert os.environ["METRICS_TEST_C"] == "real"  # la variable real gana
    for k in ("METRICS_TEST_A", "METRICS_TEST_B"):
        os.environ.pop(k, None)
