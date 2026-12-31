from flask import Blueprint, request
from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_jwt,
    jwt_required,
    set_access_cookies,
    set_refresh_cookies,
    unset_jwt_cookies,
)
from app.middleware.auth_middleware import get_authenticated_user
from app.models.user_model import UserModel
from app.services.auth_service import AuthService
from app.utils.responses import success_response
from app.utils.validators import (
    CustomerRegisterSchema,
    DeliveryRegisterSchema,
    LoginSchema,
    RestaurantRegisterSchema,
    validate_payload,
)

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.post("/register/customer")
def register_customer():
    validated = validate_payload(CustomerRegisterSchema, request.get_json(silent=True))
    user = AuthService.register_customer(validated)
    return success_response(
        data={"user": user},
        message="Customer registered successfully",
        status_code=201,
    )


@auth_bp.post("/register/restaurant")
def register_restaurant():
    validated = validate_payload(RestaurantRegisterSchema, request.get_json(silent=True))
    created = AuthService.register_restaurant(validated)
    return success_response(
        data=created,
        message="Restaurant account registered successfully",
        status_code=201,
    )


@auth_bp.post("/register/delivery")
def register_delivery():
    validated = validate_payload(DeliveryRegisterSchema, request.get_json(silent=True))
    user = AuthService.register_delivery(validated)
    return success_response(
        data={"user": user},
        message="Delivery partner registered successfully",
        status_code=201,
    )


@auth_bp.post("/login")
def login():
    validated = validate_payload(LoginSchema, request.get_json(silent=True))
    user = AuthService.authenticate(validated["email"], validated["password"])

    access_token = create_access_token(
        identity=user["user_id"],
        additional_claims={"role": user["role"]},
    )
    refresh_token = create_refresh_token(identity=user["user_id"])

    response, status_code = success_response(
        data={
            "user": user,
            "access_token": access_token,
        },
        message="Login successful",
        status_code=200,
    )
    set_access_cookies(response, access_token)
    set_refresh_cookies(response, refresh_token)
    return response, status_code


@auth_bp.post("/refresh")
@jwt_required(refresh=True)
def refresh():
    user = get_authenticated_user()
    access_token = create_access_token(
        identity=user["user_id"],
        additional_claims={"role": user["role"]},
    )
    response, status_code = success_response(
        data={
            "user": UserModel.sanitize(user),
            "access_token": access_token,
        },
        message="Token refreshed successfully",
        status_code=200,
    )
    set_access_cookies(response, access_token)
    return response, status_code


@auth_bp.post("/logout")
@jwt_required()
def logout():
    jwt_payload = get_jwt()
    AuthService.revoke_token(jwt_payload.get("jti"))

    refresh_cookie = request.cookies.get("refresh_token_cookie")
    if refresh_cookie:
        try:
            decoded_refresh = decode_token(refresh_cookie, allow_expired=True)
            AuthService.revoke_token(decoded_refresh.get("jti"))
        except Exception:
            pass

    response, status_code = success_response(
        data={},
        message="Logged out successfully",
        status_code=200,
    )
    unset_jwt_cookies(response)
    return response, status_code


@auth_bp.get("/me")
@jwt_required()
def get_me():
    user = get_authenticated_user()
    return success_response(
        data={"user": UserModel.sanitize(user)},
        message="Current user retrieved successfully",
    )
