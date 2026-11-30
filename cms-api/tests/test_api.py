SERVICE = {"X-API-Key": "dev-api-key"}


def new_post(client, auth, **over):
    body = {"title": "Mi primer post", "body_md": "# Hola", **over}
    return client.post("/api/posts", json=body, headers=auth)


def test_login_ok_y_error(client):
    assert client.post("/auth/login", json={"email": "admin@test.com", "password": "secreto123"}).status_code == 200
    r = client.post("/auth/login", json={"email": "admin@test.com", "password": "mala"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "UNAUTHORIZED"


def test_crear_post_queda_en_draft(client, auth):
    r = new_post(client, auth)
    assert r.status_code == 201
    data = r.json()
    assert data["slug"] == "mi-primer-post" and data["status"] == "draft"
    assert data["created_at"].endswith("Z")


def test_slug_duplicado_409(client, auth):
    new_post(client, auth)
    r = new_post(client, auth)
    assert r.status_code == 409 and r.json()["error"]["code"] == "CONFLICT"


def test_validacion_422_con_formato_comun(client, auth):
    r = client.post("/api/posts", json={"title": ""}, headers=auth)
    err = r.json()["error"]
    assert r.status_code == 422 and err["code"] == "VALIDATION_ERROR" and "body_md" in err["details"]


def test_sin_token_401(client):
    assert client.post("/api/posts", json={"title": "x", "body_md": "y"}).status_code == 401
    assert client.get("/api/posts").status_code == 401


def test_publicar_dispara_webhook(client, auth, calls):
    pid = new_post(client, auth).json()["id"]
    r = client.post(f"/api/posts/{pid}/publish", headers=auth)
    assert r.status_code == 200 and r.json()["status"] == "published" and r.json()["published_at"]
    assert calls == [("post.published", pid)]


def test_despublicar_dispara_webhook(client, auth, calls):
    pid = new_post(client, auth).json()["id"]
    client.post(f"/api/posts/{pid}/publish", headers=auth)
    r = client.post(f"/api/posts/{pid}/unpublish", headers=auth)
    assert r.json()["status"] == "draft"
    assert calls[-1] == ("post.unpublished", pid)


def test_api_key_solo_ve_publicados(client, auth):
    a = new_post(client, auth, title="Publicado").json()["id"]
    new_post(client, auth, title="Borrador")
    client.post(f"/api/posts/{a}/publish", headers=auth)
    r = client.get("/api/posts?status=draft", headers=SERVICE)  # el filtro se ignora para servicios
    assert r.json()["count"] == 1 and r.json()["results"][0]["id"] == a
    assert client.get(f"/api/posts/{a}", headers=SERVICE).status_code == 200
    assert client.get("/api/posts", headers={"X-API-Key": "mala"}).status_code == 401


def test_editar_post_publicado_regenera(client, auth, calls):
    pid = new_post(client, auth).json()["id"]
    client.post(f"/api/posts/{pid}/publish", headers=auth)
    calls.clear()
    r = client.patch(f"/api/posts/{pid}", json={"title": "Nuevo título"}, headers=auth)
    assert r.json()["title"] == "Nuevo título"
    assert calls == [("post.published", pid)]


def test_editar_borrador_no_dispara_webhook(client, auth, calls):
    pid = new_post(client, auth).json()["id"]
    client.patch(f"/api/posts/{pid}", json={"excerpt": "resumen"}, headers=auth)
    assert calls == []


def test_categorias_tags_y_filtros(client, auth):
    cat = client.post("/api/categories", json={"name": "Tecnología"}, headers=auth).json()
    tag = client.post("/api/tags", json={"name": "Python"}, headers=auth).json()
    assert cat["slug"] == "tecnologia"
    assert client.post("/api/tags", json={"name": "python"}, headers=auth).status_code == 409
    new_post(client, auth, category_ids=[cat["id"]], tag_ids=[tag["id"]])
    new_post(client, auth, title="Otro")
    r = client.get("/api/posts?tag=python&category=tecnologia", headers=auth).json()
    assert r["count"] == 1 and r["results"][0]["tags"][0]["slug"] == "python"
    assert new_post(client, auth, title="X", tag_ids=[999]).status_code == 422


def test_paginacion(client, auth):
    for i in range(5):
        new_post(client, auth, title=f"Post {i}")
    r = client.get("/api/posts?page=2&page_size=2", headers=auth).json()
    assert r["count"] == 5 and len(r["results"]) == 2 and r["page"] == 2


def test_status_invalido_422(client, auth):
    assert client.get("/api/posts?status=nada", headers=auth).status_code == 422


def test_no_se_puede_eliminar_un_post_publicado(client, auth, calls):
    pid = new_post(client, auth).json()["id"]
    client.post(f"/api/posts/{pid}/publish", headers=auth)
    r = client.delete(f"/api/posts/{pid}", headers=auth)
    assert r.status_code == 409 and r.json()["error"]["code"] == "CONFLICT"
    client.post(f"/api/posts/{pid}/unpublish", headers=auth)  # vuelve a borrador, pero ya fue publicado
    assert client.delete(f"/api/posts/{pid}", headers=auth).status_code == 409


def test_borrador_nunca_publicado_si_se_elimina(client, auth):
    pid = new_post(client, auth).json()["id"]
    assert client.delete(f"/api/posts/{pid}", headers=auth).status_code == 204
    assert client.get(f"/api/posts/{pid}", headers=auth).status_code == 404


def test_archivar_oculta_al_publico_y_avisa(client, auth, calls):
    pid = new_post(client, auth).json()["id"]
    client.post(f"/api/posts/{pid}/publish", headers=auth)
    r = client.post(f"/api/posts/{pid}/archive", headers=auth)
    assert r.json()["status"] == "archived"
    assert calls[-1] == ("post.unpublished", pid)
    assert client.get("/api/posts", headers=SERVICE).json()["count"] == 0
    assert client.get("/api/posts?status=archived", headers=auth).json()["count"] == 1


def test_restaurar_y_no_publicar_archivado(client, auth):
    pid = new_post(client, auth).json()["id"]
    client.post(f"/api/posts/{pid}/archive", headers=auth)
    assert client.post(f"/api/posts/{pid}/publish", headers=auth).status_code == 409
    assert client.post(f"/api/posts/{pid}/restore", headers=auth).json()["status"] == "draft"
    assert client.post(f"/api/posts/{pid}/restore", headers=auth).status_code == 409


def test_previsualizacion_de_borrador(client, auth):
    pid = new_post(client, auth, body_md="# Hola\n\n**negrita**").json()["id"]
    r = client.get(f"/api/posts/{pid}/preview", headers=auth)
    assert r.status_code == 200 and "<h1>Hola</h1>" in r.json()["body_html"]
    assert client.get(f"/api/posts/{pid}/preview", headers=SERVICE).status_code == 401


def test_webhook_reintenta_y_envia_secreto(monkeypatch):
    import httpx

    from app.core.config import settings
    from app.services import webhook_service

    monkeypatch.setattr(settings, "generator_url", "http://gen:8001")
    monkeypatch.setattr(settings, "webhook_retry_delays", [0.01, 0.01, 0.01])
    intentos = []

    def fake_post(url, json, headers, timeout):
        intentos.append((url, json["event"], headers["X-Webhook-Secret"]))
        if len(intentos) < 3:
            raise httpx.ConnectError("caído")
        return httpx.Response(202)

    monkeypatch.setattr(httpx, "post", fake_post)
    webhook_service.notify_generator("post.published", 7)
    assert len(intentos) == 3
    assert intentos[0] == ("http://gen:8001/webhook/cms-published", "post.published", settings.webhook_secret)
