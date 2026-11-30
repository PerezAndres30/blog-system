"""Publicación en GitHub Pages, probada con git de verdad contra repositorios locales (file://) en vez de github.com."""
import subprocess

import pytest

from app.core.config import settings
from app.core.exceptions import PipelineError
from app.core.pages import pages_target
from app.integrations import astro_builder
from app.integrations.astro_builder import AstroBuilder
from app.integrations.pages_deployer import PagesDeployer

TOKEN = "ghp_SECRETO_DE_PRUEBA_123"


def git(*args, cwd=None):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout


@pytest.fixture()
def pages(tmp_path, monkeypatch):
    """Remotos locales usuario/blog y usuario/usuario.github.io, y un sitio ya compilado de cada tipo."""
    remotes = tmp_path / "remotes"
    for repo in ("usuario/blog", "usuario/usuario.github.io"):
        git("init", "-q", "--bare", str(remotes / f"{repo}.git"))
    site, landing = tmp_path / "site", tmp_path / "landing"
    for root, out, text in ((site, "dist", "BLOG v1"), (landing, "out", "LANDING v1")):
        (root / out / "_astro").mkdir(parents=True)
        (root / out / "index.html").write_text(f"<h1>{text}</h1>")
        (root / out / "_astro" / "app.js").write_text("console.log(1)")
    for k, v in dict(site_dir=str(site), landing_dir=str(landing), github_token=TOKEN, github_base_url=f"file://{remotes}",
                     blog_pages_repo="usuario/blog", landing_pages_repo="usuario/usuario.github.io", blog_pages_url="", landing_pages_url="").items():
        monkeypatch.setattr(settings, k, v)
    return {"remotes": remotes, "site": site, "landing": landing}


def show(pages, repo, path, branch="gh-pages"):
    return git("--git-dir", str(pages["remotes"] / f"{repo}.git"), "show", f"{branch}:{path}")


def files(pages, repo, branch="gh-pages"):
    return sorted(git("--git-dir", str(pages["remotes"] / f"{repo}.git"), "ls-tree", "-r", "--name-only", branch).split())


# ---------- dónde y bajo qué ruta ----------
def test_ruta_base_segun_el_tipo_de_repositorio(monkeypatch):
    monkeypatch.setattr(settings, "blog_pages_repo", "Usuario/blog")
    t = pages_target("blog")
    assert (t.site, t.base_path, t.public_url, t.custom_host) == ("https://usuario.github.io", "/blog", "https://usuario.github.io/blog/", None)
    monkeypatch.setattr(settings, "landing_pages_repo", "usuario/usuario.github.io")
    t = pages_target("landing")
    assert (t.site, t.base_path, t.public_url) == ("https://usuario.github.io", "", "https://usuario.github.io/")
    monkeypatch.setattr(settings, "blog_pages_url", "https://blog.midominio.com/")
    t = pages_target("blog")
    assert (t.site, t.base_path, t.custom_host) == ("https://blog.midominio.com", "", "blog.midominio.com")
    monkeypatch.setattr(settings, "blog_pages_url", "https://midominio.com/blog")
    assert pages_target("blog").base_path == "/blog"
    monkeypatch.setattr(settings, "blog_pages_url", "")
    monkeypatch.setattr(settings, "blog_pages_repo", "")
    assert pages_target("blog").configured is False


@pytest.mark.parametrize("repo", ["sin-barra", "a/b/c", "usuario/con espacio", "../x/y"])
def test_repositorio_con_formato_invalido(monkeypatch, repo):
    monkeypatch.setattr(settings, "blog_pages_repo", repo)
    with pytest.raises(PipelineError, match="usuario/repositorio"):
        pages_target("blog")


def test_http_sin_tls_no_se_acepta_como_url_publica(monkeypatch):
    monkeypatch.setattr(settings, "blog_pages_url", "http://blog.midominio.com")
    with pytest.raises(PipelineError, match="https://"):
        pages_target("blog")


def test_astro_recibe_la_ruta_base(monkeypatch, tmp_path):
    (tmp_path / "package.json").write_text("{}")
    seen = {}
    monkeypatch.setattr(astro_builder, "run_command", lambda cmd, **kw: seen.update(**kw) or "")
    monkeypatch.setattr(settings, "site_dir", str(tmp_path))
    monkeypatch.setattr(settings, "blog_pages_repo", "usuario/blog")
    AstroBuilder().build()
    assert seen["env"]["PUBLIC_SITE_URL"] == "https://usuario.github.io" and seen["env"]["PUBLIC_BASE_PATH"] == "/blog"


# ---------- publicar ----------
def test_publica_el_blog_en_la_rama_gh_pages(pages):
    url = PagesDeployer().deploy()
    assert url == "https://usuario.github.io/blog/"
    assert files(pages, "usuario/blog") == [".nojekyll", "_astro/app.js", "index.html"]
    assert show(pages, "usuario/blog", "index.html") == "<h1>BLOG v1</h1>"
    assert git("--git-dir", str(pages["remotes"] / "usuario/blog.git"), "log", "--oneline", "gh-pages").count("\n") == 1  # un solo commit


def test_publica_la_landing_en_su_propio_repositorio_sin_tocar_el_del_blog(pages):
    assert PagesDeployer().deploy(target="landing") == "https://usuario.github.io/"
    assert show(pages, "usuario/usuario.github.io", "index.html") == "<h1>LANDING v1</h1>"
    assert git("--git-dir", str(pages["remotes"] / "usuario/blog.git"), "branch", "--list").strip() == ""     # el blog sigue vacío


def test_cada_publicacion_reemplaza_todo_lo_anterior(pages):
    PagesDeployer().deploy()
    (pages["site"] / "dist" / "_astro" / "app.js").unlink()
    (pages["site"] / "dist" / "viejo.html").write_text("x")
    PagesDeployer().deploy()
    (pages["site"] / "dist" / "viejo.html").unlink()
    (pages["site"] / "dist" / "index.html").write_text("<h1>BLOG v2</h1>")
    PagesDeployer().deploy()
    assert files(pages, "usuario/blog") == [".nojekyll", "index.html"]      # lo borrado ya no está en la rama
    assert show(pages, "usuario/blog", "index.html") == "<h1>BLOG v2</h1>"


def test_dominio_propio_escribe_cname_para_no_perderlo(pages, monkeypatch):
    monkeypatch.setattr(settings, "blog_pages_url", "https://blog.midominio.com")
    assert PagesDeployer().deploy() == "https://blog.midominio.com/"
    assert show(pages, "usuario/blog", "CNAME") == "blog.midominio.com\n"


def test_el_sitio_compilado_original_no_se_modifica(pages):
    PagesDeployer().deploy()
    assert sorted(p.name for p in (pages["site"] / "dist").iterdir()) == ["_astro", "index.html"]      # no se le agregó .nojekyll


def test_sin_token_construye_pero_no_publica(pages, monkeypatch):
    monkeypatch.setattr(settings, "github_token", "")
    assert PagesDeployer().deploy() is None
    assert git("--git-dir", str(pages["remotes"] / "usuario/blog.git"), "branch", "--list").strip() == ""


# ---------- protecciones ----------
def test_falta_el_repositorio_de_destino(pages, monkeypatch):
    monkeypatch.setattr(settings, "landing_pages_repo", "")
    with pytest.raises(PipelineError, match="LANDING_PAGES_REPO"):
        PagesDeployer().deploy(target="landing")


def test_blog_y_landing_no_pueden_compartir_repositorio(pages, monkeypatch):
    monkeypatch.setattr(settings, "landing_pages_repo", "Usuario/Blog")
    for target in ("blog", "landing"):
        with pytest.raises(PipelineError, match="mismo repositorio"):
            PagesDeployer().deploy(target=target)
    assert git("--git-dir", str(pages["remotes"] / "usuario/blog.git"), "branch", "--list").strip() == ""


@pytest.mark.parametrize("branch", ["main", "master", "Main", ""])
def test_nunca_sobrescribe_la_rama_del_codigo(pages, monkeypatch, branch):
    monkeypatch.setattr(settings, "pages_branch", branch)
    with pytest.raises(PipelineError, match="no es una rama de salida"):
        PagesDeployer().deploy()


def test_sin_sitio_compilado_falla_con_mensaje_claro(pages):
    (pages["site"] / "dist" / "index.html").unlink()
    with pytest.raises(PipelineError, match="falta index.html"):
        PagesDeployer().deploy()


def test_un_remoto_inexistente_falla_con_mensaje_claro(pages, monkeypatch):
    monkeypatch.setattr(settings, "blog_pages_repo", "usuario/no-existe")
    with pytest.raises(PipelineError, match="git push") as exc:
        PagesDeployer().deploy()
    assert TOKEN not in str(exc.value)


def test_los_errores_de_git_ocultan_el_token(pages, monkeypatch):
    """Aunque git imprima el token o la cabecera de autenticación, no debe salir en el mensaje (que se guarda y se devuelve por la API)."""
    import base64

    from app.integrations import pages_deployer

    auth = base64.b64encode(f"x-access-token:{TOKEN}".encode()).decode()
    real = subprocess.run

    def fake(cmd, **kw):
        if cmd[1] == "push":
            return subprocess.CompletedProcess(cmd, 128, "", f"fatal: Authentication failed for 'https://x-access-token:{TOKEN}@github.com/usuario/blog.git' header Basic {auth} (403)")
        return real(cmd, **kw)

    monkeypatch.setattr(pages_deployer.subprocess, "run", fake)
    with pytest.raises(PipelineError) as exc:
        PagesDeployer().deploy()
    msg = str(exc.value)
    assert TOKEN not in msg and auth not in msg and "***" in msg and "Contents: Read and write" in msg


def test_el_token_nunca_aparece_en_la_configuracion_del_remoto(pages, tmp_path):
    """El token va en una cabecera por variable de entorno, no en la URL: no queda en ningún archivo ni en `git remote`."""
    PagesDeployer().deploy()
    dump = git("--git-dir", str(pages["remotes"] / "usuario/blog.git"), "config", "--list") + show(pages, "usuario/blog", "index.html")
    assert TOKEN not in dump
