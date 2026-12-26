"""Create the first administrator. Run locally with DATABASE_URL set to Railway PostgreSQL."""
import os
from getpass import getpass
from dotenv import load_dotenv
load_dotenv()
from app import app, db, User
with app.app_context():
    db.create_all()
    name=input("Admin name: ").strip(); email=input("Admin email: ").strip().lower(); password=input("Password (minimum 12 characters): ")
    if not name or not email or len(password)<8: raise SystemExit("Provide a name, email and password of at least 12 characters.")
    if User.query.filter_by(email=email).first(): raise SystemExit("That email already exists.")
    user=User(name=name,email=email,is_admin=True); user.set_password(password); db.session.add(user); db.session.commit()
    print("Administrator created. Sign in at /login.")
