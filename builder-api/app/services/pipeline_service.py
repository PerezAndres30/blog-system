import logging

from sqlalchemy.orm import Session

from app.core.exceptions import PipelineError
from app.core.utils import utcnow
from app.integrations.astro_builder import AstroBuilder
from app.integrations.cms_client import CmsClient
from app.integrations.landing_builder import LandingBuilder
from app.integrations.pages_deployer import PagesDeployer
from app.repositories.build_repository import BuildRepository
from app.services.landing_writer import LandingWriter
from app.services.site_writer import SiteWriter

log = logging.getLogger("builder.pipeline")


class PipelineService:
    """Ejecuta un build completo. Corre en el worker, no en la petición.

    blog    : CMS → Markdown → Astro → (GitHub Pages)
    landing : CMS → content.generated.json → build de Next.js → (GitHub Pages)
    """

    def __init__(
        self,
        builds: BuildRepository,
        cms: CmsClient,
        writer: SiteWriter,
        astro: AstroBuilder,
        deployer: PagesDeployer,
        landing_writer: LandingWriter | None = None,
        landing: LandingBuilder | None = None,
    ):
        self.builds = builds
        self.cms = cms
        self.writer = writer
        self.astro = astro
        self.deployer = deployer
        self.landing_writer = landing_writer or LandingWriter()
        self.landing = landing or LandingBuilder()

    def run(self, build_id: str) -> None:
        build = self.builds.get(build_id)
        if build is None or build.status != "queued":
            return
        build.status, build.started_at = "building", utcnow()
        self.builds.save(build)
        try:
            if build.target == "landing":
                self._run_landing(build)
            else:
                self._run_blog(build)
            build.status = "succeeded"
        except PipelineError as exc:
            build.status, build.error = "failed", str(exc)
        except Exception as exc:  # noqa: BLE001
            log.exception("Build %s: error inesperado", build_id)
            build.status, build.error = "failed", f"Error inesperado: {exc}"
        build.finished_at = utcnow()
        self.builds.save(build)


    def _run_blog(self, build) -> None:
        posts = self.cms.fetch_published()
        build.posts_rendered = self.writer.write(posts)
        self.astro.build()
        if build.deploy:
            build.status = "deploying"
            self.builds.save(build)
            build.deployment_url = self.deployer.deploy()

    def _run_landing(self, build) -> None:
        self.landing_writer.write(self.cms.fetch_landing_content())
        self.landing.build()
        if build.deploy:
            build.status = "deploying"
            self.builds.save(build)
            build.deployment_url = self.deployer.deploy(target="landing")


def make_pipeline(db: Session) -> PipelineService:
    return PipelineService(BuildRepository(db), CmsClient(), SiteWriter(), AstroBuilder(), PagesDeployer())
