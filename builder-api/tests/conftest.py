import os
import tempfile

# Configuración de pruebas: SQLite en memoria, worker inmediato y una carpeta temporal para el sitio
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["WORKER_MODE"] = "inline"
os.environ["SITE_DIR"] = tempfile.mkdtemp(prefix="site_")

import pytest
from fastapi.testclient import TestClient

from app import models  # noqa: F401
from app.core.database import Base, engine
from app.core.rate_limit import traffic_limiter
from app.integrations.astro_builder import AstroBuilder
from app.integrations.cms_client import CmsClient
from app.integrations.pages_deployer import PagesDeployer
from app.main import app

WEBHOOK = {"X-Webhook-Secret": "dev-webhook-secret"}
API = {"X-API-Key": "dev-builder-key"}

POSTS = [
    {
        "id": 1, "title": "Hola mundo: ¡prueba!", "slug": "hola-mundo", "excerpt": "Resumen", "body_md": "# Hola",
        "cover_url": None, "published_at": "2026-11-02T10:00:00Z", "updated_at": "2026-11-02T10:00:00Z",
        "categories": [{"id": 1, "name": "General", "slug": "general"}], "tags": [{"id": 1, "name": "Python", "slug": "python"}],
    },
    {
        "id": 2, "title": "Segundo", "slug": "segundo", "excerpt": "", "body_md": "texto", "cover_url": "https://x/y.png",
        "published_at": "2026-11-02T11:00:00Z", "updated_at": "2026-11-02T11:00:00Z", "categories": [], "tags": [],
    },
]


@pytest.fixture()
def fakes(monkeypatch):
    state = {"posts": list(POSTS), "deployed": 0, "built": 0}
    monkeypatch.setattr(CmsClient, "fetch_published", lambda self: list(state["posts"]))

    def build(self):
        state["built"] += 1

    def deploy(self):
        state["deployed"] += 1
        return "https://usuario.github.io/blog/"

    monkeypatch.setattr(AstroBuilder, "build", build)
    monkeypatch.setattr(PagesDeployer, "deploy", deploy)
    return state


@pytest.fixture()
def client(fakes):
    traffic_limiter.reset()
    Base.metadata.drop_all(engine)
    with TestClient(app) as c:
        yield c
