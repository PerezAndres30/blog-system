import os
import shutil
from pathlib import Path

from app.core.config import settings
from app.core.exceptions import PipelineError
from app.core.pages import pages_target
from app.integrations.command_runner import run_command


class AstroBuilder:
    """Ejecuta el build de Astro (npm run build). El resultado queda en <SITE_DIR>/dist."""

    def build(self) -> None:
        site = Path(settings.site_dir)
        if not (site / "package.json").exists():
            raise PipelineError(f"No existe un proyecto Astro en '{settings.site_dir}' (falta package.json)")
        self._clear_cache(site)
        run_command(
            settings.build_command, cwd=str(site), timeout=settings.build_timeout_seconds, env=self._env(), label="Build de Astro"
        )

    @staticmethod
    def _clear_cache(site: Path) -> None:
        """Astro 5 guarda los posts en una caché y NO elimina los .md borrados: sin esto, un post despublicado
        seguiría saliendo en el sitio aunque SiteWriter ya borró su archivo."""
        for rel in (".astro", "node_modules/.astro"):
            shutil.rmtree(site / rel, ignore_errors=True)

    @staticmethod
    def _env() -> dict:
        env = dict(os.environ)
        if settings.metrics_public_url:
            env["PUBLIC_METRICS_URL"] = settings.metrics_public_url  # lo lee el script de métricas del blog
        t = pages_target("blog")
        if t.configured:  # GitHub Pages: ruta base del sitio (astro.config.mjs)
            env["PUBLIC_SITE_URL"], env["PUBLIC_BASE_PATH"] = t.site, t.base_path
        return env
