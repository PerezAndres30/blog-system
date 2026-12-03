# Sistema de automatización de blogs

Tres APIs + un sitio estático, todo conectado:

```
Administrador ─▶ CMS API :8000 ──webhook──▶ Builder API :8001 ──astro build──▶ sitio ─▶ GitHub Pages (rama gh-pages)
                    │  ▲                                                          │
                    │  └─ GET /api/posts/{id}/stats ─┐                            │ el navegador envía la visita
                    ▼                                 │                            ▼
              PostgreSQL (RDS)            Métricas API :8002 (GraphQL + MongoDB) ◀┘
```

| Carpeta | Qué es |
|---|---|
| `cms-api/` | API de Contenido (tu proyecto) + endpoint nuevo `GET /api/posts/{id}/stats` |
| `builder-api/` | API de Orquestación/Builder (tu proyecto) + `METRICS_PUBLIC_URL`, limpieza de caché de Astro y Dockerfile con Node 20 |
| `metrics-api/` | API de Métricas (GraphQL + MongoDB), con la misma arquitectura en capas que las otras dos |
| `landing/` | Tu landing/portafolio (Next.js 16) con su contenido administrado desde el CMS → [`LANDING.md`](LANDING.md) |
| `site/` | Blog en Astro 5 (estático, listo para GitHub Pages) con el script que envía las visitas, ajustado al front matter de tu Builder |
| `e2e/` | Prueba completa automática |
| `deploy/` | Docker Compose de producción, Caddy (HTTPS) y scripts para AWS |
| `docker-compose.yml` | Ensayo local de todo en contenedores |

📖 **Guías**
- [`LANDING.md`](LANDING.md): cómo administrar tu landing (textos, tecnologías, cursos, certificados, eventos) desde el CMS.
- [`PROBAR.md`](PROBAR.md): cómo probarlo (automático y manual).
- [`DESPLEGAR_AWS.md`](DESPLEGAR_AWS.md): cómo desplegar las 3 APIs en AWS (para estudiantes).

## Condiciones de operación

| Condición | Dónde | Detalle |
|---|---|---|
| `Idempotency-Key` (opcional) | `POST /api/posts` y `POST /build/start` | Con la misma clave, durante 24 h se devuelve el resultado original. Otros datos: `422`; petición en curso: `409` |
| Límite de tráfico | Las tres APIs | 50 peticiones por segundo por IP: `429` con `Retry-After` (`/health` queda fuera) |
| Límite de login | CMS | 10 intentos por minuto por IP (`LOGIN_RATE_PER_MIN`) |
| Datos en logs | CMS y Builder | Correos enmascarados y sin parámetros SQL |
| Retención de visitas | Métricas | `VIEW_RETENTION_DAYS` (0 = conservar todo) |

Los límites son por proceso (en memoria).

## Qué se cambió respecto a tus proyectos originales

**CMS** — nuevo `GET /api/posts/{id}/stats` (JWT) que consulta a Métricas desde el servidor, con su servicio `metrics_service.py`, error `503` y 9 pruebas; variables `METRICS_URL` y `METRICS_API_KEY`; `.env.example` listo para pruebas locales.

**Builder** — `METRICS_PUBLIC_URL` se pasa a Astro como `PUBLIC_METRICS_URL`; se **borra la caché de Astro** antes de cada build (sin esto, un post despublicado seguía en el sitio); `Dockerfile` con Node 20 y el sitio incluido (el `nodejs` de Debian es 18.19 y Astro 5 no corre con él); 3 pruebas nuevas.

**Métricas** — reorganizada en capas (`graphql/`, `services/`, `repositories/`, `schemas/`, `core/`), igual que el CMS y el Builder; `daily` sin argumentos (como tu documento); lectura de `.env`; 11 pruebas nuevas de las reglas.

**Sitio** — esquema de contenido con los campos de tu `SiteWriter` (`date`, `updated`, `cover`).

**Landing administrable** — el CMS administra la landing: `/api/landing/profile` (textos), `/technologies`, `/credentials` (cursos y certificados), `/events` y `/projects`, con orden, validaciones de seguridad, rol admin para escribir, y publicación explícita (`POST /api/landing/publish`). El Builder aprendió un segundo tipo de build (`landing`): descarga `GET /api/landing/content`, escribe `landing/lib/content.generated.json`, compila Next.js (exportación estática) y publica el resultado. Detalles en [`LANDING.md`](LANDING.md).

**Publicación en GitHub Pages** (nuevo) — los sitios estáticos (blog y landing) ya no van a Vercel: el Builder sube el sitio compilado a la rama `gh-pages` de un repositorio por sitio, con `.nojekyll`, ruta base calculada del repositorio, `CNAME` si hay dominio propio, y un token que nunca queda en logs ni en la URL. Blog y landing deben usar repositorios distintos, y `main` se rechaza como rama de salida. El **panel del CMS** (cuando exista) irá en Vercel y las **tres APIs** siguen en AWS. Ver `DESPLEGAR_AWS.md`, paso 3.

Resultados: CMS 60 pruebas · Builder 51 · Métricas 25 · prueba completa del blog `e2e/run_e2e.py` (SQLite y PostgreSQL 16) · prueba completa de la landing `e2e/run_e2e_landing.py` (con `next build` real).
