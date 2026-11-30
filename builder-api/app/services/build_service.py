from app.core.exceptions import NotFoundError
from app.core.utils import utcnow
from app.models import Build
from app.repositories.build_repository import BuildRepository
from app.worker import BuildWorker


class BuildService:
    """Reglas de negocio de los builds: encolar (juntando avisos repetidos) y consultar el estado."""

    def __init__(self, builds: BuildRepository, worker: BuildWorker):
        self.builds = builds
        self.worker = worker

    def enqueue(self, *, trigger: str, post_id: int | None = None, deploy: bool = True, target: str = "blog") -> Build:
        pending = self.builds.find_queued(target)
        if pending is not None:
            # Ya hay un build de este sitio esperando turno: sirve para este aviso también (varios avisos seguidos = un build)
            if deploy and not pending.deploy:
                pending.deploy = True
                self.builds.save(pending)
            return pending
        build = self.builds.add(Build(id=self.builds.next_id(utcnow()), target=target, trigger=trigger, post_id=post_id, deploy=deploy))
        self.worker.enqueue(build.id)
        return build

    def get(self, build_id: str) -> Build:
        build = self.builds.get(build_id)
        if build is None:
            raise NotFoundError("Build no encontrado")
        return build
