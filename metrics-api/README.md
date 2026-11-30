# API de Métricas (GraphQL) · puerto 8002

FastAPI + Strawberry (GraphQL) + MongoDB. Registra las visitas que envía el sitio estático y las expone al panel del CMS.
Un documento por visita en la colección `views`: `{post_id, session_id, event, created_at}`. `post_id` es una referencia lógica al post del CMS (sin llave foránea).

## Arquitectura en capas

Misma organización que el CMS y el Builder. Cada petición atraviesa las capas en este orden:

```
Cliente ──► GraphQL (resolver) ──► Service ──► Repository ──► MongoDB
            (traduce HTTP/GraphQL)  (reglas)    (agregaciones)
```

| Capa | Carpeta | Responsabilidad | Lo que NO hace |
|---|---|---|---|
| GraphQL (equivale a *controllers*) | `app/graphql/` | Define el esquema, valida permisos (`X-API-Key`), llama al service y traduce los errores a HTTP | No tiene reglas de negocio ni consultas a Mongo |
| Service | `app/services/` | Reglas: límite por IP, validación, bots, una visita por sesión, ceros si no hay visitas | No conoce GraphQL ni escribe consultas |
| Repository | `app/repositories/` | Consultas y agregaciones de MongoDB | No decide reglas de negocio |
| Schemas | `app/schemas/` | DTOs que devuelven los services (independientes de GraphQL) | — |

Piezas de apoyo: `app/dependencies.py` (cableado Resolver → Service → Repository) y `app/core/`
(configuración, conexión a Mongo, límite de tráfico, errores de negocio, utilidades).

```
app/
  main.py                  # app FastAPI, CORS, ruta /graphql, /health
  dependencies.py          # inyección de repositorios y services
  graphql/                 # schema (Query, Mutation), types, permissions, context
  services/                # track_service, stats_service
  repositories/            # view_repository
  schemas/                 # stats (DTOs)
  core/                    # config, database, rate_limit, exceptions, errors, utils
tests/                     # test_metrics.py (HTTP), test_services.py (reglas sin HTTP ni Mongo)
```

Ejemplo, `mutation track`: `graphql/schema.Mutation.track` → `TrackService.track` (límite, validación, bots, duplicados) →
`ViewRepository.add` (insert en Mongo). Si una regla falla, el service lanza un error de negocio (`ValidationError`, `RateLimitedError`)
y `core/errors.py` lo convierte en el código HTTP (400, 429) y en `errors[].extensions.code`.

## Esquema (el de tu documento)
```graphql
type Query {
  postStats(postId: Int!): PostStats
  ranking(limit: Int = 10): [PostStats!]!
}
type Mutation {
  track(postId: Int!, sessionId: String!, event: String = "view"): TrackResult!
}
type PostStats { postId: Int!  views: Int!  uniqueSessions: Int!  lastViewAt: String  daily: [DailyViews!]! }
type DailyViews { date: String!  views: Int! }
type TrackResult { accepted: Boolean! }
```
Endpoint único: `POST /graphql`. También `GET /health`.

| Operación | Auth | Notas |
|---|---|---|
| `track` | Pública (CORS al dominio del blog) | `accepted: false` si es un bot, o la misma sesión + post dentro de 30 min |
| `postStats` | `X-API-Key` | Sin visitas devuelve ceros y `daily: []`. `daily` abarca los últimos 30 días (`DAILY_DAYS`) |
| `ranking` | `X-API-Key` | Orden por visitas desc; `limit` entre 1 y 100 |

### Respuestas de error (HTTP)
- **400** validación en `track`: `postId` ≤ 0, `sessionId` que no sea UUID, `event` distinto de `view`; o `limit` fuera de rango. `extensions.code = "VALIDATION_ERROR"`.
- **401** falta o es incorrecta la `X-API-Key` en una query.
- **429** más de 30 `track` por minuto desde la misma IP (`TRACK_RATE_PER_MIN`), con cabecera `Retry-After`.

> CORS evita que otros sitios llamen desde un navegador, pero **no es seguridad** (con `curl` se puede llamar igual). La defensa real es el límite por IP, la validación y el filtro de bots.

## Ejemplos
```bash
# Lo que envía el script del blog (sessionId = UUID de la pestaña)
curl -s localhost:8002/graphql -H 'content-type: application/json' -H 'origin: https://TU_USUARIO.github.io' \
  -d '{"query":"mutation { track(postId: 123, sessionId: \"3f6c1b8e-7d2a-4c59-9e0a-5b1d2c8f4a11\") { accepted } }"}'

# Lo que consulta el panel del CMS
curl -s localhost:8002/graphql -H 'content-type: application/json' -H 'X-API-Key: TU_API_KEY' \
  -d '{"query":"{ postStats(postId: 123) { views uniqueSessions lastViewAt daily { date views } } }"}'

curl -s localhost:8002/graphql -H 'content-type: application/json' -H 'X-API-Key: TU_API_KEY' \
  -d '{"query":"{ ranking(limit: 5) { postId views } }"}'
```
GraphQL calcula solo lo que pides: si no incluyes `daily`, esa consulta a Mongo no se ejecuta.

### Script del blog (Astro)
```js
fetch(METRICS_URL, { method: 'POST', headers: { 'Content-Type': 'application/json' }, keepalive: true,
  body: JSON.stringify({ query: 'mutation($p:Int!,$s:String!){ track(postId:$p, sessionId:$s){ accepted } }',
                         variables: { p: POST_ID, s: sessionStorage.getItem('sid') } }) });
```

## Ejecutar
```bash
cp .env.example .env
docker compose up --build            # API + MongoDB
# o sin Docker:
pip install -r requirements.txt && uvicorn app.main:app --port 8002     # necesita MONGO_URL
```
GraphiQL (explorador) en http://localhost:8002/graphql con `GRAPHQL_IDE=true` (solo desarrollo).

## Pruebas
```bash
pip install -r requirements-dev.txt && pytest              # 25 pruebas: 14 por HTTP con MongoDB simulado (mongomock) y 11 de las reglas (services)
python tests/run_with_mongomock.py                         # levanta la API sin MongoDB real, para probar a mano
```

## Variables
| Variable | Por defecto | Para qué |
|---|---|---|
| `MONGO_URL` / `MONGO_DB` | `mongodb://localhost:27017` / `metrics` | Conexión |
| `METRICS_API_KEY` | (cámbiala) | Protege `postStats` y `ranking` |
| `BLOG_ORIGINS` | `http://localhost:4321` | Dominios permitidos por CORS |
| `TRACK_RATE_PER_MIN` | 30 | Límite por IP |
| `DEDUP_MINUTES` | 30 | Una visita por sesión y post |
| `DAILY_DAYS` | 30 | Ventana del campo `daily` |
| `GRAPHQL_IDE` | false | GraphiQL |

## Notas
- El límite por IP está en memoria (por proceso); con varias réplicas conviene Redis o un WAF / API Gateway. Detrás de un proxy, la IP se toma de `X-Forwarded-For`: asegúrate de que solo tu proxy pueda poner esa cabecera.
- Los índices se crean al arrancar: `(post_id, created_at)` y `(post_id, session_id, created_at)`.
- Probada con MongoDB simulado y con la API real levantada por HTTP; no se probó contra un MongoDB real. En DocumentDB revisa la compatibilidad de `$dateToString` y las agregaciones.
