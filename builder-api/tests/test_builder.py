from pathlib import Path

from app.core.config import settings
from app.core.exceptions import PipelineError
from app.integrations.astro_builder import AstroBuilder
from app.models import Build
from app.repositories.build_repository import BuildRepository
from app.services.build_service import BuildService
from tests.conftest import API, WEBHOOK

HOOK = {"event": "post.published", "post_id": 1}


def posts_dir() -> Path:
    return Path(settings.site_dir) / "src" / "content" / "posts"


def test_webhook_sin_secreto_401(client):
    assert client.post("/webhook/cms-published", json=HOOK).status_code == 401
    assert client.post("/webhook/cms-published", json=HOOK, headers={"X-Webhook-Secret": "mal"}).status_code == 401


def test_webhook_evento_invalido_422(client):
    r = client.post("/webhook/cms-published", json={"event": "otro", "post_id": 1}, headers=WEBHOOK)
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_webhook_genera_sitio_y_despliega(client, fakes):
    r = client.post("/webhook/cms-published", json=HOOK, headers=WEBHOOK)
    assert r.status_code == 202
    body = r.json()
    assert body["build_id"].startswith("b_") and body["build_id"].endswith("_001")

    build = client.get(f"/build/{body['build_id']}", headers=API).json()
    assert build["status"] == "succeeded" and build["posts_rendered"] == 2
    assert build["trigger"] == "webhook" and build["deployment_url"] == "https://usuario.github.io/blog/"
    assert build["started_at"].endswith("Z") and build["error"] is None
    assert fakes["built"] == 1 and fakes["deployed"] == 1


def test_markdown_con_front_matter(client):
    client.post("/webhook/cms-published", json=HOOK, headers=WEBHOOK)
    text = (posts_dir() / "hola-mundo.md").read_text(encoding="utf-8")
    assert text.startswith("---\n") and "post_id: 1" in text and "title: 'Hola mundo: ¡prueba!'" in text
    assert "- general" in text and "- python" in text and text.rstrip().endswith("# Hola")
    assert (posts_dir() / "segundo.md").exists()


def test_post_despublicado_desaparece_del_sitio(client, fakes):
    client.post("/webhook/cms-published", json=HOOK, headers=WEBHOOK)
    fakes["posts"] = fakes["posts"][:1]
    client.post("/webhook/cms-published", json={"event": "post.unpublished", "post_id": 2}, headers=WEBHOOK)
    assert (posts_dir() / "hola-mundo.md").exists() and not (posts_dir() / "segundo.md").exists()


def test_build_manual_requiere_api_key(client):
    assert client.post("/build/start", json={}).status_code == 401
    assert client.get("/build/b_x", headers={"X-API-Key": "mala"}).status_code == 401


def test_build_manual_sin_desplegar(client, fakes):
    r = client.post("/build/start", json={"trigger": "manual", "deploy": False}, headers=API)
    assert r.status_code == 202
    build = client.get(f"/build/{r.json()['build_id']}", headers=API).json()
    assert build["status"] == "succeeded" and build["deployment_url"] is None
    assert fakes["built"] == 1 and fakes["deployed"] == 0


def test_build_inexistente_404(client):
    r = client.get("/build/b_20260101_999", headers=API)
    assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"


def test_fallo_de_astro_deja_el_build_en_failed(client, monkeypatch):
    def boom(self):
        raise PipelineError("Build de Astro falló (código 1):\nerror de sintaxis")

    monkeypatch.setattr(AstroBuilder, "build", boom)
    bid = client.post("/webhook/cms-published", json=HOOK, headers=WEBHOOK).json()["build_id"]
    build = client.get(f"/build/{bid}", headers=API).json()
    assert build["status"] == "failed" and "error de sintaxis" in build["error"] and build["finished_at"]


def test_slug_peligroso_se_rechaza(client, fakes):
    fakes["posts"] = [{**fakes["posts"][0], "slug": "../../etc/passwd"}]
    bid = client.post("/webhook/cms-published", json=HOOK, headers=WEBHOOK).json()["build_id"]
    build = client.get(f"/build/{bid}", headers=API).json()
    assert build["status"] == "failed" and "Slug inválido" in build["error"]


def test_ids_consecutivos_por_dia(client):
    a = client.post("/build/start", json={}, headers=API).json()["build_id"]
    b = client.post("/build/start", json={}, headers=API).json()["build_id"]
    assert a.endswith("_001") and b.endswith("_002")


def test_varios_avisos_seguidos_se_juntan_en_un_build(client):
    from app.core.database import SessionLocal

    class QuietWorker:  # no ejecuta nada: el build se queda en cola
        def __init__(self):
            self.ids = []

        def enqueue(self, build_id):
            self.ids.append(build_id)

    worker = QuietWorker()
    with SessionLocal() as db:
        service = BuildService(BuildRepository(db), worker)
        first = service.enqueue(trigger="webhook", post_id=1, deploy=False)
        second = service.enqueue(trigger="webhook", post_id=2)
        assert first.id == second.id and worker.ids == [first.id]
        assert second.deploy is True  # si alguien pidió desplegar, el build desplegará
        assert db.query(Build).count() == 1


def test_astro_sin_proyecto_da_error_claro(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "site_dir", str(tmp_path))
    try:
        AstroBuilder().build()
    except PipelineError as exc:
        assert "package.json" in str(exc)
    else:
        raise AssertionError("debió fallar")
