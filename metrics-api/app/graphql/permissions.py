import hmac

from strawberry.permission import BasePermission
from strawberry.types import Info

from app.core.config import settings
from app.core.errors import set_http_status


class IsApiKey(BasePermission):
    """Exige la cabecera X-API-Key (la usa el CMS). Si falla: HTTP 401."""
    message = "API key inválida o ausente"

    def has_permission(self, source, info: Info, **kwargs) -> bool:
        key = info.context["request"].headers.get("x-api-key", "")
        if key and hmac.compare_digest(key, settings.api_key):
            return True
        set_http_status(info, 401)
        return False
