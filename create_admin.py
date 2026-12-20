
from getpass import getpass
from werkzeug.security import generate_password_hash
from app import app
from models import db, Admin

with app.app_context():
    username = input("Enter admin username: ").strip()
    email = input("Enter admin email: ").strip()
    password = getpass("Enter admin password: ")

    if not username or not email or not password:
        print("All fields are required.")
    elif Admin.query.filter_by(username=username).first():
        print("This username already exists.")
    elif Admin.query.filter_by(email=email).first():
        print("This email already exists.")
    else:
        admin = Admin(
            username=username,
            email=email,
            password_hash=generate_password_hash(password)
        )

        db.session.add(admin)
        db.session.commit()

        print("Administrator account created successfully!")
