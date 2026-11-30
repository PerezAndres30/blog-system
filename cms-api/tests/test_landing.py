"""Landing: textos, tecnologías, cursos y certificados, eventos, proyectos, exportación y publicación."""
import pytest

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models import User
from app.services.landing_service import LandingService

API_KEY = {"X-API-Key": "dev-api-key"}
L = "/api/landing"


@pytest.fixture()
def editor(client):
    with SessionLocal() as db:
        db.add(User(email="ed@test.com", password_hash=hash_password("secreto123"), role="editor"))
        db.commit()
    r = client.post("/auth/login", json={"email": "ed@test.com", "password": "secreto123"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture()
def seeded(client):
    with SessionLocal() as db:
        return LandingService(db, lambda e, p=None: None).seed()


def tech(client, auth, name="React", **kw):
    r = client.post(f"{L}/technologies", json={"name": name, "image_url": f"/img/{name.lower()}.png", **kw}, headers=auth)
    assert r.status_code == 201, r.text
    return r.json()


# ---------- permisos ----------
def test_sin_sesion_401(client):
    assert client.get(f"{L}/profile").status_code == 401
    assert client.get(f"{L}/technologies").status_code == 401
    assert client.post(f"{L}/publish").status_code == 401


def test_editor_lee_pero_no_escribe_403(client, auth, editor):
    t = tech(client, auth)
    assert client.get(f"{L}/technologies", headers=editor).status_code == 200
    assert client.get(f"{L}/profile", headers=editor).status_code == 200
    body = {"name": "Vue", "image_url": "/img/vue.png"}
    assert client.post(f"{L}/technologies", json=body, headers=editor).status_code == 403
    assert client.patch(f"{L}/technologies/{t['id']}", json={"name": "X"}, headers=editor).status_code == 403
    assert client.delete(f"{L}/technologies/{t['id']}", headers=editor).status_code == 403
    assert client.put(f"{L}/technologies/order", json={"ids": [t["id"]]}, headers=editor).status_code == 403
    assert client.patch(f"{L}/profile", json={"hero": {"tagline": "x"}}, headers=editor).status_code == 403
    assert client.post(f"{L}/publish", headers=editor).status_code == 403
    r = client.post(f"{L}/technologies", json=body, headers=editor)
    assert r.json()["error"]["code"] == "FORBIDDEN"


# ---------- textos de la presentación ----------
def test_perfil_por_defecto_es_el_contenido_actual_de_la_landing(client, auth):
    p = client.get(f"{L}/profile", headers=auth).json()
    assert p["site"]["name"] == "Andrés Pérez" and p["hero"]["title_lines"] == ["Andrés", "Pérez"]
    assert [n["label"] for n in p["nav"]][0] == "Sobre mí"


def test_patch_cambia_solo_lo_enviado(client, auth):
    before = client.get(f"{L}/profile", headers=auth).json()
    r = client.patch(f"{L}/profile", json={"hero": {"tagline": "Nuevo lema"}, "sections": {"skills": {"title": "Mi stack"}}}, headers=auth)
    assert r.status_code == 200
    after = r.json()
    assert after["hero"]["tagline"] == "Nuevo lema" and after["sections"]["skills"]["title"] == "Mi stack"
    assert after["hero"]["description"] == before["hero"]["description"]          # lo demás intacto
    assert after["sections"]["skills"]["eyebrow"] == before["sections"]["skills"]["eyebrow"]
    assert client.get(f"{L}/profile", headers=auth).json() == after                # persistió


def test_listas_del_perfil_se_reemplazan_completas(client, auth):
    r = client.patch(f"{L}/profile", json={"hero": {"title_lines": ["Solo una línea"]}, "nav": [{"label": "Inicio", "href": "#"}]}, headers=auth)
    assert r.json()["hero"]["title_lines"] == ["Solo una línea"] and r.json()["nav"] == [{"label": "Inicio", "href": "#"}]


def test_put_reemplaza_todo(client, auth):
    p = client.get(f"{L}/profile", headers=auth).json()
    p["site"]["footer"] = "© 2027 Otro pie"
    r = client.put(f"{L}/profile", json=p, headers=auth)
    assert r.status_code == 200 and r.json()["site"]["footer"] == "© 2027 Otro pie"
    del p["hero"]
    assert client.put(f"{L}/profile", json=p, headers=auth).status_code == 422


@pytest.mark.parametrize("patch", [
    {"site": {"whatsapp": "javascript:alert(1)"}},
    {"hero": {"cta_href": "data:text/html;base64,AAAA"}},
    {"nav": [{"label": "X", "href": "//evil.com"}]},
    {"hero": {"title_lines": ["a", "b", "c", "d", "e"]}},
    {"hero": {"tagline": ""}},
])
def test_perfil_rechaza_datos_peligrosos_o_invalidos_422(client, auth, patch):
    r = client.patch(f"{L}/profile", json=patch, headers=auth)
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"
    assert client.get(f"{L}/profile", headers=auth).json()["hero"]["tagline"] == "Build. Scale. Optimize."  # no se guardó nada


# ---------- tecnologías ----------
def test_crud_de_tecnologias(client, auth):
    a, b = tech(client, auth, "React"), tech(client, auth, "Docker", image_width=200, image_height=100)
    assert (a["position"], b["position"]) == (1, 2) and a["image_width"] == 360
    assert [t["name"] for t in client.get(f"{L}/technologies", headers=auth).json()] == ["React", "Docker"]
    r = client.patch(f"{L}/technologies/{a['id']}", json={"name": "React 19", "image_width": 400}, headers=auth)
    assert r.json()["name"] == "React 19" and r.json()["image_width"] == 400 and r.json()["image_url"] == "/img/react.png"
    assert client.get(f"{L}/technologies/{a['id']}", headers=auth).json()["name"] == "React 19"
    assert client.delete(f"{L}/technologies/{a['id']}", headers=auth).status_code == 204
    assert client.get(f"{L}/technologies/{a['id']}", headers=auth).status_code == 404
    assert client.delete(f"{L}/technologies/{a['id']}", headers=auth).status_code == 404
    assert len(client.get(f"{L}/technologies", headers=auth).json()) == 1


def test_nombre_duplicado_409_sin_importar_mayusculas(client, auth):
    a = tech(client, auth, "React")
    r = client.post(f"{L}/technologies", json={"name": "react", "image_url": "/img/x.png"}, headers=auth)
    assert r.status_code == 409 and r.json()["error"]["code"] == "CONFLICT"
    b = tech(client, auth, "Vue")
    assert client.patch(f"{L}/technologies/{b['id']}", json={"name": "REACT"}, headers=auth).status_code == 409
    assert client.patch(f"{L}/technologies/{a['id']}", json={"name": "React"}, headers=auth).status_code == 200  # él mismo sí


@pytest.mark.parametrize("url", ["javascript:alert(1)", "//evil.com/x.png", "http://insegura.com/x.png", "/img/../../etc/passwd", "img/sin-barra.png", "/img/con espacio.png"])
def test_imagen_con_url_insegura_422(client, auth, url):
    r = client.post(f"{L}/technologies", json={"name": "X", "image_url": url}, headers=auth)
    assert r.status_code == 422


def test_imagen_remota_https_permitida(client, auth):
    assert client.post(f"{L}/technologies", json={"name": "X", "image_url": "https://cdn.example.com/x.png"}, headers=auth).status_code == 201


def test_reordenar(client, auth):
    ids = [tech(client, auth, n)["id"] for n in ("A", "B", "C")]
    r = client.put(f"{L}/technologies/order", json={"ids": [ids[2], ids[0], ids[1]]}, headers=auth)
    assert [t["name"] for t in r.json()] == ["C", "A", "B"]
    assert [t["name"] for t in client.get(f"{L}/technologies", headers=auth).json()] == ["C", "A", "B"]
    for bad in ([ids[0]], [ids[0], ids[0], ids[1]], ids + [999]):
        assert client.put(f"{L}/technologies/order", json={"ids": bad}, headers=auth).status_code == 422


# ---------- cursos y certificados ----------
def cred(client, auth, kind, title, year="2026"):
    r = client.post(f"{L}/credentials", json={"kind": kind, "title": title, "issuer": "Quien sea", "year": year}, headers=auth)
    assert r.status_code == 201, r.text
    return r.json()


def test_cursos_y_certificados_se_filtran_por_tipo(client, auth):
    cred(client, auth, "course", "Curso 1")
    cred(client, auth, "certificate", "Cert 1")
    cred(client, auth, "course", "Curso 2")
    assert [c["title"] for c in client.get(f"{L}/credentials?kind=course", headers=auth).json()] == ["Curso 1", "Curso 2"]
    assert [c["title"] for c in client.get(f"{L}/credentials?kind=certificate", headers=auth).json()] == ["Cert 1"]
    assert len(client.get(f"{L}/credentials", headers=auth).json()) == 3
    assert client.get(f"{L}/credentials?kind=otro", headers=auth).status_code == 422
    assert client.post(f"{L}/credentials", json={"kind": "otro", "title": "x", "issuer": "y", "year": "1"}, headers=auth).status_code == 422


def test_reordenar_un_tipo_no_mueve_el_otro(client, auth):
    c1, k1, c2 = cred(client, auth, "course", "C1"), cred(client, auth, "certificate", "K1"), cred(client, auth, "course", "C2")
    client.put(f"{L}/credentials/order?kind=course", json={"ids": [c2["id"], c1["id"]]}, headers=auth)
    assert [c["title"] for c in client.get(f"{L}/credentials", headers=auth).json()] == ["C2", "K1", "C1"]
    assert client.put(f"{L}/credentials/order?kind=course", json={"ids": [c1["id"], k1["id"]]}, headers=auth).status_code == 422


def test_un_curso_se_puede_reclasificar_como_certificado(client, auth):
    c = cred(client, auth, "course", "Algo")
    assert client.patch(f"{L}/credentials/{c['id']}", json={"kind": "certificate"}, headers=auth).json()["kind"] == "certificate"


# ---------- eventos y proyectos ----------
def test_eventos_y_proyectos(client, auth):
    ev = {"tag": "Hackathon", "title": "Hackathon 2026", "description": "Segundo lugar", "image_url": "/img/h.jpg", "image_alt": "Equipo en el escenario"}
    e = client.post(f"{L}/events", json=ev, headers=auth).json()
    assert e["image_width"] == 1600 and e["image_height"] == 1200
    assert client.post(f"{L}/events", json=ev, headers=auth).status_code == 409
    assert client.patch(f"{L}/events/{e['id']}", json={"description": "Primer lugar"}, headers=auth).json()["description"] == "Primer lugar"
    assert client.post(f"{L}/events", json={**ev, "title": "Otro", "image_alt": ""}, headers=auth).status_code == 422  # alt obligatorio

    p = client.post(f"{L}/projects", json={"title": "DeepSky", "description": "Astronomía", "tech": ["Java", "React"]}, headers=auth).json()
    assert p["tech"] == ["Java", "React"]
    assert client.patch(f"{L}/projects/{p['id']}", json={"tech": ["Java"]}, headers=auth).json()["tech"] == ["Java"]
    assert client.post(f"{L}/projects", json={"title": "X", "description": "Y", "tech": ["t"] * 13}, headers=auth).status_code == 422


# ---------- exportación ----------
def test_exportar_con_los_datos_de_partida(client, auth, seeded):
    assert seeded == {"technologies": 8, "credentials": 7, "events": 1, "projects": 4}
    c = client.get(f"{L}/content", headers=auth).json()
    assert [s["name"] for s in c["skills"]][:3] == ["Java", "Python", "C++"] and c["skills"][0] == {"name": "Java", "src": "/img/tech-java.png", "w": 194, "h": 360}
    assert [p["index"] for p in c["projects"]] == ["01", "02", "03", "04"] and c["projects"][0]["tech"][:2] == ["Java", "Javalin"]
    assert c["events"][0]["image"] == {"src": "/img/expociencia.jpg", "alt": c["events"][0]["image"]["alt"], "w": 1600, "h": 1200}
    assert len(c["certifications"]) == 7 and {x["kind"] for x in c["certifications"]} == {"course", "certificate"}
    assert c["hero"]["titleLines"] == ["Andrés", "Pérez"] and c["hero"]["cta"] == {"label": "Ver mis proyectos", "href": "#proyectos"}
    assert c["skillsSection"]["title"] == "Lenguajes y tecnologías" and c["certsSection"]["eyebrow"] == "Formación"
    assert set(c) == {"site", "nav", "hero", "skillsSection", "skills", "projectsSection", "projects", "eventsSection", "events", "certsSection", "certifications"}


def test_la_exportacion_refleja_los_cambios_y_renumera_proyectos(client, auth, seeded):
    skills = client.get(f"{L}/technologies", headers=auth).json()
    client.delete(f"{L}/technologies/{skills[0]['id']}", headers=auth)           # quita Java
    tech(client, auth, "Docker")
    projects = client.get(f"{L}/projects", headers=auth).json()
    client.delete(f"{L}/projects/{projects[0]['id']}", headers=auth)             # quita DeepSky
    client.patch(f"{L}/profile", json={"hero": {"tagline": "Otro"}}, headers=auth)
    c = client.get(f"{L}/content", headers=auth).json()
    assert [s["name"] for s in c["skills"]][0] == "Python" and c["skills"][-1]["name"] == "Docker" and len(c["skills"]) == 8
    assert [p["index"] for p in c["projects"]] == ["01", "02", "03"] and c["projects"][0]["title"] == "MiniCatálogo"
    assert c["hero"]["tagline"] == "Otro"


def test_el_builder_lee_el_contenido_con_su_api_key(client, auth, seeded):
    assert client.get(f"{L}/content", headers=API_KEY).status_code == 200
    assert client.get(f"{L}/content", headers={"X-API-Key": "mala"}).status_code == 401
    assert client.get(f"{L}/content").status_code == 401
    assert client.get(f"{L}/technologies", headers=API_KEY).status_code == 401          # la clave solo sirve para /content
    assert client.post(f"{L}/technologies", json={"name": "X", "image_url": "/x.png"}, headers=API_KEY).status_code == 401


def test_los_datos_de_partida_no_cuentan_como_cambios_pendientes(client, auth, seeded):
    assert client.get(f"{L}/status", headers=auth).json()["has_unpublished_changes"] is False


def test_seed_no_pisa_datos_sin_force(client, auth, seeded):
    with SessionLocal() as db:
        svc = LandingService(db, lambda e, p=None: None)
        with pytest.raises(Exception) as exc:
            svc.seed()
        assert "ya tiene contenido" in str(exc.value)
        assert svc.seed(force=True)["technologies"] == 8


# ---------- publicar ----------
def test_los_cambios_se_guardan_y_se_publican_aparte(client, auth, calls):
    st = client.get(f"{L}/status", headers=auth).json()
    assert st == {"has_unpublished_changes": False, "changed_at": None, "published_at": None}
    tech(client, auth)
    assert calls == []                                                            # guardar NO avisa al Builder
    st = client.get(f"{L}/status", headers=auth).json()
    assert st["has_unpublished_changes"] is True and st["changed_at"].endswith("Z")
    r = client.post(f"{L}/publish", headers=auth)
    assert r.status_code == 202 and r.json()["has_unpublished_changes"] is False and r.json()["published_at"]
    assert calls == [("landing.updated", None)]
    client.patch(f"{L}/profile", json={"hero": {"tagline": "otra vez"}}, headers=auth)
    assert client.get(f"{L}/status", headers=auth).json()["has_unpublished_changes"] is True


# ---------- aviso al Builder ----------
def test_el_aviso_de_la_landing_no_lleva_post_id(monkeypatch):
    import json

    from app.core.config import settings
    from app.services import webhook_service

    sent = []
    monkeypatch.setattr(settings, "generator_url", "http://builder.test")
    monkeypatch.setattr(webhook_service.httpx, "post", lambda url, content=None, json=None, headers=None, timeout=None: sent.append((url, content, json, headers)) or type("R", (), {"status_code": 202})())
    webhook_service.notify_generator("landing.updated", None)
    webhook_service.notify_generator("post.published", 7)
    assert len(sent) == 2
    body0 = sent[0][2] if sent[0][2] is not None else json.loads(sent[0][1])
    body1 = sent[1][2] if sent[1][2] is not None else json.loads(sent[1][1])
    assert body0["event"] == "landing.updated" and "post_id" not in body0
    assert body1["event"] == "post.published" and body1["post_id"] == 7
