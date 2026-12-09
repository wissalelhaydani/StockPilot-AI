import json
import logging
import sys
from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException
from sqlalchemy.exc import IntegrityError
from marshmallow import ValidationError

from config import CONFIG_MAP
from app.extensions import db, jwt, api
from app.utils.errors import AppError


class JsonFormatter(logging.Formatter):
    def format(self, record):
        log_record = {
            "timestamp": self.formatTime(record, self.datefmt),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            log_record["exception"] = self.formatException(record.exc_info)
        return json.dumps(log_record)


def _configure_logging(app: Flask):
    level = getattr(logging, app.config.get("LOG_LEVEL", "INFO").upper(), logging.INFO)
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    app.logger.handlers = [handler]
    app.logger.setLevel(level)


def create_app(config_name: str | None = None) -> Flask:
    app = Flask(__name__)
    env_key = (config_name or "production").lower()
    app.config.from_object(CONFIG_MAP.get(env_key, CONFIG_MAP["production"]))

    _configure_logging(app)

    db.init_app(app)
    jwt.init_app(app)
    api.init_app(app)

    # Register models so SQLAlchemy metadata is complete
    from app import models  # noqa: F401

    # Register Blueprints
    from app.routes.health import health_blp
    from app.routes.auth import auth_blp
    from app.routes.catalog import catalog_blp
    from app.routes.inventory import inventory_blp
    from app.routes.procurement import procurement_blp
    from app.routes.intelligence import intelligence_blp

    api.register_blueprint(health_blp)
    api.register_blueprint(auth_blp)
    api.register_blueprint(catalog_blp)
    api.register_blueprint(inventory_blp)
    api.register_blueprint(procurement_blp)
    api.register_blueprint(intelligence_blp)

    # JWT Error Callbacks
    @jwt.unauthorized_loader
    def jwt_missing(reason):
        return jsonify({"error": "UNAUTHORIZED", "message": reason}), 401

    @jwt.invalid_token_loader
    def jwt_invalid(reason):
        return jsonify({"error": "UNAUTHORIZED", "message": f"Invalid token: {reason}"}), 401

    @jwt.expired_token_loader
    def jwt_expired(jwt_header, jwt_payload):
        return jsonify({"error": "TOKEN_EXPIRED", "message": "Session has expired. Please sign in again."}), 401

    # Application Error Handlers
    @app.errorhandler(AppError)
    def handle_app_error(err: AppError):
        return jsonify({"error": err.error_code, "message": err.message, "details": err.details}), err.status_code

    @app.errorhandler(ValidationError)
    def handle_validation_error(err: ValidationError):
        return jsonify({"error": "VALIDATION_ERROR", "message": "Invalid input data", "details": err.messages}), 400

    @app.errorhandler(IntegrityError)
    def handle_integrity_error(err: IntegrityError):
        db.session.rollback()
        return jsonify({"error": "CONFLICT", "message": "Database constraint conflict"}), 409

    @app.errorhandler(HTTPException)
    def handle_http_exception(err: HTTPException):
        # Flask-Smorest puts Marshmallow errors in err.data
        details = getattr(err, "data", None)
        code = 400 if err.code == 422 else (err.code or 400)
        return jsonify({"error": err.name.upper().replace(" ", "_"), "message": err.description, "details": details}), code

    @app.errorhandler(Exception)
    def handle_unexpected_error(err: Exception):
        app.logger.exception("Unhandled server exception: %s", err)
        return jsonify({"error": "INTERNAL_SERVER_ERROR", "message": "An unexpected internal error occurred"}), 500

    return app
