"""Dónde se publica cada sitio en GitHub Pages y qué ruta base le corresponde.

Un sitio de proyecto vive en https://usuario.github.io/repo (ruta base «/repo»).
El repositorio especial «usuario/usuario.github.io» vive en la raíz https://usuario.github.io (ruta base vacía).
Con dominio propio (BLOG_PAGES_URL / LANDING_PAGES_URL) la ruta base sale de esa URL.
"""
import re
from dataclasses import dataclass
from urllib.parse import urlparse

from app.core.config import settings
from app.core.exceptions import PipelineError

REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


@dataclass(frozen=True)
class PagesTarget:
    name: str  # "blog" | "landing"
    repo: str  # «usuario/repo» ("" si no está configurado)
    site: str  # https://usuario.github.io  ("" si no está configurado)
    base_path: str  # "/repo" o ""
    custom_host: str | None  # dominio propio: hay que escribir un archivo CNAME en la rama

    @property
    def configured(self) -> bool:
        return bool(self.site)

    @property
    def public_url(self) -> str:
        return f"{self.site}{self.base_path}/"


def pages_target(target: str) -> PagesTarget:
    repo = (settings.landing_pages_repo if target == "landing" else settings.blog_pages_repo).strip()
    url = (settings.landing_pages_url if target == "landing" else settings.blog_pages_url).strip()
    if url:
        parsed = urlparse(url)
        if parsed.scheme != "https" or not parsed.netloc:
            raise PipelineError(f"{target.upper()}_PAGES_URL debe empezar con https:// (recibido: {url})")
        host = parsed.hostname or ""
        return PagesTarget(target, repo, f"https://{parsed.netloc}", parsed.path.rstrip("/"), None if host.endswith(".github.io") else host)
    if not repo:
        return PagesTarget(target, "", "", "", None)
    if not REPO_RE.match(repo):
        raise PipelineError(f"{target.upper()}_PAGES_REPO debe tener la forma «usuario/repositorio» (recibido: {repo})")
    owner, name = repo.split("/")
    root = name.lower() == f"{owner.lower()}.github.io"
    return PagesTarget(target, repo, f"https://{owner.lower()}.github.io", "" if root else f"/{name}", None)
