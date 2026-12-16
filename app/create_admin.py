"""Run python -m app.create_admin in a trusted backend terminal."""
from getpass import getpass

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.session import SessionLocal, engine
from app.models.user import Role, User, UserRole
from app.schemas.auth import RegisterRequest


def create_admin(db: Session, account: RegisterRequest) -> None:
    if len(account.password.strip()) < 15 or len(account.password.encode()) > 72:
        raise ValueError("Use at least 15 characters and at most 72 UTF-8 bytes.")
    if db.scalar(select(User.user_id).where(func.lower(User.email) == account.email)):
        raise ValueError("Email already registered. Use a separate administrator email.")
    role_id = db.scalar(select(Role.role_id).where(Role.code == "ADMIN"))
    if role_id is None:
        raise ValueError("Seed the ADMIN role before creating an administrator.")
    user = User(email=account.email, display_name=account.display_name,
                password_hash=hash_password(account.password))
    db.add(user)
    db.flush()
    db.add(UserRole(user_id=user.user_id, role_id=role_id))
    db.flush()


def main() -> None:
    print(f"Target database {engine.url.host}/{engine.url.database}")
    name = input("Administrator name: ")
    email = input("Dedicated administrator email: ")
    password = getpass("New password (15+ characters): ")
    if password != getpass("Confirm password: "):
        raise SystemExit("Passwords do not match.")
    try:
        account = RegisterRequest(email=email, display_name=name, password=password)
        with SessionLocal.begin() as db:
            create_admin(db, account)
    except ValidationError:
        raise SystemExit("Check the name, email and password length.") from None
    except IntegrityError:
        raise SystemExit("Account creation failed. Check the email and database constraints.") from None
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    print("Dashboard administrator created.")


if __name__ == "__main__":
    main()
