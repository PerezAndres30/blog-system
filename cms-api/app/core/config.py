from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # SQLite por defecto. Para PostgreSQL: postgresql+psycopg://usuario:clave@host:5432/cms
    database_url: str = "sqlite:///./cms.db"
    jwt_secret: str = "dev-secret-change-me-dev-secret-change-me"
    jwt_expire_minutes: int = 480
    service_api_key: str = "dev-api-key"
    generator_url: str = ""
    webhook_secret: str = "dev-webhook-secret"
    # Esperas (segundos) entre reintentos del webhook: 1 intento + 3 reintentos
    webhook_retry_delays: list[float] = [1, 5, 20]
    # API de Métricas (para GET /api/posts/{id}/stats). Vacío = estadísticas desactivadas (responde 503).
    metrics_url: str = ""  # p. ej. http://localhost:8002/graphql
    metrics_api_key: str = ""
    metrics_timeout_seconds: float = 5
    # Límite de tráfico por consumidor (0 = sin límite) y de intentos de inicio de sesión por IP
    rate_limit_per_second: int = 50
    login_rate_per_min: int = 10
    # Cuánto tiempo se recuerda una Idempotency-Key
    idempotency_hours: int = 24
    cors_origins: str = "http://localhost:3000,http://localhost:5173"


settings = Settings()
