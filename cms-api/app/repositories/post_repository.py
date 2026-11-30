from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Category, Post, Tag


class PostRepository:
    def __init__(self, db: Session):
        self.db = db

    def get(self, post_id: int) -> Post | None:
        return self.db.get(Post, post_id)

    def slug_exists(self, slug: str, exclude_id: int | None = None) -> bool:
        q = select(Post.id).where(Post.slug == slug)
        if exclude_id is not None:
            q = q.where(Post.id != exclude_id)
        return self.db.scalar(q) is not None

    def search(
        self, *, status: str | None, category: str | None, tag: str | None, page: int, page_size: int
    ) -> tuple[list[Post], int]:
        q = select(Post)
        if status:
            q = q.where(Post.status == status)
        if category:
            q = q.where(Post.categories.any(Category.slug == category))
        if tag:
            q = q.where(Post.tags.any(Tag.slug == tag))
        total = self.db.scalar(select(func.count()).select_from(q.subquery())) or 0
        rows = self.db.scalars(
            q.order_by(Post.created_at.desc(), Post.id.desc()).offset((page - 1) * page_size).limit(page_size)
        )
        return list(rows), total

    def add(self, post: Post) -> Post:
        self.db.add(post)
        self.db.commit()
        return post

    def save(self, post: Post) -> Post:
        self.db.commit()
        return post

    def delete(self, post: Post) -> None:
        self.db.delete(post)
        self.db.commit()
