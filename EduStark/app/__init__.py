import os

from dotenv import load_dotenv
from flask import Flask

load_dotenv()

from config import Config
from .models import db, login_manager


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "login"

    with app.app_context():
        from .db_migrate import ensure_schema

        ensure_schema()
        db.create_all()

    from .routes import register_routes

    register_routes(app)

    @app.cli.command("init-db")
    def init_db():
        with app.app_context():
            from .db_migrate import ensure_schema

            ensure_schema()
            db.create_all()
        print("Database tables created (and schema patches applied if needed).")

    return app
