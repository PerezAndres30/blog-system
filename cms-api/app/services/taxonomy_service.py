from app.core.exceptions import ConflictError
from app.core.utils import slugify
from app.repositories.taxonomy_repository import TaxonomyRepository
from app.schemas.taxonomy import TaxonomyIn


class TaxonomyService:
    def __init__(self, repo: TaxonomyRepository):
        self.repo = repo

    def list_all(self):
        return self.repo.list_all()

    def create(self, data: TaxonomyIn):
        slug = slugify(data.name)
        if self.repo.get_by_slug(slug):
            raise ConflictError(f"Ya existe un elemento con el slug '{slug}'")
        return self.repo.add(self.repo.model(name=data.name.strip(), slug=slug))
