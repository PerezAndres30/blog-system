from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./builder.db"
    webhook_secret: str = "dev-webhook-secret"
    service_api_key: str = "dev-builder-key"

    rate_limit_per_second: int = 50  # por consumidor (0 = sin límite)
    idempotency_hours: int = 24

    cms_url: str = "http://localhost:8000"
    cms_api_key: str = "dev-api-key"

    site_dir: str = "./site"
    build_command: str = "npm run build"
    build_timeout_seconds: int = 600

    # URL pública de la API de Métricas, tal como la ve el navegador del lector (https://...). Se pasa a Astro
    # como PUBLIC_METRICS_URL para que el script del blog sepa a dónde enviar las visitas. Vacío = sin métricas.
    metrics_public_url: str = ""


    # ---- Publicación en GitHub Pages: el Builder sube el sitio compilado a una rama (gh-pages) de cada repositorio
    github_token: str = ""  # token con permiso «Contents: Read and write» sobre los repos de salida. Vacío = construir sin publicar
    github_base_url: str = "https://github.com"  # las pruebas usan file:// con repositorios locales
    pages_branch: str = "gh-pages"  # rama de salida: NUNCA main/master (se reescribe entera en cada publicación)
    blog_pages_repo: str = ""  # «usuario/blog»
    blog_pages_url: str = ""  # opcional: dominio propio (https://blog.midominio.com). Vacío = se deduce del repositorio
    blog_output_dir: str = "dist"  # carpeta que se publica (relativa a site_dir)
    landing_pages_repo: str = ""  # «usuario/usuario.github.io» (sitio en la raíz) o «usuario/landing» (en /landing)
    landing_pages_url: str = ""
    git_author_name: str = "Blog Builder"
    git_author_email: str = "builder@users.noreply.github.com"

    # ---- Landing (portafolio en Next.js). El CMS la publica con POST /api/landing/publish -> webhook "landing.updated"
    landing_dir: str = "../landing"
    landing_output_dir: str = "out"  # carpeta que se publica (relativa a landing_dir)
    landing_content_file: str = "lib/content.generated.json"  # relativo a landing_dir; lib/content.ts lo importa
    landing_build_command: str = "npm run build"  # genera <landing>/out (next.config.ts: output "export")

    # "thread": un hilo procesa la cola de builds · "inline": se ejecutan al instante (pruebas)
    worker_mode: str = "thread"


settings = Settings()
