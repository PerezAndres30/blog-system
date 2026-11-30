import logging
import queue
import threading
from collections.abc import Callable

log = logging.getLogger("builder.worker")


class BuildWorker:
    """Cola de builds. Un solo hilo los procesa uno por uno (o al instante en modo 'inline', para pruebas)."""

    def __init__(self, process: Callable[[str], None], inline: bool = False):
        self.process = process
        self.inline = inline
        self._queue: queue.Queue[str | None] = queue.Queue()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self.inline or self._thread:
            return
        self._thread = threading.Thread(target=self._loop, name="build-worker", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self._thread:
            self._queue.put(None)
            self._thread.join(timeout=5)
            self._thread = None

    def enqueue(self, build_id: str) -> None:
        if self.inline:
            self._run(build_id)
        else:
            self._queue.put(build_id)

    def _loop(self) -> None:
        while True:
            build_id = self._queue.get()
            if build_id is None:
                return
            self._run(build_id)

    def _run(self, build_id: str) -> None:
        try:
            self.process(build_id)
        except Exception:  # noqa: BLE001
            log.exception("El worker falló procesando %s", build_id)
