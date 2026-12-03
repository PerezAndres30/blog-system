import os
from pathlib import Path


def _load_dotenv(path: Path) -> None:
    """Lee KEY=VALOR de un archivo .env (si existe). Las variables de entorno reales tienen prioridad."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


_load_dotenv(Path(os.getenv("ENV_FILE", ".env")))


class Settings:
    mongo_url: str = os.getenv("MONGO_URL", "mongodb://localhost:27017")
    mongo_db: str = os.getenv("MONGO_DB", "metrics")

    # API-Key para las queries (la usa el panel del CMS)
    api_key: str = os.getenv("METRICS_API_KEY", "cambia-la-api-key-de-metricas")

    # Dominio(s) del blog autorizados por CORS para la mutation track (separados por comas)
    blog_origins: list = [o for o in os.getenv("BLOG_ORIGINS", "http://localhost:4321").split(",") if o]

    # Cuántos días hacia atrás abarca el campo `daily`
    daily_days: int = int(os.getenv("DAILY_DAYS", "30"))

    # Protección de la mutation track (es pública)
    track_rate_per_min: int = int(os.getenv("TRACK_RATE_PER_MIN", "30"))   # por IP
    dedup_minutes: int = int(os.getenv("DEDUP_MINUTES", "30"))             # misma sesión + post
    rate_limit_per_second: int = int(os.getenv("RATE_LIMIT_PER_SECOND", "50"))  # todo el servicio, por IP
    # Días que se conserva cada visita; MongoDB borra las más antiguas. 0 = conservar todo
    retention_days: int = int(os.getenv("VIEW_RETENTION_DAYS") or "0")
    graphql_ide: bool = os.getenv("GRAPHQL_IDE", "false").lower() == "true"  # GraphiQL solo en desarrollo


settings = Settings()
