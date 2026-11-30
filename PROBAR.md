# Cómo probar el sistema de blogs

Esta guía te lleva de lo más fácil a lo más completo. Hazla en orden: si un nivel falla, **no pases al siguiente**.

| Nivel | Qué compruebas | Tiempo | Necesitas |
|---|---|---|---|
| 1. Pruebas automáticas | Que cada API funciona por separado | 2 min | Python |
| 2. Prueba completa automática | Que las 3 APIs + el sitio funcionan juntos | 3 min | Python + Node |
| 3. Prueba manual | Ver con tus ojos cómo se publica un post y se cuenta una visita | 20 min | Python + Node |
| 4. Docker Compose (opcional) | Que todo arranca en contenedores, como en AWS | 15 min | Docker |

## Qué hay en el proyecto

```
Administrador ─▶ CMS API :8000 ──webhook──▶ Builder API :8001 ──npm run build──▶ sitio estático (Astro)
                    │  ▲                       │  lee posts publicados del CMS            │
                    │  └── GET .../stats ──┐   └─▶ publica el sitio en GitHub Pages      │ el navegador del lector
                    ▼                      │                                              ▼ envía la visita
              Base de datos        Métricas API :8002 (GraphQL + MongoDB) ◀──────────────┘
```

| Carpeta | Qué es | Puerto |
|---|---|---|
| `cms-api/` | API de Contenido: posts, categorías, tags, usuarios | 8000 |
| `builder-api/` | Recibe el webhook, genera el sitio con Astro y lo despliega | 8001 |
| `metrics-api/` | Cuenta las visitas (GraphQL) | 8002 |
| `site/` | El blog (proyecto Astro) con el script que envía las visitas | 4321 (vista previa) |
| `landing/` | Tu landing/portafolio (Next.js), cuyo contenido administra el CMS (ver [`LANDING.md`](LANDING.md)) | 3000 (`npm run dev`) |
| `e2e/` | Prueba completa automática | — |

Cada API tiene su documentación interactiva: http://localhost:8000/docs (CMS) · http://localhost:8001/docs (Builder) · http://localhost:8002/graphql (Métricas, explorador GraphiQL).

---

## 0. Requisitos

- **Python 3.12** o superior → `python --version`
- **Node.js 20** o superior → `node --version` (Astro 5 **no** funciona con Node 18.19, el que traen algunos Linux)
- Opcional: Docker (nivel 4) y PostgreSQL (nivel 2 avanzado).

Crea un entorno virtual **una sola vez** en la raíz del proyecto e instala todo:

```bash
# Linux / macOS / Git Bash
python -m venv .venv
source .venv/bin/activate

# Windows PowerShell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

```bash
pip install -r cms-api/requirements.txt -r builder-api/requirements.txt -r metrics-api/requirements.txt -r requirements-dev.txt
cd site && npm ci && cd ..
cd landing && npm ci && cd ..
```

> Si PowerShell no te deja activar el entorno: `Set-ExecutionPolicy -Scope Process Bypass` y vuelve a intentarlo.

---

## Nivel 1 · Pruebas automáticas de cada API

Las tres APIs usan un paquete llamado `app`, así que **cada una se prueba desde su propia carpeta**:

```bash
cd cms-api      && pytest -q && cd ..
cd builder-api  && pytest -q && cd ..
cd metrics-api  && pytest -q && cd ..
```

✅ **Resultado esperado**

| API | Resultado |
|---|---|
| CMS | `60 passed` |
| Builder | `51 passed` |
| Métricas | `25 passed` |

(Las pruebas del CMS tardan unos 15 s porque cifran contraseñas. Un `warning` de `httpx` es normal.)

Qué cubren, a grandes rasgos: la **landing** (textos, tecnologías, cursos y certificados, eventos y proyectos: permisos, validaciones, orden, exportación y publicación), login y permisos, ciclo de vida de un post (borrador → publicado → archivado), el webhook y su secreto, que varios avisos seguidos se junten en un solo build, que un post despublicado desaparezca del sitio, el límite de 30 visitas por minuto, y que el CMS pueda pedir estadísticas a Métricas sin exponer la clave.

---

## Nivel 2 · Prueba completa automática

Arranca **las 3 APIs de verdad** (procesos reales), publica un post, deja que Astro construya el sitio, simula la visita de un lector y comprueba todo el recorrido:

```bash
python e2e/run_e2e.py
```

✅ **Resultado esperado** (tarda 1–2 minutos por los builds de Astro)

```
→ Las 3 APIs arrancaron
→ Crear post (borrador)
   ✔ un borrador NO está en el sitio
→ Publicar → webhook → Builder → Astro
   ✔ HTML generado con el Markdown renderizado
   ✔ publicado en la rama gh-pages: tiene .nojekyll y los enlaces llevan la ruta base /blog/
   ✔ el script del post apunta a Métricas (...) con postId=1
→ El lector abre el post: el navegador envía la visita a Métricas
   ✔ visita aceptada · repetida de la misma sesión ignorada · otra sesión aceptada
→ El panel pide las estadísticas AL CMS ...
   ✔ GET /api/posts/1/stats → {'post_id': 1, 'views': 2, ...}
→ Editar el post publicado → rebuild
→ Despublicar → el post sale del sitio (y de la caché de Astro)
→ Seguridad
✅ E2E COMPLETO: CMS → Builder → Astro → Métricas → CMS (/stats)
```

Si falla, el script dice en qué paso. Los logs de cada API quedan en `/tmp/e2e_cms-api.log`, `/tmp/e2e_builder-api.log` y `/tmp/e2e_metrics-api.log` (en Windows revisa la carpeta temporal).

**Variante con PostgreSQL** (así funcionará el CMS en AWS con RDS). Con un PostgreSQL local con base `cms` y usuario `cms`:

```bash
E2E_DATABASE_URL=postgresql+psycopg://cms:cms@localhost:5432/cms python e2e/run_e2e.py
```

> ⚠️ Esa variante **borra** el contenido de la base indicada. Úsala solo con una base de pruebas.

### Prueba completa de la landing

Edita la landing en el CMS, publica, y comprueba que el Builder la compila con **Next.js de verdad** y la sube a la rama `gh-pages` de un repositorio git local que simula GitHub (tarda ~1 minuto por el `next build`):

```bash
python e2e/run_e2e_landing.py
```

✅ **Resultado esperado**
```
→ Editar la landing en el CMS: textos, tecnologías, certificados y eventos
   ✔ tecnología eliminada: Java
   ✔ tecnología agregada: Docker (total 8)
   ✔ guardar NO toca el sitio (el JSON de la landing sigue igual)
→ Publicar → webhook → Builder → content.generated.json → next build
   ✔ la rama gh-pages tiene la landing con el texto nuevo, la tecnología, el certificado y el evento
   ✔ lleva .nojekyll (sin él GitHub Pages ignoraría la carpeta _next)
   ✔ rutas base correctas: scripts, estilos e imágenes empiezan con /mi-landing/
   ✔ la tecnología eliminada (Java) ya no aparece
→ Seguridad
✅ E2E LANDING COMPLETO: CMS → publicar → Builder → Next.js
```
(Al terminar deja `landing/` como estaba. Con `E2E_DATABASE_URL=postgresql+psycopg://…` usa PostgreSQL.)

---

## Nivel 3 · Prueba manual paso a paso

Aquí tú eres el administrador y el lector. Necesitas **4 terminales** abiertas en la raíz del proyecto, todas con el entorno virtual activado (`source .venv/bin/activate`).

### Paso 1 · Configura los 3 archivos `.env`

Los `.env.example` ya traen valores **listos para pruebas locales** (las claves coinciden entre servicios). Solo cópialos:

```bash
cp cms-api/.env.example cms-api/.env
cp builder-api/.env.example builder-api/.env
cp metrics-api/.env.example metrics-api/.env
```
(Windows PowerShell: `Copy-Item cms-api\.env.example cms-api\.env`, y lo mismo con los otros dos.)

Para que entiendas qué conecta a quién, estas claves **deben ser iguales** en ambos lados:

| Valor | En el CMS | En el otro servicio |
|---|---|---|
| Clave para leer posts | `SERVICE_API_KEY` | Builder: `CMS_API_KEY` |
| Secreto del webhook | `WEBHOOK_SECRET` | Builder: `WEBHOOK_SECRET` |
| Clave de estadísticas | `METRICS_API_KEY` | Métricas: `METRICS_API_KEY` |

Si cambias una y no la otra verás errores **401** (ver "Problemas comunes").

### Paso 2 · Arranca los servicios

**Terminal 1 · Métricas** (usa una MongoDB simulada en memoria, no instalas nada; los datos se pierden al cerrarla)
```bash
cd metrics-api
python tests/run_with_mongomock.py
```
> Con MongoDB real: `docker run -d -p 27017:27017 mongo:7` y luego `uvicorn app.main:app --port 8002`.

**Terminal 2 · CMS** (crea tu usuario administrador y arranca)
```bash
cd cms-api
python -m app.cli create-admin --email admin@test.com --password secreto123
python -m uvicorn app.main:app --port 8000
```

**Terminal 3 · Builder**
```bash
cd builder-api
python -m uvicorn app.main:app --port 8001
```

✅ En una terminal nueva comprueba que las tres responden:
```bash
curl localhost:8000/health   # {"status":"ok"}
curl localhost:8001/health   # {"status":"ok"}
curl localhost:8002/health   # {"status":"ok"}
```

### Paso 3 · Inicia sesión y crea un post

**Opción fácil (recomendada en Windows):** abre http://localhost:8000/docs.
1. Despliega `POST /auth/login` → **Try it out** → pega `{"email":"admin@test.com","password":"secreto123"}` → **Execute**.
2. Copia el valor de `access_token` de la respuesta.
3. En cada endpoint que pida login, escribe en el campo **authorization**: `Bearer ` (con espacio) seguido del token.

**Opción terminal** (Linux, macOS, Git Bash):
```bash
TOKEN=$(curl -s localhost:8000/auth/login -H 'content-type: application/json' \
  -d '{"email":"admin@test.com","password":"secreto123"}' | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")

curl -s localhost:8000/api/posts -H "Authorization: Bearer $TOKEN" -H 'content-type: application/json' \
  -d '{"title":"Mi primer post","excerpt":"Resumen","body_md":"# Hola\n\nEste es mi primer post."}'
```
✅ Responde `"status":"draft"` y `"id":1`.

🔎 **Comprueba:** todavía **no existe** `site/dist/posts/` — un borrador no se publica.

### Paso 4 · Publica y mira cómo se genera el sitio

```bash
curl -s -X POST localhost:8000/api/posts/1/publish -H "Authorization: Bearer $TOKEN"
```

Esto dispara el webhook hacia el Builder, que lee los posts publicados y ejecuta Astro (tarda unos 5–15 segundos; en la **Terminal 3** verás actividad). Lo importante es el estado del build. Para consultar el estado del build (el primero del día se llama `b_AAAAMMDD_001`, con la fecha UTC):

```bash
curl -s localhost:8001/build/b_$(date -u +%Y%m%d)_001 -H 'X-API-Key: clave-para-pedir-builds-manuales'
```
✅ Esperado: `"status":"succeeded"`, `"posts_rendered":1`, y `"deployment_url":null` (en local no se publica porque no hay `GITHUB_TOKEN`; es normal. Para probar la publicación sin GitHub, ver el paso 10).

🔎 **Comprueba:** ya existe `site/dist/posts/mi-primer-post/index.html`.

### Paso 5 · Mira el blog y cuenta una visita

```bash
cd site
npm run preview
```
Abre **http://localhost:4321** → verás tu post → entra a él. Tu navegador acaba de enviar la visita a Métricas.

> Para verlo: F12 → pestaña **Red / Network** → recarga → busca la petición `graphql` (estado 200, `"accepted":true`).
> Si recargas la página en la misma pestaña, la visita **no** se vuelve a contar (misma sesión, 30 minutos). Para contar otra, abre el post en una pestaña nueva o en modo incógnito.

### Paso 6 · Pídele las estadísticas al CMS

```bash
curl -s localhost:8000/api/posts/1/stats -H "Authorization: Bearer $TOKEN"
```
✅ Esperado:
```json
{"post_id":1,"views":1,"unique_sessions":1,"last_view_at":"2026-...Z","daily":[{"date":"2026-...","views":1}]}
```
Fíjate: **tú nunca usaste la clave de Métricas**. El CMS la usó por ti, desde el servidor. Por eso el panel de administración nunca la necesita.

También puedes explorar Métricas directamente en http://localhost:8002/graphql (GraphiQL). Agrega la cabecera `{"X-API-Key":"clave-de-las-queries-de-metricas"}` en **Headers** y prueba:
```graphql
{ ranking(limit: 5) { postId views uniqueSessions } }
```

### Paso 7 · Edita y despublica

```bash
curl -s -X PATCH localhost:8000/api/posts/1 -H "Authorization: Bearer $TOKEN" -H 'content-type: application/json' -d '{"title":"Título editado"}'
```
⏱️ En unos segundos `site/dist/index.html` muestra "Título editado" (otro build).

```bash
curl -s -X POST localhost:8000/api/posts/1/unpublish -H "Authorization: Bearer $TOKEN"
```
🔎 En unos segundos el post **desaparece** de `site/dist/` y de la portada. (Aquí se prueba la limpieza de la caché de Astro: sin ella, el post seguiría apareciendo.)

### Paso 8 · Pruebas de seguridad

```bash
# Webhook sin el secreto → 401
curl -s -o /dev/null -w "%{http_code}\n" -X POST localhost:8001/webhook/cms-published \
  -H 'content-type: application/json' -d '{"event":"post.published","post_id":1}'

# Estadísticas sin iniciar sesión → 401
curl -s -o /dev/null -w "%{http_code}\n" localhost:8000/api/posts/1/stats

# Consultar Métricas sin API key → 401
curl -s -o /dev/null -w "%{http_code}\n" localhost:8002/graphql -H 'content-type: application/json' -d '{"query":"{ ranking { postId } }"}'

# Límite de visitas: 35 seguidas desde la misma IP → al llegar a 30 empiezan los 429
for i in $(seq 1 35); do curl -s -o /dev/null -w "%{http_code} " localhost:8002/graphql -H 'content-type: application/json' \
  -H 'user-agent: Mozilla/5.0' -d "{\"query\":\"mutation { track(postId: 1, sessionId: \\\"$(python -c 'import uuid;print(uuid.uuid4())')\\\") { accepted } }\"}"; done; echo
```
✅ Esperado: `401`, `401`, `401` y una fila de `200 200 … 429 429`.

> Nota: `curl` se identifica como "curl" y Métricas lo trata como bot: por eso en los ejemplos se añade `-H 'user-agent: Mozilla/5.0'`. Sin eso, `track` responde `accepted:false`.

### Paso 9 · Administra tu landing desde el CMS

Necesitas el `TOKEN` del paso 3 (usuario administrador) y `landing/` con `npm ci` hecho.

**a) Carga el contenido actual de tu landing** (solo la primera vez, por consola):
```bash
cd cms-api
python -m app.cli seed-landing        # → Landing cargada: technologies=8, credentials=7, events=1, projects=4
cd ..
```

**b) Mira lo que hay y haz cambios:**
```bash
curl -s localhost:8000/api/landing/technologies -H "Authorization: Bearer $TOKEN"     # tus 8 tecnologías, con id y orden

# Cambia un texto, agrega una tecnología y quita otra
curl -s -X PATCH localhost:8000/api/landing/profile -H "Authorization: Bearer $TOKEN" -H 'content-type: application/json' \
  -d '{"hero":{"tagline":"Diseño, construyo y despliego"}}'
curl -s localhost:8000/api/landing/technologies -H "Authorization: Bearer $TOKEN" -H 'content-type: application/json' \
  -d '{"name":"Docker","image_url":"/img/tech-java.png","image_width":194,"image_height":360}'
curl -s -X DELETE localhost:8000/api/landing/technologies/1 -H "Authorization: Bearer $TOKEN"
```
(En Windows usa http://localhost:8000/docs → sección **landing**.)

🔎 **Comprueba que todavía NO se publicó nada:**
```bash
curl -s localhost:8000/api/landing/status -H "Authorization: Bearer $TOKEN"
```
✅ `"has_unpublished_changes": true`, y `landing/lib/content.generated.json` sigue igual.

**c) Publica:**
```bash
curl -s -X POST localhost:8000/api/landing/publish -H "Authorization: Bearer $TOKEN"
```
En ~1 minuto el Builder descarga el contenido, reescribe `landing/lib/content.generated.json` y compila Next.js:
```bash
curl -s localhost:8001/build/b_$(date -u +%Y%m%d)_004 -H 'X-API-Key: clave-para-pedir-builds-manuales'
```
✅ `"target":"landing"` y `"status":"succeeded"` (`deployment_url` será `null` en local). El número es el del siguiente build del día: si hiciste los pasos 4 y 7 del blog, ya van tres (001, 002, 003) y el de la landing es el 004; si no lo encuentras, prueba otros números.

**d) Míralo:**
```bash
cd landing && npm run dev        # → http://localhost:3000
```
✅ Ves tu lema nuevo, "Docker" en las tecnologías y sin la que quitaste.

**e) Seguridad:** un usuario **editor** (no admin) puede leer pero recibe `403` al crear o publicar, y un enlace como `javascript:alert(1)` o una imagen `http://…` se rechazan con `422`.

> Para restaurar tu landing original: `python -m app.cli seed-landing --force` y vuelve a publicar.

### Paso 10 · (Opcional) Prueba la publicación en GitHub Pages sin usar GitHub

El Builder publica con `git push` a la rama `gh-pages`. Puedes ver el resultado completo con un repositorio local que hace de «GitHub»:

```bash
git init --bare /tmp/remotos/usuario/blog.git          # (Windows: usa una carpeta como C:/remotos/usuario/blog.git)
```
En `builder-api/.env` agrega (y reinicia el Builder):
```
GITHUB_TOKEN=cualquier-cosa
GITHUB_BASE_URL=file:///tmp/remotos
BLOG_PAGES_REPO=usuario/blog
```
Publica una entrada (paso 4) y, cuando el build termine, mira la rama:
```bash
git --git-dir /tmp/remotos/usuario/blog.git ls-tree -r --name-only gh-pages      # .nojekyll, index.html, posts/…
git --git-dir /tmp/remotos/usuario/blog.git show gh-pages:index.html | head
```
✅ Verás los enlaces con la ruta base: `href="/blog/posts/mi-primer-post/"`, y `deployment_url` será `https://usuario.github.io/blog/`.
Con `LANDING_PAGES_REPO=usuario/mi-landing` (otro repositorio local) pasa lo mismo para la landing.
Borra esas líneas del `.env` para volver a no publicar nada.

### Checklist final del nivel 3

- [ ] Un borrador no aparece en el sitio
- [ ] Al publicar, el sitio se construye solo (`succeeded`)
- [ ] Abrir el post cuenta una visita; recargar no la repite
- [ ] `/api/posts/1/stats` muestra las visitas
- [ ] Al editar, el sitio se actualiza; al despublicar, el post desaparece
- [ ] Los 401 y el 429 aparecen donde corresponde
- [ ] Los cambios de la landing se guardan sin publicarse y salen al publicar

Para terminar: `Ctrl + C` en cada terminal. Para empezar de cero, borra `cms-api/cms.db`, `builder-api/builder.db`, `site/dist` y `site/src/content/posts/*.md`.

---

## Nivel 4 · Todo en Docker Compose (opcional, ensayo de AWS)

En AWS todo corre en contenedores; conviene probarlo antes en tu computadora.

```bash
cp .env.example .env
docker compose up --build        # la primera vez tarda 5–10 min (instala Node, Astro, Next.js y git)
```
En otra terminal, crea el administrador **dentro** del contenedor del CMS:
```bash
docker compose exec cms-api python -m app.cli create-admin --email admin@test.com --password secreto123
```
Ahora repite los pasos 3, 4, 6 y 7 del nivel 3 (los puertos son los mismos). Aquí el CMS usa **PostgreSQL** (como RDS) y Métricas usa **MongoDB** real.

Para ver el sitio generado dentro del contenedor:
```bash
docker compose cp builder-api:/srv/site/dist ./dist-local
npx serve dist-local -l 4321
```
Para apagar y borrar los datos: `docker compose down -v`.

---

## Problemas comunes

| Síntoma | Causa probable | Solución |
|---|---|---|
| `ModuleNotFoundError: No module named 'app'` | Ejecutaste desde la carpeta equivocada | Entra a la carpeta de esa API (`cd cms-api`) |
| `ModuleNotFoundError: No module named 'pydantic_settings'` (u otro módulo) | Entorno virtual sin activar o sin instalar | Activa `.venv` y repite el `pip install` |
| `Address already in use` | Otro programa usa el puerto | Cierra el proceso anterior o cambia `--port` |
| El build queda `failed` y el error menciona Node | Node demasiado viejo | Instala Node 20+ (`node --version`) |
| El build dice "No existe un proyecto Astro" | `SITE_DIR` mal puesto | En `builder-api/.env`: `SITE_DIR=../site` y haber hecho `npm ci` en `site/` |
| El webhook responde **401** | `WEBHOOK_SECRET` distinto en CMS y Builder | Igualarlos y reiniciar ambos |
| El Builder no puede leer los posts (401 del CMS) | `CMS_API_KEY` ≠ `SERVICE_API_KEY` | Igualarlos |
| `/stats` responde **503** | Métricas apagada, o `METRICS_URL` / `METRICS_API_KEY` mal | Arranca Métricas y revisa `cms-api/.env` |
| `track` responde `accepted:false` | Misma sesión (30 min), o el User-Agent parece bot (como `curl`) | Usa otra sesión / otro User-Agent |
| En el navegador: error de **CORS** al contar la visita | `BLOG_ORIGINS` no coincide con la dirección exacta | Si abres `http://127.0.0.1:4321` pon eso mismo (no es lo mismo que `localhost`) |
| La portada sigue mostrando un post despublicado | Estás viendo un `dist` viejo | Espera a que el build termine (`succeeded`) y recarga con Ctrl+F5 |
| Pierdo las visitas al reiniciar Métricas | Estás usando la MongoDB simulada | Es lo esperado; usa MongoDB real (nivel 4) para conservarlas |
| El build de la landing queda `failed` («no está conectada al CMS» o «Falta LANDING_PAGES_REPO») | Ver la tabla de [`LANDING.md`](LANDING.md), sección 9 | — |
| Los cambios en `.env` no se aplican | Los servicios leen el `.env` solo al arrancar | Reinicia el servicio |

## Lo que estas pruebas **no** cubren

- La publicación real en **github.com** y el comportamiento de GitHub Pages (necesita tu cuenta y token; se prueba en la guía de AWS). Sí se prueba, con repositorios git locales, que la rama `gh-pages` queda bien armada.
- **MongoDB real** con el nivel 2 y 3 (sí en el nivel 4).
- Los **Dockerfile** y los `docker-compose.yml`: están escritos pero el autor de esta guía no pudo ejecutarlos; si algo falla en el nivel 4, es información valiosa: revisa `docker compose logs <servicio>`.
- Un panel de administración (interfaz web): el CMS solo expone la API.
