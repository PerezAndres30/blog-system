import logging
import os

from app.core.config import settings
from app.core.exceptions import PipelineError
from app.integrations.command_runner import run_command

log = logging.getLogger("builder.deploy")


class VercelDeployer:
    """Despliega en Vercel con la CLI. Devuelve la URL, o None si no hay VERCEL_TOKEN.

    blog    -> <SITE_DIR>/dist (sitio estático de Astro), proyecto VERCEL_PROJECT_ID
    landing -> <LANDING_DIR> (Next.js; Vercel lo compila), proyecto LANDING_VERCEL_PROJECT_ID
    """

    def deploy(self, target: str = "blog") -> str | None:
        if not settings.vercel_token:
            log.warning("VERCEL_TOKEN vacío: despliegue omitido")
            return None
        if target == "landing":
            command, cwd, project_id = settings.landing_deploy_command, settings.landing_dir, settings.landing_vercel_project_id
            if not project_id:
                # Sin este ID la CLI crearía/usaría otro proyecto y podría pisar el blog: se exige explícitamente
                raise PipelineError("Falta LANDING_VERCEL_PROJECT_ID: la landing se despliega en un proyecto de Vercel distinto al del blog")
        else:
            command, cwd, project_id = settings.deploy_command, settings.site_dir, settings.vercel_project_id
        env = {**os.environ, "VERCEL_TOKEN": settings.vercel_token}
        if settings.vercel_org_id:
            env["VERCEL_ORG_ID"] = settings.vercel_org_id
        if project_id:
            env["VERCEL_PROJECT_ID"] = project_id
        label = "Despliegue de la landing en Vercel" if target == "landing" else "Despliegue en Vercel"
        output = run_command(command, cwd=cwd, timeout=settings.build_timeout_seconds, env=env, label=label)
        urls = [line.strip() for line in output.splitlines() if line.strip().startswith("https://")]
        return urls[-1] if urls else None
