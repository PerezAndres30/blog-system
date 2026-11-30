"""Builds de la landing: webhook landing.updated -> content.generated.json -> build de Next.js -> despliegue."""
import json

import pytest

from app.core.config import settings
from app.core.database import SessionLocal, engine
from app.core.exceptions import PipelineError
from app.integrations import landing_builder
from app.integrations.cms_client import CmsClient
from app.integrations.landing_builder import LandingBuilder
from app.integrations.pages_deployer import PagesDeployer
from app.models import Build
from app.repositories.build_repository import BuildRepository
from app.services.build_service import BuildService
from app.services.landing_writer import LandingWriter

from .conftest import API, WEBHOOK

CONTENT = {
    "site": {"name": "Andrés Pérez"}, "nav": [], "hero": {"greeting": "Hola"},
    "skillsSection": {"eyebrow": "Stack", "title": "Tecnologías"}, "skills": [{"name": "Java", "src": "/img/tech-java.png", "w": 1, "h": 1}],
    "projectsSection": {}, "projects": [{"index": "01", "title": "DeepSky", "description": "x", "tech": []}],
    "eventsSection": {}, "events": [],
    "certsSection": {}, "certifications": [{"title": "AWS", "issuer": "AWS", "year": "2025", "kind": "certificate"}],
}


@pytest.fixture()
def landing(tmp_path, monkeypatch, fakes):
    root = tmp_path / "landing"
    (root / "lib").mkdir(parents=True)
    (root / "package.json").write_text("{}")
    (root / "lib" / "content.ts").write_text('import data from "./content.generated.json";\nexport const site = data.site;\n')
    monkeypatch.setattr(settings, "landing_dir", str(root))
    state = {"content": dict(CONTENT), "built": 0, "deployed": []}
    monkeypatch.setattr(CmsClient, "fetch_landing_content", lambda self: state["content"])
    monkeypatch.setattr(LandingBuilder, "build", lambda self: state.update(built=state["built"] + 1))

    def deploy(self, target="blog"):
        if target == "landing":
            state["deployed"].append(target)
            return "https://usuario.github.io/"
        fakes["deployed"] += 1  # el despliegue del blog sigue contándose en el fake compartido
        return "https://usuario.github.io/blog/"

    monkeypatch.setattr(PagesDeployer, "deploy", deploy)
    state["root"] = root
    return state


def landing_event(client):
    return client.post("/webhook/cms-published", json={"event": "landing.updated"}, headers=WEBHOOK)


def test_webhook_de_landing_no_pide_post_id(client, landing):
    r = landing_event(client)
    assert r.status_code == 202
    b = client.get(f"/build/{r.json()['build_id']}", headers=API).json()
    assert b["target"] == "landing" and b["status"] == "succeeded" and b["deployment_url"] == "https://usuario.github.io/"


def test_los_eventos_de_post_si_exigen_post_id(client, landing):
    r = client.post("/webhook/cms-published", json={"event": "post.published"}, headers=WEBHOOK)
    assert r.status_code == 422


def test_landing_escribe_el_json_compila_y_despliega_solo_la_landing(client, landing, fakes):
    landing_event(client)
    written = json.loads((landing["root"] / "lib" / "content.generated.json").read_text(encoding="utf-8"))
    assert written["skills"][0]["name"] == "Java" and written["site"]["name"] == "Andrés Pérez"
    assert landing["built"] == 1 and landing["deployed"] == ["landing"]
    assert fakes["built"] == 0 and fakes["deployed"] == 0          # el blog ni se toca


def test_el_blog_sigue_igual_y_no_toca_la_landing(client, landing, fakes):
    client.post("/webhook/cms-published", json={"event": "post.published", "post_id": 1}, headers=WEBHOOK)
    assert fakes["built"] == 1 and fakes["deployed"] == 1
    assert landing["built"] == 0 and landing["deployed"] == [] and not (landing["root"] / "lib" / "content.generated.json").exists()


def test_build_manual_de_la_landing_sin_desplegar(client, landing):
    r = client.post("/build/start", json={"target": "landing", "deploy": False}, headers=API)
    b = client.get(f"/build/{r.json()['build_id']}", headers=API).json()
    assert b["status"] == "succeeded" and b["deployment_url"] is None and landing["deployed"] == []
    assert client.post("/build/start", json={"target": "otro"}, headers=API).status_code == 422


def test_cada_sitio_junta_sus_propios_avisos(client):
    class QuietWorker:
        def __init__(self):
            self.ids = []

        def enqueue(self, build_id):
            self.ids.append(build_id)

    worker = QuietWorker()
    with SessionLocal() as db:
        svc = BuildService(BuildRepository(db), worker)
        a1, a2 = svc.enqueue(trigger="webhook", post_id=1), svc.enqueue(trigger="webhook", post_id=2)
        l1, l2 = svc.enqueue(trigger="webhook", target="landing"), svc.enqueue(trigger="webhook", target="landing")
        assert a1.id == a2.id and l1.id == l2.id and a1.id != l1.id
        assert (a1.target, l1.target) == ("blog", "landing") and db.query(Build).count() == 2 and len(worker.ids) == 2


def test_contenido_incompleto_deja_el_build_en_failed(client, landing):
    landing["content"] = {k: v for k, v in CONTENT.items() if k != "events"}
    b = client.get(f"/build/{landing_event(client).json()['build_id']}", headers=API).json()
    assert b["status"] == "failed" and "faltan: events" in b["error"]
    assert not (landing["root"] / "lib" / "content.generated.json").exists()


def test_si_content_ts_no_lee_el_json_falla_con_mensaje_claro(client, landing):
    (landing["root"] / "lib" / "content.ts").write_text("export const site = {};\n")
    b = client.get(f"/build/{landing_event(client).json()['build_id']}", headers=API).json()
    assert b["status"] == "failed" and "no está conectada al CMS" in b["error"]


def test_landing_sin_proyecto_da_error_claro(client, landing, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "landing_dir", str(tmp_path / "no-existe"))
    b = client.get(f"/build/{landing_event(client).json()['build_id']}", headers=API).json()
    assert b["status"] == "failed" and "package.json" in b["error"]


def test_el_json_se_reemplaza_sin_dejar_temporales(landing):
    w = LandingWriter()
    assert w.write(CONTENT) == 3
    w.write({**CONTENT, "skills": []})
    files = sorted(p.name for p in (landing["root"] / "lib").iterdir())
    assert files == ["content.generated.json", "content.ts"]
    assert json.loads((landing["root"] / "lib" / "content.generated.json").read_text())["skills"] == []


def test_build_local_de_la_landing_pasa_la_ruta_base(monkeypatch, tmp_path):
    seen = {}
    monkeypatch.setattr(landing_builder, "run_command", lambda cmd, **kw: seen.update(cmd=cmd, **kw) or "")
    monkeypatch.setattr(settings, "landing_dir", str(tmp_path))
    monkeypatch.setattr(settings, "landing_build_command", "npm run build")
    monkeypatch.setattr(settings, "landing_pages_repo", "usuario/landing")
    LandingBuilder().build()
    assert seen["cmd"] == "npm run build" and seen["cwd"] == str(tmp_path) and seen["env"]["NEXT_PUBLIC_BASE_PATH"] == "/landing"
    monkeypatch.setattr(settings, "landing_pages_repo", "usuario/usuario.github.io")      # sitio en la raíz
    LandingBuilder().build()
    assert seen["env"]["NEXT_PUBLIC_BASE_PATH"] == ""
    monkeypatch.setattr(settings, "landing_pages_repo", "")                                # sin configurar (desarrollo)
    monkeypatch.delenv("NEXT_PUBLIC_BASE_PATH", raising=False)
    LandingBuilder().build()
    assert "NEXT_PUBLIC_BASE_PATH" not in seen["env"]


def test_se_agrega_la_columna_target_a_un_builder_db_antiguo(client):
    from sqlalchemy import inspect, text

    from app.core.database import ensure_columns

    with engine.begin() as conn:
        conn.execute(text("DROP TABLE builds"))
        conn.execute(text("CREATE TABLE builds (id VARCHAR(32) PRIMARY KEY, trigger VARCHAR(20), post_id INTEGER, deploy BOOLEAN, status VARCHAR(20), "
                          "posts_rendered INTEGER, created_at DATETIME, started_at DATETIME, finished_at DATETIME, deployment_url VARCHAR(500), error TEXT)"))
        conn.execute(text("INSERT INTO builds (id, trigger, deploy, status, posts_rendered) VALUES ('b_old_001', 'webhook', 1, 'succeeded', 3)"))
    ensure_columns()
    assert "target" in {c["name"] for c in inspect(engine).get_columns("builds")}
    with engine.begin() as conn:
        assert conn.execute(text("SELECT target FROM builds WHERE id='b_old_001'")).scalar() == "blog"
    ensure_columns()  # idempotente
