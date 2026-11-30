import json
import os
from pathlib import Path

from app.core.config import settings
from app.core.exceptions import PipelineError

REQUIRED = ("site", "nav", "hero", "skillsSection", "skills", "projectsSection", "projects", "eventsSection", "events", "certsSection", "certifications")


class LandingWriter:
    """Guarda el contenido del CMS en <landing>/lib/content.generated.json, que lib/content.ts importa."""

    def write(self, content: dict) -> int:
        missing = [k for k in REQUIRED if k not in content]
        if missing:
            raise PipelineError(f"El contenido de la landing viene incompleto (faltan: {', '.join(missing)})")
        root = Path(settings.landing_dir)
        if not (root / "package.json").exists():
            raise PipelineError(f"No existe el proyecto de la landing en '{settings.landing_dir}' (falta package.json)")
        target = root / settings.landing_content_file
        content_ts = target.parent / "content.ts"
        # Si content.ts no lee el JSON, el cambio no llegaría nunca al sitio: mejor fallar con un mensaje claro
        if content_ts.exists() and target.stem not in content_ts.read_text(encoding="utf-8"):
            raise PipelineError("La landing no está conectada al CMS: lib/content.ts debe importar content.generated.json (aplica landing-patch/)")
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, target)  # reemplazo atómico: nunca queda un JSON a medias
        return sum(len(content[k]) for k in ("skills", "projects", "events", "certifications"))
