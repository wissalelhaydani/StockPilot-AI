from datetime import datetime, timedelta, timezone
from flask import current_app
from flask_jwt_extended import create_access_token
from app.extensions import db
from app.models.user import User, Role
from app.utils.errors import UnauthorizedError, ConflictError, NotFoundError, BadRequestError
from app.utils.audit import record_audit


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def authenticate_user(username_or_email: str, password: str):
    user = User.query.filter(
        (User.username == username_or_email) | (User.email == username_or_email)
    ).first()

    if not user:
        raise UnauthorizedError("Invalid username or password")

    if not user.is_active:
        raise UnauthorizedError("Account is disabled. Contact an administrator.")

    now = utcnow()
    if user.locked_until and user.locked_until > now:
        remaining = int((user.locked_until - now).total_seconds() // 60) + 1
        raise UnauthorizedError(
            f"Account temporarily locked due to failed login attempts. Try again in {remaining} minute(s)."
        )

    if not user.verify_password(password):
        user.failed_login_attempts += 1
        max_attempts = current_app.config.get("MAX_LOGIN_ATTEMPTS", 5)
        lock_mins = current_app.config.get("LOCKOUT_MINUTES", 15)
        if user.failed_login_attempts >= max_attempts:
            user.locked_until = now + timedelta(minutes=lock_mins)
        db.session.commit()
        record_audit(user.id, "LOGIN_FAILED", "user", user.id, {"attempts": user.failed_login_attempts})
        db.session.commit()
        raise UnauthorizedError("Invalid username or password")

    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now
    record_audit(user.id, "LOGIN_SUCCESS", "user", user.id)
    db.session.commit()

    token = create_access_token(
        identity=str(user.id),
        additional_claims={"role": user.role.name if user.role else "VIEWER", "username": user.username},
    )
    return {"access_token": token, "token_type": "Bearer", "user": user.to_dict()}


def change_password(user: User, current_password: str, new_password: str):
    if not user.verify_password(current_password):
        raise BadRequestError("Current password is incorrect")
    user.set_password(new_password)
    record_audit(user.id, "CHANGE_PASSWORD", "user", user.id)
    db.session.commit()


def create_user(data: dict, actor_id: int) -> User:
    if User.query.filter_by(username=data["username"]).first():
        raise ConflictError(f"Username '{data['username']}' already exists")
    if User.query.filter_by(email=data["email"]).first():
        raise ConflictError(f"Email '{data['email']}' already exists")

    role = Role.query.filter_by(name=data["role"]).first()
    if not role:
        raise BadRequestError(f"Invalid role '{data['role']}'")

    user = User(
        username=data["username"],
        email=data["email"],
        full_name=data["full_name"],
        role_id=role.id,
        is_active=data.get("is_active", True),
    )
    user.set_password(data["password"])
    db.session.add(user)
    db.session.flush()
    record_audit(actor_id, "CREATE_USER", "user", user.id, {"username": user.username, "role": role.name})
    db.session.commit()
    return user


def update_user(user_id: int, data: dict, actor_id: int) -> User:
    user = User.query.get(user_id)
    if not user:
        raise NotFoundError(f"User #{user_id} not found")

    if "email" in data and data["email"] != user.email:
        if User.query.filter_by(email=data["email"]).first():
            raise ConflictError(f"Email '{data['email']}' is already in use")
        user.email = data["email"]

    if "full_name" in data:
        user.full_name = data["full_name"]
    if "is_active" in data:
        user.is_active = data["is_active"]
    if "role" in data:
        role = Role.query.filter_by(name=data["role"]).first()
        if not role:
            raise BadRequestError(f"Invalid role '{data['role']}'")
        user.role_id = role.id
    if "password" in data and data["password"]:
        user.set_password(data["password"])

    record_audit(actor_id, "UPDATE_USER", "user", user.id, {"fields": list(data.keys())})
    db.session.commit()
    return user
