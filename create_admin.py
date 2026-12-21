import getpass

from myapplication import create_app
from myapplication.extensions import db
from myapplication.models import User
from werkzeug.security import generate_password_hash


def create():
    app = create_app()
    print("Create DreamHomes administrator")
    name = input("Full name: ").strip()
    email = input("Email: ").strip().lower()
    password = getpass.getpass("Password (minimum 8 characters): ")
    if not name or "@" not in email or len(password) < 8:
        raise SystemExit("Enter a name, valid email, and password with at least 8 characters.")

    with app.app_context():
        if User.query.filter_by(email=email).first():
            raise SystemExit("An account already uses that email address.")
        admin = User(
            full_name=name,
            email=email,
            password=generate_password_hash(password),
            role="admin",
            is_active=True,
        )
        db.session.add(admin)
        db.session.commit()
    print("Administrator created successfully.")


if __name__ == "__main__":
    create()
