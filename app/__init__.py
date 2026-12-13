"""Flask application factory for BookWise."""

import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path

from flask import Flask, render_template

from config import CONFIG_MAP
from app.extensions import csrf, db, login_manager, migrate


def _configure_logging(app: Flask) -> None:
    """Configure structured file and console logging."""
    if app.testing:
        return

    log_level = getattr(logging, app.config.get("LOG_LEVEL", "INFO").upper(), logging.INFO)
    app.logger.setLevel(log_level)

    logs_dir = Path(app.root_path).parent / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    file_handler = RotatingFileHandler(
        logs_dir / "bookwise.log", maxBytes=512_000, backupCount=3, encoding="utf-8"
    )
    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    )
    file_handler.setFormatter(formatter)
    file_handler.setLevel(log_level)

    if not any(isinstance(h, RotatingFileHandler) for h in app.logger.handlers):
        app.logger.addHandler(file_handler)

    app.logger.info("BookWise application initialized.")


def create_app(config_name: str | None = None) -> Flask:
    """Create and configure a Flask application instance."""
    app = Flask(__name__, instance_relative_config=True)

    env_name = config_name or os.environ.get("FLASK_ENV", "development")
    config_cls = CONFIG_MAP.get(env_name, CONFIG_MAP["development"])
    app.config.from_object(config_cls)

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)

    # Initialize Flask extensions
    db.init_app(app)
    login_manager.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)

    # Import models so Alembic sees all metadata
    from app import models  # noqa: F401

    # Register blueprints
    from app.auth.routes import auth_bp
    from app.main.routes import main_bp
    from app.admin.routes import admin_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(admin_bp)

    # Register custom error handlers
    @app.errorhandler(403)
    def forbidden_error(error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found_error(error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        app.logger.exception("Unhandled server error: %s", error)
        return render_template("errors/500.html"), 500

    # Template global metadata
    @app.context_processor
    def inject_brand():
        return {
            "app_name": app.config.get("APP_NAME", "BookWise"),
            "owner_name": app.config.get("OWNER_NAME", "Mohit"),
        }

    # Register CLI seed and catalog import commands
    @app.cli.command("seed")
    def seed_command():
        """Seed the database with sample users, reviews, and the full book catalog."""
        from seed import seed_database

        res = seed_database()
        print(
            f"Database seeded: {res['added']} added, "
            f"{res['updated']} updated, {res['total_books']} total books."
        )

    @app.cli.command("import-catalog")
    def import_catalog_command():
        """Import/update books from data/books_catalog.json without altering user data."""
        from seed import import_catalog

        added, updated = import_catalog()
        print(f"Catalog imported: {added} books added, {updated} existing books enriched.")

    _configure_logging(app)
    return app
