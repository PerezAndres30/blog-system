# API de Contenido (CMS propio)

API REST del CMS del sistema de automatización de blogs. Python · FastAPI · SQLAlchemy · SQLite
(también funciona con PostgreSQL cambiando `DATABASE_URL`).

Es la **fuente de verdad** del contenido: guarda posts, categorías, tags y usuarios (administradores),
y avisa a la API de Orquestación (webhook) cuando un post se publica o se oculta.

## Arquitectura en capas

Cada petición atraviesa las capas en este orden:

```
Cliente ──► Controller ──► Service ──► Repository ──► Model ──► Base de datos
            (HTTP)        (reglas)     (consultas)    (tablas)
```

| Capa | Carpeta | Responsabilidad | Lo que NO hace |
|---|---|---|---|
| Controller | `app/controllers/` | Recibe la petición HTTP, valida con los schemas y llama al service | No tiene reglas de negocio ni SQL |
| Service | `app/services/` | Reglas de negocio (estados del post, qué se puede eliminar, webhooks) | No conoce HTTP ni escribe SQL |
| Repository | `app/repositories/` | Consultas y escritura en la base de datos | No decide reglas de negocio |
| Model | `app/models/` | Tablas (entidades SQLAlchemy) | — |

Piezas de apoyo: `app/schemas/` (DTOs de entrada/salida), `app/dependencies.py` (inyección y autenticación),
`app/core/` (configuración, base de datos, seguridad, errores).

```
app/
  main.py                  # app FastAPI, CORS, rutas, creación de tablas
  dependencies.py          # cableado Controller -> Service -> Repository
  cli.py                   # create-admin
  controllers/             # auth_controller, post_controller, taxonomy_controller
  services/                # auth_service, post_service, taxonomy_service, webhook_service
  repositories/            # user_repository, post_repository, taxonomy_repository
  models/                  # user, post, taxonomy
  schemas/                 # auth, post, taxonomy, common
  core/                    # config, database, security, errors, exceptions, utils
tests/                     # pruebas con pytest
```

Ejemplo, `POST /api/posts/{id}/archive`:
`post_controller.archive_post` → `PostService.archive` (cambia el estado y decide si avisar) →
`PostRepository.save` (commit) → modelo `Post`. Si el post estaba publicado, el service dispara el webhook.

Los errores de negocio (`NotFoundError`, `ConflictError`, ...) los lanza el service y `core/errors.py`
los convierte al formato de error común.

## Arranque rápido

### Sin Docker (SQLite, no necesita instalar nada más)
```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                  # Windows: copy .env.example .env
python -m app.cli create-admin --email tu@correo.com
uvicorn app.main:app --reload --port 8000
```

### Con Docker
```bash
cp .env.example .env
docker compose up --build
docker compose exec api python -m app.cli create-admin --email tu@correo.com
```

Documentación interactiva: http://localhost:8000/docs · Salud: `GET /health`

## Pruebas
```bash
pytest -q        # SQLite en memoria
```

## Endpoints

| Método | Ruta | Auth | Descripción |
|---|---|---|---|
| POST | `/auth/login` | — | `{email, password}` → JWT |
| POST | `/api/posts` | JWT | Crea un post (queda en `draft`) |
| GET | `/api/posts` | JWT o API-Key | Lista con `?status=&category=&tag=&page=&page_size=` |
| GET | `/api/posts/{id}` | JWT o API-Key | Detalle |
| PATCH | `/api/posts/{id}` | JWT | Edita campos |
| DELETE | `/api/posts/{id}` | JWT | Elimina solo borradores que nunca se publicaron (204); si no, 409 |
| POST | `/api/posts/{id}/publish` | JWT | Publica y dispara el webhook |
| POST | `/api/posts/{id}/unpublish` | JWT | Vuelve a `draft` y dispara el webhook |
| POST | `/api/posts/{id}/archive` | JWT | Archiva: lo oculta al público sin borrarlo |
| POST | `/api/posts/{id}/restore` | JWT | Saca un post archivado del archivo (vuelve a `draft`) |
| GET | `/api/posts/{id}/preview` | JWT | Previsualización en cualquier estado, con `body_html` |
| GET | `/api/posts/{id}/stats` | JWT | Visitas del post (`views`, `unique_sessions`, `last_view_at`, `daily`). El CMS consulta a la API de Métricas con su `METRICS_API_KEY`; esa clave nunca llega al navegador. 404 si el post no existe, 503 si Métricas no está configurada o no responde |
| GET/POST | `/api/categories`, `/api/tags` | JWT | Catálogos |
| GET | `/health` | — | Estado del servicio |

Reglas:
- Con `X-API-Key` (la usa la API de Orquestación) **solo se ve contenido publicado**.
- Si no mandas `slug`, se genera desde el título. Un slug repetido responde `409`.
- **No se pueden eliminar posts que ya se publicaron**: se archivan. Solo se eliminan borradores que nunca se publicaron.
- Archivar un post publicado, o editarlo, dispara el webhook para regenerar el sitio.
- Un post archivado debe restaurarse (vuelve a borrador) antes de publicarse de nuevo.

## Webhook saliente
Con `GENERATOR_URL` configurado, el CMS envía:
```
POST {GENERATOR_URL}/webhook/cms-published
X-Webhook-Secret: <WEBHOOK_SECRET>
{ "event": "post.published" | "post.unpublished", "post_id": 123, "occurred_at": "2026-11-02T21:05:00Z" }
```
En segundo plano, con 1 intento + 3 reintentos (1 s, 5 s, 20 s). Un fallo nunca rompe la respuesta.

## Errores
```json
{ "error": { "code": "VALIDATION_ERROR", "message": "Datos inválidos", "details": { "body_md": "..." } } }
```
Códigos: 400, 401, 403, 404, 409, 422, 500.

## Pendiente
- Panel de administración (interfaz): no incluido; se conecta a estas rutas con el JWT.
- Migraciones con Alembic (hoy las tablas se crean al arrancar).


## Estadísticas (conexión con la API de Métricas)
`GET /api/posts/{id}/stats` hace de intermediario: el panel pide las visitas con su JWT y el CMS llama por GraphQL a la API de Métricas
(`METRICS_URL`, `METRICS_API_KEY`). Si `METRICS_URL` está vacío el endpoint responde `503 SERVICE_UNAVAILABLE`. El código está en
`app/services/metrics_service.py` y las pruebas en `tests/test_stats.py`.


## Landing (portafolio)
El CMS administra también el contenido de la landing (Next.js): textos de la presentación, tecnologías, cursos y certificados, eventos y proyectos.
Rutas bajo `/api/landing` (lectura: cualquier usuario con sesión; escritura y publicación: **solo rol admin → 403**):

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/landing/status` | ¿Hay cambios sin publicar? |
| POST | `/api/landing/publish` | Avisa al Builder (`landing.updated`) para regenerar y desplegar la landing |
| GET | `/api/landing/content` | Contenido completo en la forma de `lib/content.ts` (JWT o `X-API-Key`; lo usa el Builder) |
| GET · PUT · PATCH | `/api/landing/profile` | Textos (PATCH cambia solo lo enviado) |
| GET · POST · PATCH · DELETE · PUT `/order` | `/api/landing/technologies` · `/credentials` · `/events` · `/projects` | CRUD y reordenamiento; `credentials` acepta `?kind=course\|certificate` |

Guardar no publica: los cambios llegan al sitio solo con `POST /api/landing/publish`. Datos iniciales: `python -m app.cli seed-landing [--force]`.
Las URL de imagen y los enlaces solo admiten esquemas seguros (se rechaza `javascript:`); los nombres/títulos no se repiten (409).
Código: `models/landing.py`, `schemas/landing.py`, `repositories/landing_repository.py`, `services/landing_service.py`, `controllers/landing_controller.py`; pruebas en `tests/test_landing.py`. Guía completa: `../LANDING.md`.

> Nota: el control de roles (403) está implementado **solo para la landing**. Los endpoints del blog (publicar, archivar, eliminar…) aceptan a cualquier usuario con sesión.
