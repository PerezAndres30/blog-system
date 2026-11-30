# La landing administrada desde el CMS

Tu landing (`landing/`, una app Next.js) ya no guarda su contenido en el código: **se edita en el CMS** y se publica con un botón (un endpoint). Aquí está todo lo que necesitas saber.

```
Administrador ─▶ CMS (edita y guarda) ──POST /api/landing/publish──▶ webhook "landing.updated"
                                                                         │
 GitHub Pages ◀── git push a gh-pages ◀── next build ◀── Builder: descarga GET /api/landing/content
 (tu landing)       (carpeta out/)         (export estático)    y escribe landing/lib/content.generated.json
```

## 1. Qué puedes cambiar desde el CMS

| Qué | Recurso de la API | Qué controlas |
|---|---|---|
| **Texto de tu presentación** | `/api/landing/profile` | Nombre, título y descripción del sitio, enlaces (WhatsApp, GitHub), pie de página, menú de navegación, el saludo, las líneas del título, el lema, la descripción y el botón de la portada, los textos alternativos de las imágenes y los títulos de cada sección |
| **Tecnologías** | `/api/landing/technologies` | Cuántas hay, cuáles, su orden, su logo (`image_url`) y su tamaño |
| **Cursos y certificados** | `/api/landing/credentials` | Título, quién lo emite, año y si es `course` o `certificate`; cuántos hay y su orden |
| **Eventos** | `/api/landing/events` | Etiqueta, título, descripción, imagen y su texto alternativo |
| **Proyectos destacados** | `/api/landing/projects` | Título, descripción y tecnologías de cada uno (el número «01, 02…» se calcula solo) |

> Los proyectos no los pediste explícitamente, pero tu landing los muestra, y si el CMS no los administrara quedarían fijos en el código. Si no los quieres, simplemente no uses ese recurso.

En la landing, **cursos y certificados salen juntos** en la sección «Certificaciones y cursos»; el campo `kind` solo sirve para organizarlos en el CMS.

## 2. Guardar ≠ publicar

Editar **no cambia tu sitio público**. Los cambios se guardan en el CMS y solo salen a Internet cuando publicas:

1. Edita todo lo que quieras (agregar tecnologías, cambiar textos…).
2. `GET /api/landing/status` te dice si hay `has_unpublished_changes: true`.
3. `POST /api/landing/publish` avisa al Builder, que descarga el contenido, compila la landing como sitio estático y la publica en la rama `gh-pages` de su repositorio (≈ 1–2 minutos, más lo que tarde GitHub Pages en mostrarla).

Así nunca se publica algo a medias. Varias publicaciones seguidas se juntan en un solo build.

## 3. Permisos

| Acción | Quién |
|---|---|
| Leer (`GET`) | Cualquier usuario con sesión (editor o admin) |
| Crear, cambiar, borrar, reordenar, publicar | **Solo admin** (un editor recibe `403`) |
| `GET /api/landing/content` | Usuario con sesión **o** la API key del Builder (`X-API-Key`) |

## 4. Rutas

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/landing/status` | ¿Hay cambios sin publicar? (`changed_at`, `published_at`) |
| POST | `/api/landing/publish` | Regenera y despliega la landing (202) |
| GET | `/api/landing/content` | Todo el contenido en la forma exacta de `lib/content.ts` (lo usa el Builder) |
| GET · PUT · PATCH | `/api/landing/profile` | Textos. `PATCH` cambia solo lo que envías; las listas (`nav`, `title_lines`) se reemplazan completas |
| GET · POST | `/api/landing/technologies` | Listar / agregar |
| GET · POST | `/api/landing/credentials` | Listar (`?kind=course` o `?kind=certificate`) / agregar |
| GET · POST | `/api/landing/events` | Listar / agregar |
| GET · POST | `/api/landing/projects` | Listar / agregar |
| GET · PATCH · DELETE | `…/{recurso}/{id}` | Ver / cambiar campos / quitar |
| PUT | `…/{recurso}/order` | Reordenar: `{"ids": [3, 1, 2]}` con **todos** los ids de la lista |

Errores: `401` sin sesión · `403` si no eres admin · `404` no existe · `409` ya existe uno con ese nombre o título · `422` datos inválidos.

## 5. Ejemplos

Primero entra y guarda el token (ver `PROBAR.md`, paso 3). Después:

```bash
# Cargar el contenido actual de tu landing (solo la primera vez; se hace por consola)
cd cms-api && python -m app.cli seed-landing

# Cambiar el lema de la portada (lo demás no se toca)
curl -X PATCH localhost:8000/api/landing/profile -H "Authorization: Bearer $TOKEN" -H 'content-type: application/json' \
  -d '{"hero": {"tagline": "Diseño, construyo y despliego"}}'

# Agregar una tecnología
curl -X POST localhost:8000/api/landing/technologies -H "Authorization: Bearer $TOKEN" -H 'content-type: application/json' \
  -d '{"name": "Docker", "image_url": "/img/tech-docker.png", "image_width": 360, "image_height": 360}'

# Quitar una (borra por id)
curl -X DELETE localhost:8000/api/landing/technologies/3 -H "Authorization: Bearer $TOKEN"

# Agregar un certificado
curl -X POST localhost:8000/api/landing/credentials -H "Authorization: Bearer $TOKEN" -H 'content-type: application/json' \
  -d '{"kind": "certificate", "title": "AWS Cloud Practitioner", "issuer": "Amazon Web Services", "year": "2026"}'

# Agregar un evento
curl -X POST localhost:8000/api/landing/events -H "Authorization: Bearer $TOKEN" -H 'content-type: application/json' \
  -d '{"tag": "Hackathon", "title": "Hackathon 2026", "description": "Segundo lugar con un equipo de 4", "image_url": "/img/hackathon.jpg", "image_alt": "Mi equipo recibiendo el premio"}'

# Reordenar tecnologías (los ids salen de GET /api/landing/technologies)
curl -X PUT localhost:8000/api/landing/technologies/order -H "Authorization: Bearer $TOKEN" -H 'content-type: application/json' -d '{"ids": [2, 1, 3]}'

# Ver si hay cambios sin publicar, y publicar
curl localhost:8000/api/landing/status -H "Authorization: Bearer $TOKEN"
curl -X POST localhost:8000/api/landing/publish -H "Authorization: Bearer $TOKEN"
```
(En Windows usa Swagger: http://localhost:8000/docs → sección **landing**.)

## 6. Las imágenes (lo único que hay que entender bien)

El CMS **no sube archivos todavía**: guarda *dónde está* la imagen. Hay dos formas:

1. **Ruta local (recomendada):** `"/img/mi-logo.png"`. Copia el archivo a `landing/public/img/`, súbelo a tu repositorio de código y úsalo en el CMS. Funciona siempre.
2. **URL `https://…`:** funciona con cualquier dominio (la landing es estática y no usa el optimizador de imágenes de Next, así que no hay que permitir dominios). Aun así, las imágenes locales son más estables: un enlace externo puede romperse.

Reglas que valida el CMS (por seguridad, porque el contenido se incrusta en tu sitio público):
- Imágenes: solo `/ruta` o `https://`. Se rechazan `javascript:`, `data:`, `http://`, `//dominio` y `..`.
- Enlaces: `#ancla`, `/ruta`, `https://`, `http://`, `mailto:` o `tel:`. Se rechaza `javascript:`.
- `image_width` y `image_height` son los tamaños reales de la imagen en píxeles (los usa `next/image` para reservar espacio).
- Como la landing se sirve sin optimizador, las imágenes se descargan **tal cual**: usa archivos ya comprimidos (WebP o JPG). **SVG sí funciona.**
- El nombre de una tecnología y el título de un curso, evento o proyecto **no se pueden repetir** (la landing los usa como identificador).

## 7. Conectar tu repositorio de GitHub (una sola vez)

La carpeta `landing/` de este proyecto es **tu repositorio con 5 cambios**. Para llevarlos a GitHub copia estos archivos a tu repo (`landing-patch.zip` los trae ya ordenados) y haz commit:

| Archivo | Qué cambió |
|---|---|
| `lib/content.ts` | Los **tipos** y los nombres de los exports son los mismos, pero los datos ahora vienen de `content.generated.json`. Ningún componente cambia |
| `lib/content.generated.json` | **Nuevo.** Contenido actual de tu landing (idéntico al que tenías en código). El Builder lo reescribe en cada publicación |
| `next.config.ts` | `output: "export"` (sitio estático en `out/`), ruta base `NEXT_PUBLIC_BASE_PATH` para GitHub Pages y cargador de imágenes propio |
| `lib/image-loader.ts` | **Nuevo.** Antepone la ruta base a las imágenes locales (sin él, bajo `usuario.github.io/repo/` las imágenes dan 404) |
| `app/layout.tsx` | El icono de la pestaña también lleva la ruta base |

Verificado: con estos cambios `npm run lint` y `npm run build` pasan, la salida (`out/`) funciona tanto en la raíz como bajo una ruta (`/landing`), y el contenido exportado por el CMS con los datos de partida es idéntico al que tenías.

**Dónde se publica.** El Builder sube `out/` a la rama `gh-pages` del repositorio que indiques en `LANDING_PAGES_REPO`:
- `TU_USUARIO/TU_USUARIO.github.io` → `https://TU_USUARIO.github.io/` (la raíz; recomendado para un portafolio).
- `TU_USUARIO/Landing_Presentation` (tu repositorio de código) → `https://TU_USUARIO.github.io/Landing_Presentation/`. Tu código sigue en `main`; la salida va a `gh-pages`, que el Builder reescribe entera, así que **no edites esa rama a mano**.

En el repositorio de salida: **Settings → Pages → Source: «Deploy from a branch» → `gh-pages` / root** (después de la primera publicación). Con la landing en un repositorio de proyecto, `npm run dev` en tu computadora sigue sirviéndose en la raíz (la ruta base solo se aplica al compilar con el Builder).

> Como la salida está en otra rama, un `git push` a `main` **ya no puede pisar** lo que publicaste desde el CMS. Solo cuida que `lib/content.generated.json` en `main` no se quede muy viejo respecto al CMS: sirve para que `npm run dev` funcione sin el CMS.

## 8. Qué no hace (todavía)

- Subir imágenes (S3 o similar): hoy se referencian por ruta o URL.
- Optimizar imágenes: al ser estática, la landing las sirve tal cual.
- Historial de versiones de la landing ni vista previa antes de publicar.
- Cambiar la estructura o el diseño de la página: eso sigue siendo código (`components/`).
- Un panel visual: el CMS solo expone la API; las pantallas de la landing no están en el Figma todavía.

## 9. Si algo falla

| Síntoma | Causa | Solución |
|---|---|---|
| El build de la landing queda `failed`: «no está conectada al CMS» | Tu `lib/content.ts` no importa `content.generated.json` | Aplica los 3 archivos de la sección 7 |
| `failed`: «Falta LANDING_PAGES_REPO» | No indicaste dónde publicar la landing | Ver `DESPLEGAR_AWS.md`, paso 3 |
| La landing publicada no muestra una imagen | Ruta local que no existe en `public/img/`, o URL externa caída | Copia el archivo a `public/img/` y vuelve a publicar |
| `409` al crear | Ya hay un elemento con ese nombre o título | Usa otro o edita el existente |
| `403` | Tu usuario no es admin | Entra con un administrador |
| Publiqué y nada cambió | El Builder tarda 1–2 min; o `GENERATOR_URL` del CMS está vacío | Revisa `GET /api/landing/status` y los logs del Builder |
| `failed`: «Publicación en GitHub Pages falló» | Token vencido o sin permiso sobre el repositorio de salida | Ver `DESPLEGAR_AWS.md`, paso 3.2 |
| El build dice `succeeded` pero la URL da 404 | Pages sin activar en el repositorio de salida, o tarda 1–2 min | Settings → Pages → `gh-pages` / root |
