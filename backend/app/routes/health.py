from flask import jsonify
from flask_smorest import Blueprint
from sqlalchemy import text
from app.extensions import db

health_blp = Blueprint("health", __name__, url_prefix="/api", description="Service health endpoints")


@health_blp.route("/health", methods=["GET"])
def liveness():
    return jsonify({"status": "healthy", "service": "stockpilot-backend"}), 200


@health_blp.route("/ready", methods=["GET"])
def readiness():
    try:
        db.session.execute(text("SELECT 1"))
        return jsonify({"status": "ready", "database": "connected"}), 200
    except Exception as exc:
        return jsonify({"status": "not_ready", "database": "disconnected", "error": str(exc)}), 503
