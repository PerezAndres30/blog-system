import base64
import logging
import os
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from app.core.config import settings
from app.core.exceptions import PipelineError
from app.core.pages import REPO_RE, pages_target

log = logging.getLogger("builder.deploy")


class PagesDeployer:
    """Publica el sitio ya compilado en GitHub Pages: sube su carpeta (dist/ u out/) a la rama PAGES_BRANCH del repositorio.

    - La rama de salida se reescribe entera en cada publicación (un solo commit, sin historial): es solo un artefacto.
    - Se agrega `.nojekyll` (si no, GitHub Pages ignora las carpetas que empiezan con «_», como _astro y _next).
    - Con dominio propio se agrega `CNAME` (si no, cada publicación borraría el dominio configurado en GitHub).
    - El token viaja en una cabecera HTTP por variable de entorno: no queda en la URL del remoto ni en los registros.
    Devuelve la URL pública, o None si GITHUB_TOKEN está vacío (se construye sin publicar).
    """

    def deploy(self, target: str = "blog") -> str | None:
        if not settings.github_token:
            log.warning("GITHUB_TOKEN vacío: publicación omitida")
            return None
        label = "LANDING" if target == "landing" else "BLOG"
        t = pages_target(target)
        if not t.repo:
            raise PipelineError(f"Falta {label}_PAGES_REPO (formato «usuario/repositorio»): es el repositorio donde se publica este sitio")
        other = pages_target("blog" if target == "landing" else "landing").repo
        if other and other.lower() == t.repo.lower():
            raise PipelineError("El blog y la landing no pueden publicarse en el mismo repositorio: uno borraría al otro")
        if settings.pages_branch.lower() in {"main", "master", "trunk", "develop"} or not settings.pages_branch.strip():
            raise PipelineError(f"PAGES_BRANCH={settings.pages_branch!r} no es una rama de salida: sobrescribiría tu código")
        root, out_dir = (settings.landing_dir, settings.landing_output_dir) if target == "landing" else (settings.site_dir, settings.blog_output_dir)
        out = Path(root) / out_dir
        if not (out / "index.html").is_file():
            raise PipelineError(f"No hay un sitio compilado en '{out}' (falta index.html)")

        token = settings.github_token
        auth = base64.b64encode(f"x-access-token:{token}".encode()).decode()
        env = {
            **os.environ,
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": "http.extraHeader",
            "GIT_CONFIG_VALUE_0": f"Authorization: Basic {auth}",
            "GIT_AUTHOR_NAME": settings.git_author_name, "GIT_AUTHOR_EMAIL": settings.git_author_email,
            "GIT_COMMITTER_NAME": settings.git_author_name, "GIT_COMMITTER_EMAIL": settings.git_author_email,
        }
        secrets = [token, auth]
        remote = f"{settings.github_base_url.rstrip('/')}/{t.repo}.git"

        with tempfile.TemporaryDirectory(prefix="pages_") as tmp:
            work = Path(tmp) / "site"
            shutil.copytree(out, work)
            (work / ".nojekyll").write_text("")
            if t.custom_host:
                (work / "CNAME").write_text(t.custom_host + "\n")
            stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
            for args in (
                ["init", "-q", "-b", settings.pages_branch],
                ["add", "-A"],
                ["commit", "-q", "-m", f"Publicación de {target}: {stamp}"],
                ["push", "-q", "--force", remote, f"HEAD:refs/heads/{settings.pages_branch}"],
            ):
                self._git(args, work, env, secrets, "Publicación en GitHub Pages")
        return t.public_url

    @staticmethod
    def _git(args: list[str], cwd: Path, env: dict, secrets: list[str], label: str) -> None:
        try:
            result = subprocess.run(["git", *args], cwd=cwd, env=env, capture_output=True, text=True, timeout=180)
        except subprocess.TimeoutExpired as exc:
            raise PipelineError(f"{label}: tiempo agotado en «git {args[0]}»") from exc
        except OSError as exc:
            raise PipelineError(f"{label}: no se pudo ejecutar git ({exc})") from exc
        if result.returncode != 0:
            text = ((result.stdout or "") + (result.stderr or "")).strip()
            for secret in secrets:
                text = text.replace(secret, "***")
            tail = "\n".join(text.splitlines()[-8:])
            hint = ""
            if "403" in text or "Authentication failed" in text or "Permission" in text:
                hint = "\nRevisa que GITHUB_TOKEN tenga «Contents: Read and write» sobre ese repositorio."
            elif "not found" in text.lower() or "404" in text:
                hint = "\nRevisa el nombre del repositorio (usuario/repo) y que el token tenga acceso a él."
            raise PipelineError(f"{label} falló en «git {args[0]}»:\n{tail}{hint}")
