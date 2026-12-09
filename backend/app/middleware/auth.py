from functools import wraps
from flask_jwt_extended import verify_jwt_in_request, get_jwt_identity
from app.models.user import User
from app.utils.errors import UnauthorizedError, ForbiddenError


def get_current_user() -> User:
    identity = get_jwt_identity()
    if identity is None:
        raise UnauthorizedError("Authentication required")
    user = User.query.get(int(identity))
    if not user or not user.is_active:
        raise UnauthorizedError("User account is inactive or does not exist")
    return user


def roles_required(*allowed_roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            user = get_current_user()
            role_name = user.role.name if user.role else None
            if allowed_roles and role_name not in allowed_roles:
                raise ForbiddenError(
                    f"Access denied. Required role: {', '.join(allowed_roles)}"
                )
            return fn(*args, **kwargs)

        return wrapper

    return decorator
