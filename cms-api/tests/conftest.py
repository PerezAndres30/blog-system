import os

# Las pruebas usan SQLite en memoria; debe fijarse antes de importar la app
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["GENERATOR_URL"] = ""

import pytest
from fastapi.testclient import TestClient

from app import models  # noqa: F401
from app.core.database import Base, SessionLocal, engine
from app.core.rate_limit import login_limiter, traffic_limiter
from app.core.security import hash_password
from app.main import app
from app.models import User
from app.services import webhook_service


@pytest.fixture()
def client():
    login_limiter.reset()
    traffic_limiter.reset()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        db.add(User(email="admin@test.com", password_hash=hash_password("secreto123"), role="admin"))
        db.commit()
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def calls(monkeypatch):
    recorded = []
    monkeypatch.setattr(webhook_service, "notify_generator", lambda event, post_id: recorded.append((event, post_id)))
    return recorded


@pytest.fixture()
def auth(client):
    r = client.post("/auth/login", json={"email": "admin@test.com", "password": "secreto123"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
