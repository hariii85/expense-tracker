"""Application factory."""

import os
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException

from .db import init_db
from .routes import api

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIR = PROJECT_ROOT / "frontend"
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "expenses.db"


def create_app(test_config=None):
    app = Flask(__name__, static_folder=str(FRONTEND_DIR), static_url_path="/static")
    app.config["DATABASE"] = os.environ.get("EXPENSE_DB_PATH", str(DEFAULT_DB_PATH))
    app.config["MAX_CONTENT_LENGTH"] = 64 * 1024  # reject request bodies over 64 KB
    app.json.sort_keys = False
    if test_config:
        app.config.update(test_config)

    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
    init_db(app)
    app.register_blueprint(api)

    @app.get("/")
    def index():
        return send_from_directory(FRONTEND_DIR, "index.html")

    @app.errorhandler(Exception)
    def handle_unexpected_error(err):
        if isinstance(err, HTTPException):
            # API clients always get JSON (e.g. 404 unknown route, 405 wrong method, 413 too large)
            if request.path.startswith("/api/"):
                return jsonify(
                    error=err.name.lower().replace(" ", "_"), message=err.description
                ), err.code
            return err
        app.logger.exception("Unhandled error")
        return jsonify(
            error="server_error", message="Something went wrong. Please try again."
        ), 500

    return app
