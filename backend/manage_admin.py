"""Create an administrator account from an operator-controlled terminal.

Run from backend/: python manage_admin.py admin@example.org
"""
import argparse
import getpass
from sqlalchemy.exc import IntegrityError
from app.core.auth import hash_password
from app.core.config import get_settings
from app.database import SessionLocal, init_db
from app.models.auth import User


def main():
    parser = argparse.ArgumentParser(description="Create a MedGuard administrator")
    parser.add_argument("email")
    args = parser.parse_args()
    get_settings().validate_runtime()
    password = getpass.getpass("New password (12+ characters): ")
    if len(password) < 12:
        parser.error("Password must have at least 12 characters")
    init_db()
    with SessionLocal() as db:
        user = User(email=args.email.strip().lower(), password_hash=hash_password(password), role="administrator")
        db.add(user)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            parser.error("Account already exists")
    print("Administrator created")


if __name__ == "__main__":
    main()
