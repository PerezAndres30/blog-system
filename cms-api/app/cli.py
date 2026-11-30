"""Comandos de administración.

    python -m app.cli create-admin --email tu@correo.com
    python -m app.cli seed-landing [--force]      # carga el contenido actual de la landing
"""
import argparse
import getpass

from app import models  # noqa: F401
from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password
from app.models import User
from app.repositories.user_repository import UserRepository


def create_admin(email: str, password: str, role: str) -> None:
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        repo = UserRepository(db)
        email = email.lower()
        if repo.get_by_email(email):
            raise SystemExit(f"Ya existe un usuario con {email}")
        repo.add(User(email=email, password_hash=hash_password(password), role=role))
    print(f"Usuario {email} creado ({role})")


def seed_landing(force: bool) -> None:
    from app.services.landing_service import LandingService

    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        counts = LandingService(db, lambda event, post_id=None: None).seed(force=force)
    print("Landing cargada:", ", ".join(f"{k}={v}" for k, v in counts.items()))


def main() -> None:
    parser = argparse.ArgumentParser(prog="app.cli")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("create-admin", help="Crea un usuario administrador")
    p.add_argument("--email", required=True)
    p.add_argument("--password")
    p.add_argument("--role", default="admin", choices=["admin", "editor"])
    sd = sub.add_parser("seed-landing", help="Carga el contenido inicial de la landing (tecnologías, cursos, eventos, textos…)")
    sd.add_argument("--force", action="store_true", help="Reemplaza el contenido que ya exista")
    args = parser.parse_args()
    if args.cmd == "seed-landing":
        try:
            seed_landing(args.force)
        except Exception as exc:  # noqa: BLE001
            raise SystemExit(getattr(exc, "message", str(exc)))
        return
    pwd = args.password or getpass.getpass("Contraseña: ")
    if len(pwd) < 8:
        raise SystemExit("La contraseña debe tener al menos 8 caracteres")
    create_admin(args.email, pwd, args.role)


if __name__ == "__main__":
    main()
