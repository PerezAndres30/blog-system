"""Idempotencia: repetir una petición con la misma Idempotency-Key devuelve el resultado original sin duplicar."""
import hashlib
import json
from collections.abc import Callable
from datetime import timedelta

from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import ConflictError, UnprocessableError
from app.core.utils import utcnow
from app.models.idempotency import IdempotencyRecord


class IdempotencyService:
    def __init__(self, db: Session):
        self.db = db

    def run(self, scope: str, key: str | None, payload: dict, operation: Callable[[], dict]) -> dict:
        """La cabecera es opcional: sin ella la operación se ejecuta como siempre."""
        if key is None:
            return operation()
        if not 1 <= len(key) <= 255:
            raise UnprocessableError("Idempotency-Key debe tener entre 1 y 255 caracteres")
        digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()

        expired = utcnow() - timedelta(hours=settings.idempotency_hours)
        self.db.execute(delete(IdempotencyRecord).where(IdempotencyRecord.created_at < expired))
        self.db.commit()

        # Reservar la clave antes de ejecutar: la llave primaria impide dos ejecuciones simultáneas
        try:
            self.db.add(IdempotencyRecord(scope=scope, key=key, request_hash=digest))
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            saved = self.db.get(IdempotencyRecord, (scope, key))
            if saved is not None and saved.request_hash != digest:
                raise UnprocessableError("Esa Idempotency-Key ya se usó con datos distintos")
            if saved is None or saved.response is None:
                raise ConflictError("Una petición con esa Idempotency-Key sigue en proceso")
            return saved.response

        try:
            result = operation()
        except Exception:
            self.db.rollback()
            self.db.execute(delete(IdempotencyRecord).where(IdempotencyRecord.scope == scope, IdempotencyRecord.key == key))
            self.db.commit()
            raise
        self.db.get(IdempotencyRecord, (scope, key)).response = result
        self.db.commit()
        return result
