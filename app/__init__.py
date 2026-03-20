from flask import Flask
import logging

from .config import Config
from .models import db, seed_base_bots


def create_app() -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)

    logging.basicConfig(level=logging.INFO)

    db.init_app(app)

    from .routes import bp as main_bp
    app.register_blueprint(main_bp)

    with app.app_context():
        app.logger.info("Initializing database")
        db.create_all()

        app.logger.info("Seeding base bots")
        seed_base_bots()

        app.logger.info("Application initialized successfully")

    return app