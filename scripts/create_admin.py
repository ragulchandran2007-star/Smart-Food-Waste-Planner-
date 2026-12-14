"""CLI helper to create or promote the first verified manager account."""
import argparse
import getpass
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.core.security import hash_password
from backend.app.database.session import SessionLocal
from backend.app.models.entities import User


def create_manager_account(email: str, full_name: str, password: str) -> None:
    norm_email = email.strip().lower()
    if "@" not in norm_email:
        raise ValueError("A valid email address is required.")
    if len(password) < 8 or not any(c.isalpha() for c in password) or not any(c.isdigit() for c in password):
        raise ValueError("Password must be at least 8 characters and include a letter and a number.")

    db = SessionLocal()
    try:
        user = db.query(User).filter((User.email == norm_email) | (User.username == norm_email)).first()
        if user:
            user.role = "manager"
            user.email = norm_email
            user.full_name = full_name.strip() or user.full_name
            user.password_hash = hash_password(password)
            user.email_verified = True
            user.is_active = True
            action = "Updated"
        else:
            user = User(
                username=norm_email,
                email=norm_email,
                full_name=full_name.strip(),
                password_hash=hash_password(password),
                role="manager",
                auth_provider="local",
                email_verified=True,
                is_active=True,
            )
            db.add(user)
            action = "Created"
        db.commit()
        print(f"{action} verified manager account: {norm_email}")
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Create the initial verified manager account.")
    parser.add_argument("--email", required=True, help="Manager email address")
    parser.add_argument("--name", default="Canteen Manager", help="Full name")
    parser.add_argument("--password", default="", help="Password (prompted securely if omitted)")
    args = parser.parse_args()

    pwd = args.password or getpass.getpass("Manager password (min 8 chars, letter + number): ")
    create_manager_account(args.email, args.name, pwd)


if __name__ == "__main__":
    main()
