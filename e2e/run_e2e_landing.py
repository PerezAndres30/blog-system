"""Prueba de extremo a extremo de la LANDING con procesos reales:

  CMS (edita landing) ──POST /api/landing/publish──▶ webhook landing.updated ──▶ Builder
      ──▶ lib/content.generated.json ──▶ `npm run build` de Next.js (exportación estática) ──▶ rama gh-pages con la landing

Requisitos: dependencias de CMS y Builder, y `npm ci` hecho en landing/.   Uso:  python e2e/run_e2e_landing.py
La publicación en GitHub Pages se simula con un repositorio git local (GITHUB_BASE_URL=file://…); se verifica la rama gh-pages.
"""
import os, pathlib, shutil, subprocess, sys, tempfile, time
import httpx

ROOT = pathlib.Path(__file__).resolve().parents[1]
LANDING = ROOT / "landing"
JSON_FILE = LANDING / "lib" / "content.generated.json"
BACKUP = pathlib.Path(tempfile.mkdtemp(prefix="landing_bak_")) / "content.generated.json"
TMP = pathlib.Path(tempfile.mkdtemp(prefix="e2e_landing_"))
CMS_DB = os.getenv("E2E_DATABASE_URL", f"sqlite:///{TMP}/cms.db")   # con PostgreSQL: E2E_DATABASE_URL=postgresql+psycopg://cms:cms@localhost:5432/cms (¡borra esa base!)
REMOTES = TMP / "remotes"
procs: list[subprocess.Popen] = []


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout


def gh_show(repo, path):
    r = subprocess.run(["git", "--git-dir", str(REMOTES / f"{repo}.git"), "show", f"gh-pages:{path}"], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ""


def gh_has(repo, path):
    return subprocess.run(["git", "--git-dir", str(REMOTES / f"{repo}.git"), "cat-file", "-e", f"gh-pages:{path}"], capture_output=True).returncode == 0


def run(cwd, args, env, wait=False):
    full = {**os.environ, **env}
    if wait:
        subprocess.run(args, cwd=ROOT / cwd, env=full, check=True, capture_output=True)
        return
    procs.append(subprocess.Popen(args, cwd=ROOT / cwd, env=full, stdout=open(f"/tmp/e2el_{cwd}.log", "w"), stderr=subprocess.STDOUT))


def wait_health(url, name):
    for _ in range(80):
        try:
            if httpx.get(url, timeout=1).status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.25)
    raise SystemExit(f"{name} no arrancó; mira /tmp/e2el_*.log")


def read(path):
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return ""


def wait_for(cond, what, timeout=150):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return
        time.sleep(0.4)
    raise SystemExit(f"TIMEOUT esperando: {what}")


def step(m): print(f"\n→ {m}")
def ok(m): print(f"   ✔ {m}")


shutil.copy(JSON_FILE, BACKUP)
try:
    py = sys.executable
    git("init", "-q", "--bare", str(REMOTES / "usuario/mi-landing.git"))
    if CMS_DB.startswith("postgres"):
        import sqlalchemy as sa
        with sa.create_engine(CMS_DB).begin() as c:
            c.execute(sa.text("DROP SCHEMA public CASCADE; CREATE SCHEMA public;"))
    cms_env = {"DATABASE_URL": CMS_DB, "JWT_SECRET": "x" * 40, "GENERATOR_URL": "http://127.0.0.1:8001",
               "SERVICE_API_KEY": "k-cms", "WEBHOOK_SECRET": "w-secret"}
    run("cms-api", [py, "-m", "app.cli", "create-admin", "--email", "admin@test.com", "--password", "secreto123"], cms_env, wait=True)
    run("cms-api", [py, "-m", "app.cli", "seed-landing"], cms_env, wait=True)
    run("cms-api", [py, "-m", "uvicorn", "app.main:app", "--port", "8000"], cms_env)
    run("builder-api", [py, "-m", "uvicorn", "app.main:app", "--port", "8001"],
        {"DATABASE_URL": f"sqlite:///{TMP}/builder.db", "CMS_URL": "http://127.0.0.1:8000", "CMS_API_KEY": "k-cms", "WEBHOOK_SECRET": "w-secret",
         "SERVICE_API_KEY": "k-builder", "LANDING_DIR": str(LANDING),
         "GITHUB_TOKEN": "token-de-prueba", "GITHUB_BASE_URL": f"file://{REMOTES}", "LANDING_PAGES_REPO": "usuario/mi-landing"})  # → https://usuario.github.io/mi-landing/
    wait_health("http://127.0.0.1:8000/health", "CMS"); wait_health("http://127.0.0.1:8001/health", "Builder")
    step("CMS y Builder arrancaron, landing cargada con el contenido actual (seed-landing)")

    cms = httpx.Client(base_url="http://127.0.0.1:8000", timeout=15)
    H = {"Authorization": "Bearer " + cms.post("/auth/login", json={"email": "admin@test.com", "password": "secreto123"}).json()["access_token"]}
    st = cms.get("/api/landing/status", headers=H).json()
    assert st["has_unpublished_changes"] is False; ok(f"sin cambios pendientes: {st}")
    before = JSON_FILE.read_text(encoding="utf-8")

    step("Editar la landing en el CMS: textos, tecnologías, certificados y eventos")
    TAGLINE = "Diseño, construyo y despliego"
    assert cms.patch("/api/landing/profile", headers=H, json={"hero": {"tagline": TAGLINE}}).status_code == 200; ok("texto de presentación (hero.tagline)")
    techs = cms.get("/api/landing/technologies", headers=H).json()
    assert len(techs) == 8
    assert cms.delete(f"/api/landing/technologies/{techs[0]['id']}", headers=H).status_code == 204; ok(f"tecnología eliminada: {techs[0]['name']}")
    new = cms.post("/api/landing/technologies", headers=H, json={"name": "Docker", "image_url": "/img/tech-java.png", "image_width": 194, "image_height": 360}).json()
    ok(f"tecnología agregada: {new['name']} (total {len(cms.get('/api/landing/technologies', headers=H).json())})")
    cms.post("/api/landing/credentials", headers=H, json={"kind": "certificate", "title": "Certificado de Prueba E2E", "issuer": "Academia", "year": "2026"})
    cms.post("/api/landing/events", headers=H, json={"tag": "Hackathon", "title": "Hackathon E2E 2026", "description": "Segundo lugar", "image_url": "/img/expociencia.jpg", "image_alt": "Equipo"})
    ok("certificado y evento agregados")
    st = cms.get("/api/landing/status", headers=H).json()
    assert st["has_unpublished_changes"] is True; ok("el CMS marca «cambios sin publicar»")
    time.sleep(2)
    assert JSON_FILE.read_text(encoding="utf-8") == before; ok("guardar NO toca el sitio (el JSON de la landing sigue igual)")

    step("Publicar → webhook → Builder → content.generated.json → next build")
    assert cms.post("/api/landing/publish", headers=H).status_code == 202
    wait_for(lambda: TAGLINE in read(JSON_FILE), "que el Builder escriba el JSON nuevo")
    ok("el Builder descargó el contenido y escribió lib/content.generated.json")
    REPO = "usuario/mi-landing"
    wait_for(lambda: TAGLINE in gh_show(REPO, "index.html") and "Hackathon E2E 2026" in gh_show(REPO, "index.html"), "que el Builder publique la landing en gh-pages", timeout=240)
    page = gh_show(REPO, "index.html")
    assert "Docker" in page and "Certificado de Prueba E2E" in page; ok("la rama gh-pages tiene la landing con el texto nuevo, la tecnología, el certificado y el evento")
    assert gh_has(REPO, ".nojekyll"); ok("lleva .nojekyll (sin él GitHub Pages ignoraría la carpeta _next)")
    assert '/mi-landing/_next/' in page and 'src="/mi-landing/img/' in page and 'src="/img/' not in page
    ok("rutas base correctas: scripts, estilos e imágenes empiezan con /mi-landing/")
    assert f'alt="{techs[0]["name"]}' not in page; ok(f"la tecnología eliminada ({techs[0]['name']}) ya no aparece")
    st = cms.get("/api/landing/status", headers=H).json()
    assert st["has_unpublished_changes"] is False; ok("estado: todo publicado")

    step("Seguridad")
    assert httpx.post("http://127.0.0.1:8001/webhook/cms-published", json={"event": "landing.updated"}, headers={"X-Webhook-Secret": "mal"}).status_code == 401; ok("webhook falso → 401")
    assert cms.post("/api/landing/technologies", headers=H, json={"name": "X", "image_url": "javascript:alert(1)"}).status_code == 422; ok("imagen con javascript: → 422")
    assert cms.patch("/api/landing/profile", headers=H, json={"site": {"github": "javascript:alert(1)"}}).status_code == 422; ok("enlace con javascript: → 422")
    print("\n✅ E2E LANDING COMPLETO: CMS → publicar → Builder → Next.js")
finally:
    for p in procs:
        p.terminate()
    for p in procs:
        try: p.wait(5)
        except Exception: p.kill()
    shutil.copy(BACKUP, JSON_FILE)            # deja la landing como estaba
    shutil.rmtree(LANDING / ".next", ignore_errors=True)
    shutil.rmtree(LANDING / "out", ignore_errors=True)
