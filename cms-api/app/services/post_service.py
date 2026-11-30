from collections.abc import Callable

import markdown

from app.core.exceptions import ConflictError, NotFoundError, UnprocessableError
from app.core.utils import slugify, utcnow
from app.models import Post
from app.repositories.post_repository import PostRepository
from app.repositories.taxonomy_repository import CategoryRepository, TagRepository
from app.schemas.post import PostCreate, PostOut, PostPreview, PostUpdate

VALID_STATUS = {"draft", "published", "archived"}

Notifier = Callable[[str, int], None]  # (evento, post_id) -> avisa a la API de Orquestación


class PostService:
    """Reglas de negocio de los posts. No conoce HTTP ni SQL."""

    def __init__(self, posts: PostRepository, categories: CategoryRepository, tags: TagRepository, notify: Notifier):
        self.posts = posts
        self.categories = categories
        self.tags = tags
        self.notify = notify

    # ---------- consultas ----------
    def list_posts(self, *, status, category, tag, page, page_size, only_published: bool):
        if status is not None and status not in VALID_STATUS:
            raise UnprocessableError(f"status debe ser uno de {sorted(VALID_STATUS)}")
        if only_published:  # los servicios (API-Key) solo ven contenido publicado
            status = "published"
        rows, total = self.posts.search(status=status, category=category, tag=tag, page=page, page_size=page_size)
        return rows, total

    def get(self, post_id: int, *, only_published: bool = False) -> Post:
        post = self.posts.get(post_id)
        if post is None or (only_published and post.status != "published"):
            raise NotFoundError("Post no encontrado")
        return post

    def preview(self, post_id: int) -> PostPreview:
        post = self.get(post_id)
        data = PostOut.model_validate(post).model_dump()
        data["body_html"] = markdown.markdown(post.body_md, extensions=["fenced_code", "tables"])
        return PostPreview(**data)

    # ---------- escritura ----------
    def create(self, data: PostCreate, author_id: int) -> Post:
        slug = data.slug or slugify(data.title)
        if self.posts.slug_exists(slug):
            raise ConflictError(f"El slug '{slug}' ya existe")
        post = Post(
            title=data.title.strip(),
            slug=slug,
            excerpt=data.excerpt,
            body_md=data.body_md,
            cover_url=data.cover_url,
            status="draft",
            author_id=author_id,
            categories=self._categories(data.category_ids),
            tags=self._tags(data.tag_ids),
        )
        return self.posts.add(post)

    def update(self, post_id: int, data: PostUpdate) -> Post:
        post = self.get(post_id)
        fields = data.model_dump(exclude_unset=True)

        new_slug = fields.get("slug")
        if new_slug and new_slug != post.slug:
            if self.posts.slug_exists(new_slug, exclude_id=post.id):
                raise ConflictError(f"El slug '{new_slug}' ya existe")
            post.slug = new_slug
        for name in ("title", "excerpt", "body_md"):
            if fields.get(name) is not None:
                setattr(post, name, fields[name])
        if "cover_url" in fields:
            post.cover_url = fields["cover_url"]
        if fields.get("category_ids") is not None:
            post.categories = self._categories(fields["category_ids"])
        if fields.get("tag_ids") is not None:
            post.tags = self._tags(fields["tag_ids"])

        self.posts.save(post)
        if post.status == "published":
            self.notify("post.published", post.id)  # el sitio debe regenerarse
        return post

    def delete(self, post_id: int) -> None:
        post = self.get(post_id)
        if post.status != "draft" or post.published_at is not None:
            raise ConflictError("Un post que ya fue publicado no se puede eliminar; archívalo para ocultarlo al público")
        self.posts.delete(post)

    def publish(self, post_id: int) -> Post:
        post = self.get(post_id)
        if post.status == "archived":
            raise ConflictError("El post está archivado; restáuralo antes de publicarlo")
        post.status = "published"
        if post.published_at is None:
            post.published_at = utcnow()
        self.posts.save(post)
        self.notify("post.published", post.id)
        return post

    def unpublish(self, post_id: int) -> Post:
        post = self.get(post_id)
        was_published = post.status == "published"
        post.status = "draft"
        self.posts.save(post)
        if was_published:
            self.notify("post.unpublished", post.id)
        return post

    def archive(self, post_id: int) -> Post:
        post = self.get(post_id)
        was_published = post.status == "published"
        post.status = "archived"
        self.posts.save(post)
        if was_published:
            self.notify("post.unpublished", post.id)
        return post

    def restore(self, post_id: int) -> Post:
        post = self.get(post_id)
        if post.status != "archived":
            raise ConflictError("Solo se pueden restaurar posts archivados")
        post.status = "draft"
        return self.posts.save(post)

    # ---------- auxiliares ----------
    def _categories(self, ids: list[int]):
        return self._load(self.categories, ids, "Categorías")

    def _tags(self, ids: list[int]):
        return self._load(self.tags, ids, "Tags")

    @staticmethod
    def _load(repo, ids: list[int], label: str):
        ids = list(dict.fromkeys(ids))
        items = repo.get_many(ids)
        missing = set(ids) - {i.id for i in items}
        if missing:
            raise UnprocessableError(f"{label} inexistentes: {sorted(missing)}")
        return items
