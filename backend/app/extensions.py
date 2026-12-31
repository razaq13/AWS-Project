from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from app.utils.responses import error_response

cors = CORS()
jwt = JWTManager()
limiter = Limiter(key_func=get_remote_address)

REVOKED_JTIS = set()


def clear_revoked_jtis():
    REVOKED_JTIS.clear()


@jwt.token_in_blocklist_loader
def check_if_token_revoked(_jwt_header, jwt_payload):
    jti = jwt_payload.get("jti")
    return jti in REVOKED_JTIS


@jwt.expired_token_loader
def expired_token_callback(_jwt_header, _jwt_payload):
    return error_response(
        message="Your session has expired. Please sign in again.",
        status_code=401,
        code="TOKEN_EXPIRED",
    )


@jwt.invalid_token_loader
def invalid_token_callback(_reason):
    return error_response(
        message="Invalid authentication token.",
        status_code=401,
        code="INVALID_TOKEN",
    )


@jwt.unauthorized_loader
def missing_token_callback(_reason):
    return error_response(
        message="Authentication credentials are required.",
        status_code=401,
        code="UNAUTHORIZED",
    )


@jwt.revoked_token_loader
def revoked_token_callback(_jwt_header, _jwt_payload):
    return error_response(
        message="Authentication token has been revoked.",
        status_code=401,
        code="TOKEN_REVOKED",
    )
