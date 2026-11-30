"""Prueba de extremo a extremo del sistema completo con procesos reales:

  CMS ──webhook──▶ Builder ──npm run build (Astro)──▶ sitio ──(script del navegador)──▶ Métricas ◀── CMS (/stats)

Uso (desde la raíz del proyecto, con las dependencias de las 3 APIs instaladas y `npm ci` hecho en site/):
    python e2e/run_e2e.py
Variables opcionales:  E2E_DATABASE_URL=postgresql+psycopg://usuario:clave@localhost:5432/cms   (por defecto SQLite temporal)
La API de Métricas usa una MongoDB simulada en memoria (tests/run_with_mongomock.py); con MongoDB real, arranca la API normal.
"""
import os, pathlib, re, subprocess, sys, tempfile, time
import httpx

ROOT = pathlib.Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
TMP = pathlib.Path(tempfile.mkdtemp(prefix="e2e_"))
CMS_DB = os.getenv("E2E_DATABASE_URL", f"sqlite:///{TMP}/cms.db")
K = {"SERVICE_API_KEY": "k-cms", "WEBHOOK_SECRET": "w-secret", "METRICS_API_KEY": "k-metrics"}
BLOG_ORIGIN = "http://localhost:4321"
REMOTES = TMP / "remotes"
procs: list[subprocess.Popen] = []


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout


def gh_show(repo, path):
    """Contenido de un archivo de la rama gh-pages del remoto simulado ("" si no existe)."""
    r = subprocess.run(["git", "--git-dir", str(REMOTES / f"{repo}.git"), "show", f"gh-pages:{path}"], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ""


def gh_has(repo, path):
    return subprocess.run(["git", "--git-dir", str(REMOTES / f"{repo}.git"), "cat-file", "-e", f"gh-pages:{path}"], capture_output=True).returncode == 0


def run(cwd, args, env, wait=False):
    full = {**os.environ, **env}
    if wait:
        subprocess.run(args, cwd=ROOT / cwd, env=full, check=True, capture_output=True)
        return
    procs.append(subprocess.Popen(args, cwd=ROOT / cwd, env=full, stdout=open(f"/tmp/e2e_{cwd}.log", "w"), stderr=subprocess.STDOUT))


def wait_health(url, name):
    for _ in range(80):
        try:
            if httpx.get(url, timeout=1).status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.25)
    raise SystemExit(f"{name} no arrancó; mira /tmp/e2e_*.log")


def read(path):
    try:
        return path.read_text()
    except FileNotFoundError:  # Astro vacía dist/ mientras reconstruye
        return ""


def wait_for(cond, what, timeout=120):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return
        time.sleep(0.3)
    raise SystemExit(f"TIMEOUT esperando: {what}")


def step(msg): print(f"\n→ {msg}")
def ok(msg): print(f"   ✔ {msg}")


try:
    if CMS_DB.startswith("postgres"):
        import sqlalchemy as sa
        with sa.create_engine(CMS_DB).begin() as c:
            c.execute(sa.text("DROP SCHEMA public CASCADE; CREATE SCHEMA public;"))
    for f in (SITE / "src/content/posts").glob("*.md"):
        f.unlink()

    py = sys.executable
    for repo in ("usuario/blog", "usuario/usuario.github.io"):
        git("init", "-q", "--bare", str(REMOTES / f"{repo}.git"))
    cms_env = {"DATABASE_URL": CMS_DB, "JWT_SECRET": "x" * 40, "GENERATOR_URL": "http://127.0.0.1:8001", "METRICS_URL": "http://127.0.0.1:8002/graphql",
               "METRICS_API_KEY": K["METRICS_API_KEY"], "SERVICE_API_KEY": K["SERVICE_API_KEY"], "WEBHOOK_SECRET": K["WEBHOOK_SECRET"]}
    run("cms-api", [py, "-m", "app.cli", "create-admin", "--email", "admin@test.com", "--password", "secreto123"], cms_env, wait=True)
    run("cms-api", [py, "-m", "uvicorn", "app.main:app", "--port", "8000"], cms_env)
    run("builder-api", [py, "-m", "uvicorn", "app.main:app", "--port", "8001"],
        {"DATABASE_URL": f"sqlite:///{TMP}/builder.db", "CMS_URL": "http://127.0.0.1:8000", "CMS_API_KEY": K["SERVICE_API_KEY"],
         "WEBHOOK_SECRET": K["WEBHOOK_SECRET"], "SERVICE_API_KEY": "k-builder", "SITE_DIR": str(SITE),
         "METRICS_PUBLIC_URL": "http://127.0.0.1:8002/graphql",
         # GitHub Pages simulado con repositorios locales: github_base_url=file://…  (en producción es https://github.com)
         "GITHUB_TOKEN": "token-de-prueba", "GITHUB_BASE_URL": f"file://{REMOTES}", "BLOG_PAGES_REPO": "usuario/blog", "LANDING_PAGES_REPO": "usuario/usuario.github.io"})
    run("metrics-api", [py, "tests/run_with_mongomock.py"], {"BLOG_ORIGINS": BLOG_ORIGIN, "METRICS_API_KEY": K["METRICS_API_KEY"]})
    for url, name in (("http://127.0.0.1:8000/health", "CMS"), ("http://127.0.0.1:8001/health", "Builder"), ("http://127.0.0.1:8002/health", "Métricas")):
        wait_health(url, name)
    step("Las 3 APIs arrancaron"); ok("CMS :8000, Builder :8001, Métricas :8002")

    cms = httpx.Client(base_url="http://127.0.0.1:8000", timeout=15)
    tok = cms.post("/auth/login", json={"email": "admin@test.com", "password": "secreto123"}).json()["access_token"]
    H = {"Authorization": f"Bearer {tok}"}

    step("Crear post (borrador)")
    post = cms.post("/api/posts", headers=H, json={"title": "Mi primer post", "excerpt": "Resumen", "body_md": "# Hola\n\nEste es el **primer** post."}).json()
    assert post["status"] == "draft"; ok(f"post {post['id']} slug={post['slug']}")
    time.sleep(1.5)
    assert not (SITE / "dist/posts" / post["slug"]).exists(); ok("un borrador NO está en el sitio")

    step("Publicar → webhook → Builder → Astro")
    assert cms.post(f"/api/posts/{post['id']}/publish", headers=H).status_code == 200
    page = SITE / "dist/posts" / post["slug"] / "index.html"
    wait_for(lambda: "primer" in read(page), "que Astro genere el post")
    html = page.read_text()
    assert "<strong>primer</strong>" in html; ok("HTML generado con el Markdown renderizado")
    metrics_url = re.search(r'metricsUrl = "([^"]+)"', html).group(1)
    post_id_in_html = int(re.search(r"postId = (\d+)", html).group(1))
    assert metrics_url == "http://127.0.0.1:8002/graphql" and post_id_in_html == post["id"]
    ok(f"el script del post apunta a Métricas ({metrics_url}) con postId={post_id_in_html}")

    wait_for(lambda: "primer" in gh_show("usuario/blog", "posts/mi-primer-post/index.html"), "que el Builder publique en gh-pages")
    assert gh_has("usuario/blog", ".nojekyll") and 'href="/blog/posts/mi-primer-post/"' in gh_show("usuario/blog", "index.html")
    ok("publicado en la rama gh-pages: tiene .nojekyll y los enlaces llevan la ruta base /blog/")

    step("El lector abre el post: el navegador envía la visita a Métricas")
    import uuid
    m = httpx.Client(timeout=10)
    q = 'mutation($p:Int!,$s:String!){ track(postId:$p, sessionId:$s){ accepted } }'
    ua = {"User-Agent": "Mozilla/5.0 Firefox/130", "Origin": BLOG_ORIGIN}
    sess = str(uuid.uuid4())
    r1 = m.post(metrics_url, json={"query": q, "variables": {"p": post_id_in_html, "s": sess}}, headers=ua).json()
    r2 = m.post(metrics_url, json={"query": q, "variables": {"p": post_id_in_html, "s": sess}}, headers=ua).json()
    r3 = m.post(metrics_url, json={"query": q, "variables": {"p": post_id_in_html, "s": str(uuid.uuid4())}}, headers=ua).json()
    assert [r["data"]["track"]["accepted"] for r in (r1, r2, r3)] == [True, False, True]
    ok("visita aceptada · repetida de la misma sesión ignorada · otra sesión aceptada")

    step("El panel pide las estadísticas AL CMS (con su JWT, sin conocer la API key de Métricas)")
    st = cms.get(f"/api/posts/{post['id']}/stats", headers=H)
    assert st.status_code == 200 and st.json()["views"] == 2 and st.json()["unique_sessions"] == 2, st.text
    assert "k-metrics" not in st.text; ok(f"GET /api/posts/{post['id']}/stats → {st.json()}")
    assert cms.get(f"/api/posts/{post['id']}/stats").status_code == 401; ok("sin JWT: 401")

    step("Editar el post publicado → rebuild")
    cms.patch(f"/api/posts/{post['id']}", json={"title": "Título editado"}, headers=H)
    wait_for(lambda: "Título editado" in read(page), "rebuild con el título nuevo"); ok("el sitio muestra el título editado")

    step("Despublicar → el post sale del sitio (y de la caché de Astro)")
    cms.post(f"/api/posts/{post['id']}/unpublish", headers=H)
    gone = lambda: not gh_has("usuario/blog", "posts/mi-primer-post/index.html")
    wait_for(gone, "que gh-pages ya no tenga el post"); ok("la rama gh-pages ya no contiene el post despublicado")
    idx = SITE / "dist/index.html"
    wait_for(lambda: idx.exists() and "Título editado" not in read(idx) and not page.exists(), "que el post salga del sitio")
    ok("ya no está en dist/ ni en la portada")

    step("Seguridad")
    assert httpx.post("http://127.0.0.1:8001/webhook/cms-published", json={"event": "post.published", "post_id": 1},
                      headers={"X-Webhook-Secret": "mal"}).status_code == 401; ok("webhook con secreto falso → 401")
    assert m.post(metrics_url, json={"query": "{ ranking { postId } }"}).status_code == 401; ok("query de Métricas sin API key → 401")

    print("\n✅ E2E COMPLETO: CMS → Builder → Astro → Métricas → CMS (/stats)")
finally:
    for p in procs:
        p.terminate()
    for p in procs:
        try: p.wait(5)
        except Exception: p.kill()
    for f in (SITE / "src/content/posts").glob("*.md"):
        f.unlink()
