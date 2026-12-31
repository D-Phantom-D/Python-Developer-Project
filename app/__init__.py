import os
from flask import Flask
from app.database import init_db


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-secret-change-in-production"),
    )

    if test_config:
        app.config.update(test_config)

    # Ensure database tables exist on startup
    init_db(app.config.get("DATABASE_PATH"))

    from app.routes import bp
    app.register_blueprint(bp)

    return app

app = create_app()