# Cómo desplegar las 3 APIs en AWS (guía para estudiantes)

Al terminar tendrás:

- **CMS** en `https://miblog-cms.duckdns.org` (documentación en `/docs`)
- **Métricas** en `https://miblog-metrics.duckdns.org/graphql`
- El **Builder** trabajando por dentro (no es público)
- Tu **blog** en GitHub Pages (`https://TU_USUARIO.github.io/blog/`), que se regenera solo cada vez que publicas un post.
- Tu **landing** (portafolio) en GitHub Pages, que se regenera cuando pulsas «publicar» en el CMS (ver [`LANDING.md`](LANDING.md)).
- Cuando lo construyas, el **panel de administración** irá en Vercel; las tres APIs se quedan en AWS.

⏱️ Tiempo: unas 2 horas la primera vez. 💲 Costo: sale de tu crédito de estudiante (ver "Costos").

> **Antes de empezar**, haz y aprueba la guía [`PROBAR.md`](PROBAR.md) (niveles 1 a 3). Si algo no funciona en tu computadora, tampoco funcionará en AWS, y depurar en la nube es mucho más lento.

---

## 1. Qué vamos a montar y por qué así

```
 Lector ──▶ GitHub Pages (blog y landing, HTTPS)          Panel del CMS ──▶ Vercel (cuando exista)
               │ el navegador envía la visita                         │ llama a la API del CMS (HTTPS)
               ▼                                                      ▼
                          Internet  ── 80/443 ──────────────────────────
                      ┌──────────────────────────┐
                      │        EC2 (1 VM)        │
                      │  ┌────────┐              │
                      │  │ Caddy  │ HTTPS automático
                      │  └─┬────┬─┘              │
                      │ cms│    │metrics         │
                      │  ┌─▼──┐ ┌▼──────┐   ┌────────────┐
                      │  │CMS │ │Métric.│   │  Builder   │──▶ git push a la rama gh-pages
                      │  └─┬──┘ └───┬───┘   └────────────┘     de cada repositorio de salida
                      │    │     ┌──▼──┐          ▲
                      └────┼─────┤Mongo│          │ webhook del CMS
                           │     └─────┘
                    ┌──────▼──────┐
                    │ RDS Postgres│   (solo accesible desde la EC2)
                    └─────────────┘
```

Decisiones (para que puedas defenderlas en clase):

| Decisión | Por qué |
|---|---|
| **Una sola EC2** con Docker Compose | Es lo más barato y lo más fácil de entender. Un solo lugar donde mirar logs. |
| **PostgreSQL en RDS** para el CMS | Es el diseño acordado: la base de datos administrada hace respaldos y no se pierde si reinicias la VM. |
| **MongoDB en un contenedor** para Métricas | Evita pagar otro servicio. Si pierdes la instancia pierdes las visitas (se explican los respaldos al final). |
| **El Builder no se publica** | Solo lo llama el CMS por la red interna de Docker. Menos superficie de ataque. |
| **GitHub Pages para los sitios estáticos** | Gratis, con HTTPS y sin servidor que mantener. El Builder (en tu EC2) compila y solo sube el resultado a una rama `gh-pages`. |
| **HTTPS con Caddy + un dominio gratis** | Tu blog en GitHub Pages es `https://`. Los navegadores **bloquean** que una página `https` llame a una API `http` (contenido mixto), así que **sin HTTPS en Métricas no se contaría ninguna visita**. |

---

## 2. Cuentas y herramientas

### 2.1 Elige tu cuenta de AWS

**Opción A — AWS Academy Learner Lab (la que usan la mayoría de estudiantes).** Tu profesor te invita; entras por AWS Academy → *Learner Lab* → **Start Lab**. Lo que debes saber:

- Tienes un **presupuesto limitado** (normalmente 50 o 100 USD según tu curso) que ves arriba en el panel del laboratorio. Si se acaba, pierdes el laboratorio.
- El acceso a servicios y a IAM es **restringido**: usarás el rol que ya existe (`LabRole`) y no puedes crear usuarios ni roles.
- Las sesiones son **temporales** (unas 4 horas, se renuevan con *Start Lab*). Lo que creaste se conserva, pero al terminar la sesión **las instancias EC2 en ejecución pueden pasar a estado detenido**. En cambio **RDS y otros servicios siguen corriendo y cobrando** aunque cierres el laboratorio.
- Solo funcionan algunas regiones (normalmente `us-east-1` y `us-west-2`). Usa la que te muestre el laboratorio.

**Opción B — Cuenta personal nueva de AWS.** Las cuentas creadas desde julio de 2025 reciben un plan gratuito basado en **créditos** (alrededor de 100 USD al registrarte y hasta 100 más por completar actividades); el plan dura **hasta 6 meses o hasta que se acaben los créditos, lo primero que ocurra**, y después la cuenta se cierra si no pasas al plan de pago. EC2 y RDS consumen esos créditos. Los detalles cambian: revisa la página *Billing → Credits* de tu cuenta.
Ten en cuenta que en la cuenta personal **sí puedes** crear IAM y usar cualquier región, pero eres tú quien responde por el gasto.

> 🔔 En cualquiera de las dos: crea una **alerta de presupuesto** (AWS Budgets) o revisa a diario el medidor del laboratorio.

### 2.2 Otras cuentas (todas gratis)

| Servicio | Para qué | Dónde |
|---|---|---|
| **GitHub** (gratis) | Aloja el blog y la landing con GitHub Pages y guarda tu código. Los repositorios de salida deben ser **públicos** en el plan gratuito | github.com |
| **Vercel** (plan Hobby) | Solo para el panel de administración, cuando lo construyas | vercel.com |
| **DuckDNS** | Dos nombres de dominio gratis para tus APIs | duckdns.org (inicia sesión con GitHub o Google) |
| **GitHub** (opcional) | Para copiar el código a la VM con `git clone` | github.com |

### 2.3 En tu computadora

- Git (para crear los repositorios y, si quieres, comprobar la rama `gh-pages`)
- Un cliente SSH (`ssh` ya viene en Windows 10/11, macOS y Linux)
- El proyecto, ya probado con `PROBAR.md`

---

## 3. Paso 1 · Prepara GitHub Pages

El Builder necesita **dos repositorios de salida** (uno por sitio) y **un token** para escribir en ellos. Todo esto se hace una vez, en github.com.

### 3.1 Decide dónde vive cada sitio

Cada repositorio de salida recibe una rama `gh-pages` que el Builder **reescribe entera en cada publicación** (es un artefacto, no tu código). Los dos sitios **no pueden compartir** repositorio.

| Sitio | Repositorio de salida (ejemplo) | URL final |
|---|---|---|
| **Landing** | `TU_USUARIO/TU_USUARIO.github.io` | `https://TU_USUARIO.github.io/` (la raíz: queda mejor para un portafolio) |
| **Blog** | `TU_USUARIO/blog` | `https://TU_USUARIO.github.io/blog/` |

- GitHub permite **un solo** sitio de usuario por cuenta (`TU_USUARIO.github.io`); el otro siempre va como «sitio de proyecto» bajo `/nombre-del-repo/`. El Builder calcula esa ruta base solo a partir del nombre del repositorio.
- Alternativa para la landing: usar tu repositorio de código existente (`TU_USUARIO/Landing_Presentation`). Funciona: el código sigue en `main` y la salida va a `gh-pages`. La URL sería `https://TU_USUARIO.github.io/Landing_Presentation/`.
- Con **dominio propio** (opcional): pon `BLOG_PAGES_URL=https://blog.midominio.com`; el Builder escribe el archivo `CNAME` en cada publicación para que GitHub no olvide el dominio.

Crea los repositorios como **públicos** (en el plan gratuito, GitHub Pages solo funciona con repositorios públicos) y vacíos o con un README.

### 3.2 Crea el token

GitHub → tu avatar → **Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token**.

| Campo | Valor |
|---|---|
| Token name | `blog-builder` |
| Expiration | 30–90 días (anótalo para renovarlo) |
| Repository access | **Only select repositories** → elige **solo** los dos repositorios de salida |
| Permissions → Repository → **Contents** | **Read and write** |

**Generate token** y **cópialo ahora**: no se vuelve a mostrar. Ese es tu `GITHUB_TOKEN`. Con ese alcance, si alguien lo roba solo puede escribir en esos dos repositorios.

### 3.3 Datos que llevas a la nube

`GITHUB_TOKEN`, `BLOG_PAGES_REPO` (p. ej. `TU_USUARIO/blog`), `LANDING_PAGES_REPO` (p. ej. `TU_USUARIO/TU_USUARIO.github.io`) y `BLOG_ORIGINS` = `https://TU_USUARIO.github.io` (el **origen**: sin ruta ni «/» final; Métricas solo acepta visitas que vengan de ahí).

> Activar Pages se hace **después de la primera publicación** (paso 9, punto 5), porque la rama `gh-pages` todavía no existe.

### 3.4 El panel del CMS en Vercel (más adelante)

Hoy el CMS solo expone la API; cuando construyas el panel (las pantallas están en el Figma y en `vistas.html`), publícalo en Vercel y haz dos cosas en AWS: agrega su dominio a `CORS_ORIGINS` en `deploy/.env` (sin ruta ni «/» final) y recuerda que el panel debe llamar a la API por **HTTPS** (`https://miblog-cms.duckdns.org`). La clave de Métricas nunca va en el panel: las estadísticas las pide el CMS.

---

## 4. Paso 2 · Red y base de datos en AWS

Todo en la **misma región** y en la **VPC por defecto**.

### 4.1 Dos grupos de seguridad (los firewalls)
EC2 → **Security Groups → Create security group**.

**`blog-ec2-sg`** (la VM)

| Tipo | Puerto | Origen | Para qué |
|---|---|---|---|
| SSH | 22 | **Mi IP** (no `0.0.0.0/0`) | Entrar tú por terminal |
| HTTP | 80 | 0.0.0.0/0 | Caddy pide el certificado HTTPS |
| HTTPS | 443 | 0.0.0.0/0 | Tus APIs públicas |

**`blog-rds-sg`** (la base de datos)

| Tipo | Puerto | Origen |
|---|---|---|
| PostgreSQL | 5432 | el grupo **`blog-ec2-sg`** (selecciónalo por nombre, no pongas una IP) |

Así la base de datos **solo** acepta conexiones desde tu VM.

### 4.2 Crea la base de datos (RDS)
RDS → **Create database**:

| Campo | Valor |
|---|---|
| Método | Standard create |
| Motor | **PostgreSQL** (versión 16.x) |
| Plantilla | **Free tier** o *Dev/Test* |
| Identificador | `blog-cms-db` |
| Usuario maestro | `cms` |
| Contraseña | una que **tú** generes (solo letras y números, sin `@ : / #`, te ahorra problemas) y **guárdala** |
| Clase de instancia | `db.t3.micro` (o `db.t4g.micro`) |
| Almacenamiento | 20 GiB gp3, **desactiva** el autoescalado |
| Multi-AZ | **No** (cuesta el doble) |
| Acceso público | **No** |
| Grupo de seguridad | **`blog-rds-sg`** (quita el `default`) |
| Configuración adicional → **Nombre de base de datos inicial** | `cms` ⚠️ (si lo dejas vacío no se crea) |
| Monitoreo mejorado / Performance Insights | **Desactivados** (cuestan) |

Crear tarda ~10 minutos. Cuando esté **Available**, copia el **Endpoint** (algo como `blog-cms-db.abcdefg.us-east-1.rds.amazonaws.com`).

Tu `DATABASE_URL` será:
```
postgresql+psycopg://cms:TU_CLAVE@blog-cms-db.abcdefg.us-east-1.rds.amazonaws.com:5432/cms
```

> ¿Tu laboratorio **no** te deja crear RDS? Usa el plan B: Postgres en contenedor (sección 9.1).

### 4.3 Lanza la instancia EC2
EC2 → **Launch instance**:

| Campo | Valor |
|---|---|
| Nombre | `blog-servidor` |
| AMI | **Amazon Linux 2023** (la más compatible con los laboratorios) |
| Tipo | **t3.medium** (2 vCPU, 4 GB). Con 2 GB (`t3.small`) el build de Astro puede quedarse sin memoria |
| Par de claves | En Learner Lab usa el que ofrezca (suele llamarse `vockey`) y descarga el `.pem` desde *AWS Details*. En cuenta personal, crea uno nuevo |
| Red / grupo de seguridad | **`blog-ec2-sg`** |
| Almacenamiento | **30 GiB** gp3 (las imágenes de Docker con Node pesan) |
| Datos de usuario (Advanced details → User data) | pega el contenido de `deploy/bootstrap-ec2.sh` |
| Perfil de instancia IAM (solo Learner Lab) | `LabInstanceProfile`, si aparece (te deja entrar también por navegador con *Session Manager*) |

Lanza. Espera ~3 minutos a que termine el script (instala Docker, Compose y un poco de swap).

### 4.4 Una IP fija (Elastic IP)
Sin esto, **la IP cambia cada vez que la VM se detiene** (y en el laboratorio se detiene al terminar la sesión), y tus dominios dejarían de apuntar bien.

EC2 → **Elastic IPs → Allocate Elastic IP address → Allocate**, luego **Actions → Associate Elastic IP address** → elige `blog-servidor`. Apunta la IP (por ejemplo `3.91.20.15`).

> 💲 Una IP pública cuesta por hora mientras exista (aunque esté en uso). Libérala al terminar (sección 10).

---

## 5. Paso 3 · Nombres de dominio gratis con DuckDNS

1. Entra en duckdns.org e inicia sesión.
2. Crea **dos** subdominios, con nombres únicos tuyos: por ejemplo `miblog-cms` y `miblog-metrics`.
3. En cada uno, en el campo **current ip** pon tu **Elastic IP** y pulsa **update ip**.
4. Compruébalo desde tu computadora (puede tardar un minuto):
```bash
nslookup miblog-cms.duckdns.org
nslookup miblog-metrics.duckdns.org
```
Ambos deben devolver tu Elastic IP.

---

## 6. Paso 4 · Copia el proyecto a la instancia

Conéctate:
```bash
chmod 400 tu-llave.pem                      # solo Linux/macOS
ssh -i tu-llave.pem ec2-user@TU_ELASTIC_IP
```
(Si no puedes por SSH, usa **Connect → Session Manager** en la consola.)

Comprueba que el script de arranque terminó:
```bash
docker --version && docker compose version
```
Si dice que no encuentra `docker`: espera un minuto más, o ejecuta tú el script con `sudo bash bootstrap-ec2.sh`. Si el comando falla por permisos, cierra sesión y vuelve a entrar.

Copia el código con **una** de estas dos formas:

**A) Con Git** (si subiste el proyecto a GitHub; repo **privado** → usa un *Personal Access Token*)
```bash
git clone https://github.com/TU_USUARIO/blog-system.git
```

**B) Con `scp`** (desde tu computadora, sin Git)
```bash
# en tu computadora, desde la carpeta que CONTIENE blog-system.zip
scp -i tu-llave.pem blog-system.zip ec2-user@TU_ELASTIC_IP:~
# en la instancia
sudo dnf install -y unzip && unzip blog-system.zip
```
(Ajusta el nombre de la carpeta resultante en los siguientes comandos.)

---

## 7. Paso 5 · Configura los secretos

```bash
cd ~/blog-system/deploy
bash generar-secretos.sh        # imprime 5 secretos aleatorios
cp .env.example .env
nano .env                       # edita y guarda con Ctrl+O, Enter, Ctrl+X
```

Rellena **todos** estos campos:

| Variable | Valor |
|---|---|
| `CMS_DOMAIN` | `miblog-cms.duckdns.org` |
| `METRICS_DOMAIN` | `miblog-metrics.duckdns.org` |
| `DATABASE_URL` | la URL de RDS del paso 4.2 |
| `JWT_SECRET`, `SERVICE_API_KEY`, `WEBHOOK_SECRET`, `BUILDER_API_KEY`, `METRICS_API_KEY` | pega los del script (uno distinto en cada una) |
| `BLOG_ORIGINS` | `https://TU_USUARIO.github.io` (el origen de GitHub Pages: **sin ruta y sin `/` al final**) |
| `GITHUB_TOKEN` | el token del paso 3.2. Si lo dejas vacío, los sitios se construyen pero **no se publican** |
| `BLOG_PAGES_REPO` | `TU_USUARIO/blog` |
| `LANDING_PAGES_REPO` | `TU_USUARIO/TU_USUARIO.github.io` (o `TU_USUARIO/Landing_Presentation`). **Distinto** del repositorio del blog |
| `BLOG_PAGES_URL`, `LANDING_PAGES_URL` | opcional: solo si usas dominio propio (`https://blog.midominio.com`) |
| `CORS_ORIGINS` | dominio del panel en Vercel, cuando exista (puedes dejar el valor de ejemplo) |

> 🔒 `deploy/.env` contiene claves. **No lo subas a Git** (ya está en `.gitignore`) ni lo pegues en chats o capturas.

---

## 8. Paso 6 · Arranca todo

```bash
cd ~/blog-system/deploy
docker compose up -d --build
```
La primera vez tarda **5–10 minutos** (descarga imágenes e instala Astro, Next.js y Node). Mira el avance:

```bash
docker compose ps                      # todos deben estar "running"
docker compose logs -f caddy           # Ctrl+C para salir
```
En los logs de `caddy` busca que **obtuvo el certificado** para tus dos dominios. Si falla, ve a "Problemas comunes".

Crea tu usuario administrador **dentro del contenedor del CMS**:
```bash
docker compose exec cms-api python -m app.cli create-admin --email tu@correo.com --password UnaClaveLarga123
```

Carga el contenido actual de tu landing en el CMS (**una sola vez**):
```bash
docker compose exec cms-api python -m app.cli seed-landing
```

---

## 9. Paso 7 · Pruébalo en producción (checklist)

Desde tu computadora:

1. ✅ **Las APIs responden por HTTPS** (candado, sin avisos):
   ```bash
   curl https://miblog-cms.duckdns.org/health
   curl https://miblog-metrics.duckdns.org/health
   ```
2. ✅ Abre `https://miblog-cms.duckdns.org/docs`, haz `POST /auth/login` con tu correo y clave, y copia el `access_token`.
3. ✅ Crea un post (`POST /api/posts`) y publícalo (`POST /api/posts/1/publish`). En cada endpoint protegido escribe en el campo **authorization**: `Bearer <token>`.
4. ✅ **Mira el build** (desde la SSH de la instancia; el Builder solo es accesible desde ahí). El primero del día se llama `b_AAAAMMDD_001` (fecha UTC):
   ```bash
   curl -s localhost:8001/build/b_$(date -u +%Y%m%d)_001 -H "X-API-Key: TU_BUILDER_API_KEY"
   ```
   Espera `"status":"succeeded"` y un `"deployment_url"` con la dirección de GitHub Pages. Si es `failed`, mira `docker compose logs builder-api` (el mensaje dice qué falta).
5. ✅ **Activa GitHub Pages** (solo la primera vez de cada sitio, ahora que ya existe la rama `gh-pages`): en el repositorio de salida → **Settings → Pages → Build and deployment → Source: «Deploy from a branch» → Branch: `gh-pages` / `(root)` → Save**. En 1–2 minutos GitHub muestra la URL.
6. ✅ Abre `https://TU_USUARIO.github.io/blog/`: tu post está publicado, con estilos e imágenes (si ves el sitio sin estilos, ver «Problemas comunes»).
7. ✅ **Entra al post** y recarga una vez. En el navegador (F12 → Red) debe verse la petición a `miblog-metrics.duckdns.org/graphql` con `"accepted":true`.
8. ✅ Pide las visitas al CMS:
   ```bash
   curl -s https://miblog-cms.duckdns.org/api/posts/1/stats -H "Authorization: Bearer TU_TOKEN"
   ```
9. ✅ Despublica el post (`POST /api/posts/1/unpublish`) y comprueba que desaparece del blog en ~2 minutos.
10. ✅ **Landing:** en `https://miblog-cms.duckdns.org/docs` (sección **landing**) cambia el lema con `PATCH /api/landing/profile`, agrega una tecnología con `POST /api/landing/technologies` y publica con `POST /api/landing/publish`. Revisa el build (`"target":"landing"`, `"succeeded"`), activa Pages en el repositorio de la landing (punto 5) y abre `https://TU_USUARIO.github.io/`: ves los cambios.

🎉 Si los 10 puntos pasan, tu sistema está desplegado.

### 9.1 Plan B: sin RDS (Postgres en contenedor)
En `deploy/.env` pon:
```
DATABASE_URL=postgresql+psycopg://cms:UNA_CLAVE@postgres:5432/cms
POSTGRES_PASSWORD=UNA_CLAVE
```
y arranca con el perfil:
```bash
docker compose --profile localdb up -d --build
```
Los datos viven en un volumen de la VM: si borras la instancia, se pierden.

---

## 10. Usar el laboratorio sin quemar el presupuesto

### Cada día, al terminar
- **Learner Lab:** al cerrar la sesión las EC2 pueden detenerse solas, y los contenedores arrancan de nuevo cuando enciendas la instancia (tienen `restart: unless-stopped`). Con la Elastic IP, los dominios siguen bien.
- **RDS sigue cobrando aunque cierres sesión.** Si no la vas a usar varios días: RDS → tu base → **Actions → Stop temporarily** (AWS la vuelve a encender sola a los 7 días).
- Revisa el medidor del presupuesto.

### Al empezar otra sesión
1. **Start Lab** → espera el círculo verde.
2. Enciende RDS (si la detuviste) y la EC2.
3. Entra por SSH y mira `docker compose ps`; si algo no arrancó: `docker compose up -d`.

### Al terminar el proyecto: borra TODO (en este orden)
- [ ] `docker compose down -v` en la instancia (borra contenedores y datos)
- [ ] EC2 → **Terminate** la instancia
- [ ] EC2 → **Elastic IPs → Release** (si no, sigue cobrando)
- [ ] RDS → **Delete** (desmarca "snapshot final" si no lo necesitas)
- [ ] Grupos de seguridad `blog-ec2-sg` y `blog-rds-sg`
- [ ] DuckDNS: elimina los dos subdominios
- [ ] GitHub: borra los repositorios de salida (o al menos la rama `gh-pages`) y **revoca el token** (Settings → Developer settings)
- [ ] Cambia las contraseñas que hayas pegado en lugares inseguros

---

## 11. Problemas comunes

| Síntoma | Causa probable | Solución |
|---|---|---|
| `docker: command not found` | El script de arranque no terminó o no corrió | Espera, o `sudo bash deploy/bootstrap-ec2.sh` y reconéctate |
| `permission denied` al usar Docker | Tu sesión no tiene el grupo `docker` | Sal y vuelve a entrar por SSH |
| `docker compose` no existe | Falta el plugin | Repite el bloque "Docker Compose" del script |
| Caddy no obtiene certificado | DNS aún no apunta a tu IP, o el puerto 80/443 está cerrado | `nslookup` de los dominios y revisa `blog-ec2-sg`; no reintentes decenas de veces (Let's Encrypt limita intentos) |
| `curl` a tu dominio da "connection refused" | Caddy no está corriendo | `docker compose ps` y `docker compose logs caddy` |
| El CMS se reinicia en bucle | `DATABASE_URL` mal | `docker compose logs cms-api`; revisa usuario, clave, endpoint y que la BD `cms` exista |
| `timeout` al conectar a RDS | El grupo de RDS no acepta a la EC2 | `blog-rds-sg`: origen = **`blog-ec2-sg`**; ambos en la misma VPC |
| Error al conectar por caracteres de la clave | La clave tiene `@ : / #` | Cambia la clave de RDS a letras y números |
| El build falla por memoria (`killed`, `ENOMEM`) | Instancia pequeña | Usa `t3.medium` o confirma que el swap está activo (`free -h`) |
| Build `failed`: «Falta BLOG_PAGES_REPO» o «Falta LANDING_PAGES_REPO» | No configuraste el repositorio de salida | `deploy/.env` (paso 3.3) y `docker compose up -d` |
| Build `failed`: «Publicación en GitHub Pages falló en git push … 403» | Token vencido, sin permiso «Contents: Read and write», o que no incluye ese repositorio | Genera otro token (paso 3.2) y actualiza `GITHUB_TOKEN` |
| Build `failed`: «… not found» / 404 | Nombre del repositorio mal escrito, o no existe | Revisa `usuario/repositorio` (mayúsculas incluidas) |
| Build `failed`: «El blog y la landing no pueden publicarse en el mismo repositorio» | `BLOG_PAGES_REPO` y `LANDING_PAGES_REPO` iguales | Usa dos repositorios distintos |
| Build `succeeded` pero la URL da 404 | Pages todavía no está activado, o tarda 1–2 min | Settings → Pages → Source `gh-pages` / root (paso 9, punto 5). En el plan gratuito el repositorio debe ser **público** |
| El sitio carga **sin estilos o con imágenes rotas** | El sitio se compiló con otra ruta base que la de su URL | Revisa que `BLOG_PAGES_REPO` / `LANDING_PAGES_REPO` sean el repositorio donde de verdad está publicado y vuelve a publicar |
| Build de la landing `failed`: «no está conectada al CMS» | El `lib/content.ts` de tu landing no importa `content.generated.json` | Aplica los archivos de `LANDING.md`, sección 7 |
| Publiqué muchas veces seguidas y Pages se quedó atrás | GitHub Pages limita (≈10 publicaciones por hora) | Espera; el Builder ya junta avisos seguidos en un solo build |
| El blog carga pero no cuenta visitas | `BLOG_ORIGINS` no coincide con el origen exacto (esquema + dominio, sin ruta) | Ajusta, `docker compose up -d metrics-api`, recarga con Ctrl+F5 |
| Consola del navegador: *mixed content* | El sitio se compiló con una URL `http://` de Métricas | En producción la URL sale de `METRICS_DOMAIN` con `https`; fuerza un build: `curl -X POST localhost:8001/build/start -H "X-API-Key: ..." -H 'content-type: application/json' -d '{}'` |
| `/stats` responde 503 | Métricas caída o `METRICS_API_KEY` distinta entre servicios | Es una sola variable en `deploy/.env`; reinicia: `docker compose up -d` |
| Tras detener y encender la EC2 nada responde | Los contenedores no arrancaron | `docker compose up -d`; verifica que la Elastic IP sigue asociada |
| Cambié `.env` y no pasa nada | Los contenedores leen el `.env` al crearse | `docker compose up -d` (los recrea con el valor nuevo) |

Comandos útiles (dentro de `deploy/`):
```bash
docker compose ps                          # estado
docker compose logs -f --tail 100 cms-api  # logs de un servicio (builder-api, metrics-api, caddy, mongo)
docker compose restart builder-api         # reiniciar uno
docker compose down                        # apagar (conserva datos)
docker stats                               # uso de CPU y memoria
```

---

## 12. Seguridad básica (revisa antes de entregar)

- [ ] SSH (puerto 22) abierto **solo a tu IP**
- [ ] Solo 80 y 443 abiertos a Internet; 8000, 8001, 8002 y 27017 **no**
- [ ] RDS **sin acceso público**
- [ ] Secretos generados al azar, distintos entre sí, y `.env` fuera de Git
- [ ] El usuario administrador del CMS con una clave larga (no uses `secreto123` fuera de tus pruebas)
- [ ] El token de GitHub fine-grained: solo los dos repositorios de salida, solo «Contents», con caducidad
- [ ] `GRAPHQL_IDE` no activado en producción (en `deploy/` ya no lo está)

## 13. Límites de este despliegue (para mencionarlos en tu informe)

- **Una sola VM = un punto de fallo.** Si cae, todo cae. Producción real usaría varias instancias y balanceador.
- **Las visitas viven en un contenedor de MongoDB.** Para respaldarlas: `docker compose exec mongo mongodump --archive > respaldo.archive`. Alternativa gestionada: MongoDB Atlas (plan gratuito).
- **El Builder compila dos sitios (blog y landing)**: con `t3.medium` va bien, pero un build de Next.js consume más memoria que el de Astro; no lances muchos a la vez (la cola los procesa de uno en uno).
- **El Builder guarda su estado en memoria/SQLite local**: si se reinicia en pleno build, ese build se pierde (el siguiente regenera todo el sitio).
- **Los límites de tráfico están en memoria** de cada servicio; con varias réplicas harían falta Redis o un WAF.
- **GitHub Pages (plan gratuito):** solo repositorios públicos; el sitio publicado no puede pasar de 1 GB; hay un límite blando de 100 GB de tráfico al mes y de 10 publicaciones por hora; y solo se permite un sitio de usuario (`usuario.github.io`) por cuenta. No es para tiendas ni negocios.
- **La rama `gh-pages` no guarda historial** (se reescribe entera en cada publicación): el historial real está en el CMS.
- RDS hace **respaldos automáticos** diarios (según tu configuración); verifica su retención.
- Esta guía **no** cubre un dominio propio con Route 53, CloudFront, balanceadores ni CI/CD.

## 14. Qué no pudo verificar quien escribió esta guía

Para ser honestos con lo que está probado y lo que no:

- ✅ **Probado:** las tres APIs, el blog y la **landing**, juntos, con procesos reales (el blog con SQLite y con PostgreSQL 16; la landing con un `next build` real: editar en el CMS → publicar → webhook → Builder → página nueva).
- ⚠️ **No probado:** los `Dockerfile` y los `docker-compose.yml`, el HTTPS con Caddy/DuckDNS, la publicación real en github.com (se probó con repositorios git locales: la rama, `.nojekyll`, rutas base, `CNAME` y que el token no se filtre), el comportamiento de GitHub Pages en sí, RDS y el comportamiento exacto de tu laboratorio de AWS. Los pasos de consola de AWS y GitHub pueden verse un poco distintos (las interfaces cambian). Si algo no coincide, guíate por el objetivo de cada paso y por la tabla de problemas; y anota qué ajustaste, porque eso es parte de tu aprendizaje.
