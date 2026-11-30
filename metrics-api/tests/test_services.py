"""Pruebas de la capa de servicios con un repositorio falso: sin GraphQL, sin HTTP y sin MongoDB."""
import asyncio
import uuid
from datetime import datetime, timezone

import pytest

from app.core.config import settings
from app.core.exceptions import RateLimitedError, ValidationError
from app.core.rate_limit import SlidingWindow
from app.services.stats_service import StatsService
from app.services.track_service import TrackService

UA = "Mozilla/5.0 Firefox/130"


class FakeRepo:
    def __init__(self):
        self.visits = []
        self.stats = {}
        self.rank = []
        self.days = []

    async def add(self, post_id, session_id, event, created_at):
        self.visits.append((post_id, session_id, event))

    async def has_visit_since(self, post_id, session_id, since):
        return any(v[0] == post_id and v[1] == session_id for v in self.visits)

    async def stats_row(self, post_id):
        return self.stats.get(post_id)

    async def ranking_rows(self, limit):
        return self.rank[:limit]

    async def daily_rows(self, post_id, since):
        return self.days


def run(coro):
    return asyncio.run(coro)


@pytest.fixture()
def track():
    repo = FakeRepo()
    return TrackService(repo, SlidingWindow()), repo


def test_visita_valida_se_guarda(track):
    svc, repo = track
    sid = str(uuid.uuid4())
    assert run(svc.track(7, sid, "view", "1.1.1.1", UA)) is True
    assert repo.visits == [(7, sid, "view")]


def test_misma_sesion_y_post_no_se_repite(track):
    svc, repo = track
    sid = str(uuid.uuid4())
    assert run(svc.track(7, sid, "view", "1.1.1.1", UA)) is True
    assert run(svc.track(7, sid, "view", "1.1.1.1", UA)) is False
    assert len(repo.visits) == 1


def test_bot_no_se_guarda(track):
    svc, repo = track
    assert run(svc.track(7, str(uuid.uuid4()), "view", "1.1.1.1", "Googlebot/2.1")) is False
    assert repo.visits == []


@pytest.mark.parametrize("post_id,session,event,fragment", [
    (0, str(uuid.uuid4()), "view", "postId"),
    (1, "no-uuid", "view", "sessionId"),
    (1, str(uuid.uuid4()), "click", "event"),
])
def test_validacion_lanza_error_de_negocio(track, post_id, session, event, fragment):
    svc, repo = track
    with pytest.raises(ValidationError) as exc:
        run(svc.track(post_id, session, event, "1.1.1.1", UA))
    assert fragment in exc.value.message and exc.value.status_code == 400 and repo.visits == []


def test_limite_por_ip_se_revisa_antes_que_la_validacion(track, monkeypatch):
    svc, _ = track
    monkeypatch.setattr(settings, "track_rate_per_min", 2)
    bad = lambda: run(svc.track(0, "x", "view", "9.9.9.9", UA))  # inválida a propósito
    for _ in range(2):
        with pytest.raises(ValidationError):
            bad()
    with pytest.raises(RateLimitedError) as exc:  # el spam inválido también gasta cupo
        bad()
    assert exc.value.status_code == 429 and exc.value.headers["Retry-After"].isdigit()
    # otra IP no se ve afectada
    assert run(svc.track(1, str(uuid.uuid4()), "view", "8.8.8.8", UA)) is True


def test_post_sin_visitas_devuelve_ceros():
    out = run(StatsService(FakeRepo()).post_stats(5))
    assert (out.post_id, out.views, out.unique_sessions, out.last_view_at) == (5, 0, 0, None)


def test_stats_convierte_la_fecha_a_iso_utc():
    repo = FakeRepo()
    repo.stats[5] = {"_id": 5, "views": 4, "unique": 3, "last": datetime(2026, 11, 2, 20, 0, tzinfo=timezone.utc)}
    out = run(StatsService(repo).post_stats(5))
    assert (out.views, out.unique_sessions, out.last_view_at) == (4, 3, "2026-11-02T20:00:00Z")


def test_ranking_valida_el_limite_y_convierte_filas():
    repo = FakeRepo()
    repo.rank = [{"_id": 2, "views": 3, "unique": 3, "last": datetime(2026, 1, 1)}]
    svc = StatsService(repo)
    assert [d.post_id for d in run(svc.ranking(10))] == [2]
    for bad in (0, 101, -5):
        with pytest.raises(ValidationError):
            run(svc.ranking(bad))


def test_daily_mapea_filas():
    repo = FakeRepo()
    repo.days = [{"_id": "2026-11-01", "views": 2}, {"_id": "2026-11-02", "views": 5}]
    out = run(StatsService(repo).daily(1))
    assert [(d.date, d.views) for d in out] == [("2026-11-01", 2), ("2026-11-02", 5)]
