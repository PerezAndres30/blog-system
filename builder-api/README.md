# API de Orquestación (Builder)

Recibe el aviso del CMS, lee los posts publicados, genera el sitio con **Astro** y lo publica en **GitHub Pages**.
Python · FastAPI · SQLAlchemy · SQLite (solo guarda el historial de builds).

## Qué hace un build

```
CMS avisa ──► POST /webhook/cms-published ──► 202 {build_id}
                       │ (cola, un build a la vez)
                       ▼
   1. GET /api/posts?status=published   (API de Contenido, con X-API-Key)
   2. Escribe un .md con front matter por post en  <SITE_DIR>/src/content/posts/
   3. Ejecuta  npm run build            (Astro → <SITE_DIR>/dist)
   4. Sube dist/ a la rama gh-pages    (si el build lo pide y hay GITHUB_TOKEN)
```
Estados: `queued → building → deploying → succeeded | failed`. Si falla, `error` trae el motivo y las últimas líneas del log.
Si llegan varios webhooks seguidos mientras hay un build esperando turno, se **juntan en un solo build**.

## Arquitectura en capas

```
Cliente ──► Controller ──► Service ──► Repository ──► Model ──► SQLite
                              └──► Integrations (CMS, Astro, git)
```

| Capa | Carpeta | Responsabilidad |
|---|---|---|
| Controller | `app/controllers/` | Recibe HTTP, valida con schemas, llama al service |
| Service | `app/services/` | Reglas: encolar/juntar builds, pipeline, escribir el Markdown |
| Repository | `app/repositories/` | Consultas de la tabla `builds` |
| Model | `app/models/` | Entidad `Build` |
| Integrations | `app/integrations/` | Contacto con el exterior: CMS (HTTP), Astro, Next.js y git (consola) |

Apoyo: `schemas/` (DTOs), `dependencies.py` (inyección y autenticación), `worker.py` (cola con un hilo), `core/` (config, BD, errores).

```
app/
  main.py                      # app, arranque del worker y recuperación tras reinicio
  dependencies.py
  worker.py
  controllers/                 # webhook_controller, build_controller
  services/                    # build_service, pipeline_service, site_writer
  repositories/                # build_repository
  models/                      # build
  integrations/                # cms_client, astro_builder, landing_builder, pages_deployer, command_runner
  schemas/                     # build
  core/                        # config, database, errors, exceptions, utils
tests/
```

## Endpoints

| Método | Ruta | Auth | Descripción |
|---|---|---|---|
| POST | `/webhook/cms-published` | `X-Webhook-Secret` | Encola un build (202) |
| POST | `/build/start` | `X-API-Key` | Build manual. `deploy: false` solo construye, sin desplegar |
| GET | `/build/{build_id}` | `X-API-Key` | Estado del build |
| GET | `/health` | — | Estado del servicio |

```jsonc
// POST /webhook/cms-published   (lo envía el CMS)
{ "event": "post.published", "post_id": 123, "occurred_at": "2026-11-02T21:05:00Z" }   // o post.unpublished
// 202
{ "build_id": "b_20261102_001", "status": "queued" }

// POST /build/start
{ "trigger": "manual", "post_id": null, "deploy": true }

// GET /build/b_20261102_001
{ "build_id": "b_20261102_001", "status": "succeeded", "trigger": "webhook", "posts_rendered": 12,
  "started_at": "...", "finished_at": "...", "deployment_url": "https://usuario.github.io/blog/", "error": null }
```

## Arranque

1. Necesitas **Node.js** (para Astro y Next.js), **git** y un proyecto Astro en `SITE_DIR` (carpeta con `package.json`).
2. Configura:
```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                  # Windows: copy .env.example .env
uvicorn app.main:app --reload --port 8001
```
3. En el **CMS** configura `GENERATOR_URL=http://localhost:8001` y que su `WEBHOOK_SECRET` sea igual al de este servicio.
   El `CMS_API_KEY` de aquí debe ser igual al `SERVICE_API_KEY` del CMS.

Prueba sin CMS: `POST /build/start` con `X-API-Key` desde http://localhost:8001/docs.
Sin `GITHUB_TOKEN` la publicación se omite (el build termina `succeeded` con `deployment_url: null`).

## El proyecto Astro (`SITE_DIR`)

El Builder escribe los posts en `src/content/posts/*.md` con este front matter, que Astro puede validar con una *content collection*
(`src/content/config.ts`):

```ts
import { defineCollection, z } from 'astro:content';

const posts = defineCollection({
  type: 'content',
  schema: z.object({
    post_id: z.number(),
    title: z.string(),
    slug: z.string(),
    date: z.coerce.date(),
    updated: z.coerce.date().optional(),
    excerpt: z.string().default(''),
    cover: z.string().nullable().optional(),
    categories: z.array(z.string()).default([]),
    tags: z.array(z.string()).default([]),
  }),
});

export const collections = { posts };
```
El script de métricas va en el layout del post y usa `post_id` del front matter (ya está hecho en la carpeta `site/` del proyecto unificado).
Antes de cada build se borran los `.md` anteriores **y la caché de Astro** (`.astro/` y `node_modules/.astro/`): Astro 5 no elimina de su caché
los posts borrados, y sin esa limpieza un post despublicado seguiría saliendo en el sitio.

### Conexión con la API de Métricas
`METRICS_PUBLIC_URL` (la URL de Métricas tal como la ve el *navegador*, con `https://` en producción) se pasa al build de Astro como
`PUBLIC_METRICS_URL`; el script del post la usa para enviar la visita. Si está vacía, el blog se genera sin enviar visitas.

### Node.js
Astro 5 necesita Node 18.20.8+, 20.3+ o 22. El `nodejs` de Debian/Ubuntu es 18.19 y **no sirve**: usa Node 20 o superior
(el `Dockerfile` de este proyecto ya parte de `node:20`).

## Pruebas
```bash
pytest -q       # usa fakes para el CMS y los comandos, y git de verdad contra repositorios locales para la publicación
```

## Seguridad
- Los comandos de `BUILD_COMMAND` y `DEPLOY_COMMAND` salen solo de la configuración (nunca de una petición).
- Los slugs se validan antes de escribir archivos (evita rutas como `../../`).
- El token de GitHub viaja en una cabecera HTTP por variable de entorno: no queda en la URL del remoto, en la línea de comandos ni en los mensajes de error (se reemplaza por `***`).

## Pendiente
- Vista previa antes de "Subir": hoy `POST /build/start` con `deploy: false` construye sin desplegar; el despliegue posterior es otro build con `deploy: true`.
- Migraciones con Alembic (las tablas se crean al arrancar).


## Publicación en GitHub Pages
Tras compilar, `PagesDeployer` sube la carpeta compilada (`dist/` del blog, `out/` de la landing) a la rama `PAGES_BRANCH` (por defecto `gh-pages`) del repositorio indicado:

- La rama se **reescribe entera** en cada publicación (un solo commit, `git push --force`): es un artefacto, no código. Por eso se **rechaza** una rama como `main`/`master`.
- Agrega `.nojekyll` (sin él GitHub Pages ignora las carpetas que empiezan con «_», como `_astro` y `_next`) y, si usas dominio propio, `CNAME`.
- **Ruta base:** se calcula del repositorio. `usuario/blog` → `https://usuario.github.io/blog/` (base `/blog`); `usuario/usuario.github.io` → raíz. Se pasa a Astro (`PUBLIC_SITE_URL`, `PUBLIC_BASE_PATH`) y a Next (`NEXT_PUBLIC_BASE_PATH`) al compilar.
- El blog y la landing **no pueden compartir repositorio** (uno borraría al otro).
- Variables: `GITHUB_TOKEN`, `PAGES_BRANCH`, `BLOG_PAGES_REPO`, `BLOG_PAGES_URL`, `LANDING_PAGES_REPO`, `LANDING_PAGES_URL`, `GIT_AUTHOR_NAME`, `GIT_AUTHOR_EMAIL`. `GITHUB_BASE_URL` solo se cambia en pruebas (`file://…`).

## Builds de la landing (`target = "landing"`)
Además del blog, el Builder genera la landing (Next.js, exportación estática) cuando el CMS avisa con el evento **`landing.updated`** (que no lleva `post_id`) o con `POST /build/start {"target": "landing"}`:

1. Descarga `GET {CMS_URL}/api/landing/content` (con `CMS_API_KEY`).
2. Escribe `<LANDING_DIR>/lib/content.generated.json` de forma atómica (falla con un mensaje claro si el contenido viene incompleto o si `lib/content.ts` no importa ese JSON).
3. Ejecuta `LANDING_BUILD_COMMAND` (por defecto `npm run build`), que genera `<LANDING_DIR>/out`.
4. Publica `out/` en la rama `gh-pages` de `LANDING_PAGES_REPO`.

Cada sitio tiene su propia cola: varios avisos seguidos de la landing se juntan en un build, sin mezclarse con los del blog. La tabla `builds` ganó la columna `target`; si ya tenías un `builder.db`, se agrega sola al arrancar. Pruebas: `tests/test_landing_build.py` y `tests/test_pages_deployer.py`.
