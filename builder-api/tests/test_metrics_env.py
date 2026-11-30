"""El Builder le pasa la URL de Métricas a Astro y limpia la caché antes de cada build."""
import json

from app.core.config import settings
from app.integrations import astro_builder
from app.integrations.astro_builder import AstroBuilder


def site(tmp_path):
    (tmp_path / "package.json").write_text(json.dumps({"name": "x"}))
    return tmp_path


def test_build_pasa_public_metrics_url(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "site_dir", str(site(tmp_path)))
    monkeypatch.setattr(settings, "metrics_public_url", "https://metricas.example.com/graphql")
    seen = {}
    monkeypatch.setattr(astro_builder, "run_command", lambda cmd, **kw: seen.update(cmd=cmd, **kw) or "")
    AstroBuilder().build()
    assert seen["env"]["PUBLIC_METRICS_URL"] == "https://metricas.example.com/graphql"
    assert seen["cmd"] == settings.build_command


def test_sin_url_de_metricas_no_define_la_variable(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "site_dir", str(site(tmp_path)))
    monkeypatch.setattr(settings, "metrics_public_url", "")
    monkeypatch.delenv("PUBLIC_METRICS_URL", raising=False)
    seen = {}
    monkeypatch.setattr(astro_builder, "run_command", lambda cmd, **kw: seen.update(**kw) or "")
    AstroBuilder().build()
    assert "PUBLIC_METRICS_URL" not in seen["env"]


def test_borra_la_cache_de_astro_antes_del_build(monkeypatch, tmp_path):
    root = site(tmp_path)
    for rel in (".astro", "node_modules/.astro"):
        (root / rel).mkdir(parents=True)
        (root / rel / "data-store.json").write_text("viejo")
    monkeypatch.setattr(settings, "site_dir", str(root))
    monkeypatch.setattr(astro_builder, "run_command", lambda cmd, **kw: "")
    AstroBuilder().build()
    assert not (root / ".astro").exists() and not (root / "node_modules/.astro").exists()
