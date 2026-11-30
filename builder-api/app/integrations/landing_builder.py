import logging
import os

from app.core.config import settings
from app.core.pages import pages_target
from app.integrations.command_runner import run_command

log = logging.getLogger("builder.landing")


class LandingBuilder:
    """Compila la landing (Next.js, output "export") y deja el sitio estático en <landing>/out. El despliegue lo hace PagesDeployer."""

    def build(self) -> None:
        env = dict(os.environ)
        t = pages_target("landing")
        if t.configured:  # GitHub Pages: ruta base (next.config.ts y lib/image-loader.ts)
            env["NEXT_PUBLIC_BASE_PATH"] = t.base_path
        run_command(settings.landing_build_command, cwd=settings.landing_dir, timeout=settings.build_timeout_seconds, env=env, label="Build de la landing")
