from flask import request, has_request_context
from app.extensions import db
from app.models.user import AuditLog


def record_audit(user_id, action, entity_type, entity_id=None, details=None):
    ip_address = None
    if has_request_context():
        ip_address = request.headers.get("X-Real-IP") or request.remote_addr
    entry = AuditLog(
        user_id=user_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        details=details or {},
        ip_address=ip_address,
    )
    db.session.add(entry)
    return entry
