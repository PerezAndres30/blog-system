import re
from pathlib import Path

import yaml

from app.core.config import settings
from app.core.exceptions import PipelineError

SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


class SiteWriter:
    """Convierte los posts del CMS en archivos Markdown con front matter para Astro."""

    def __init__(self, site_dir: str | None = None):
        self.posts_dir = Path(site_dir or settings.site_dir) / "src" / "content" / "posts"

    def write(self, posts: list[dict]) -> int:
        for post in posts:  # validar antes de tocar el disco
            if not SLUG.match(str(post.get("slug", ""))):
                raise PipelineError(f"Slug inválido en el post {post.get('id')}: {post.get('slug')!r}")
        self.posts_dir.mkdir(parents=True, exist_ok=True)
        for old in self.posts_dir.glob("*.md"):  # así los posts despublicados desaparecen del sitio
            old.unlink()
        for post in posts:
            (self.posts_dir / f"{post['slug']}.md").write_text(self._render(post), encoding="utf-8")
        return len(posts)

    @staticmethod
    def _render(post: dict) -> str:
        front = {
            "post_id": post["id"],
            "title": post["title"],
            "slug": post["slug"],
            "date": post.get("published_at"),
            "updated": post.get("updated_at"),
            "excerpt": post.get("excerpt") or "",
            "cover": post.get("cover_url"),
            "categories": [c["slug"] for c in post.get("categories", [])],
            "tags": [t["slug"] for t in post.get("tags", [])],
        }
        head = yaml.safe_dump(front, allow_unicode=True, sort_keys=False, default_flow_style=False)
        return f"---\n{head}---\n\n{post['body_md']}\n"

