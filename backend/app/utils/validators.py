import re
from marshmallow import (
    Schema,
    ValidationError as MarshmallowValidationError,
    fields,
    validate,
    validates_schema,
)
from app.utils.constants import (
    VALID_AVAILABILITY_STATUSES,
    VALID_FOOD_CATEGORIES,
)
from app.utils.exceptions import ValidationError

ORDER_STATUSES = (
    "PENDING",
    "PLACED",
    "ACCEPTED",
    "REJECTED",
    "PREPARING",
    "READY_FOR_PICKUP",
    "PICKED_UP",
    "IN_TRANSIT",
    "OUT_FOR_DELIVERY",
    "DELIVERED",
    "CANCELLED",
)

DELIVERY_STATUSES = (
    "ASSIGNED",
    "PICKED_UP",
    "IN_TRANSIT",
    "OUT_FOR_DELIVERY",
    "DELIVERED",
)

PAYMENT_METHODS = ("COD", "UPI", "CARD")

_PHONE_RE = re.compile(r"^\+?[0-9\s\-()]{7,20}$")
_URL_RE = re.compile(r"^https?://[^\s/$.?#].[^\s]*$", re.IGNORECASE)
_UPI_VPA_RE = re.compile(r"^[a-zA-Z0-9._\-]{2,256}@[a-zA-Z]{2,64}$")


def validate_upi_id(value):
    cleaned = (value or "").strip()
    if not cleaned or not _UPI_VPA_RE.match(cleaned):
        raise MarshmallowValidationError(
            "Enter a valid UPI ID (e.g. name@okaxis, 9876543210@ybl, name@paytm)."
        )


def validate_phone_number(value):
    digits = re.sub(r"\D", "", value or "")
    if not _PHONE_RE.match(value or "") or not (7 <= len(digits) <= 15):
        raise MarshmallowValidationError("Enter a valid phone number (7 to 15 digits).")


def validate_optional_url(value):
    if value is None or str(value).strip() == "":
        return
    if not _URL_RE.match(str(value).strip()):
        raise MarshmallowValidationError("Enter a valid HTTP or HTTPS image URL.")


def validate_strong_password(value):
    pwd = value or ""
    errors = []
    if len(pwd) < 8:
        errors.append("Password must be at least 8 characters long.")
    if not re.search(r"[A-Z]", pwd):
        errors.append("Password must contain at least one uppercase letter.")
    if not re.search(r"[a-z]", pwd):
        errors.append("Password must contain at least one lowercase letter.")
    if not re.search(r"[0-9]", pwd):
        errors.append("Password must contain at least one number.")
    if errors:
        raise MarshmallowValidationError(errors)


class BaseRegisterSchema(Schema):
    email = fields.Email(
        required=True, error_messages={"invalid": "Enter a valid email address."}
    )
    phone = fields.Str(required=True, validate=validate_phone_number)
    password = fields.Str(required=True, validate=validate_strong_password)
    confirm_password = fields.Str(required=True)

    @validates_schema
    def check_passwords_match(self, data, **_kwargs):
        if data.get("password") != data.get("confirm_password"):
            raise MarshmallowValidationError(
                {"confirm_password": ["Password and confirm password do not match."]}
            )


class CustomerRegisterSchema(BaseRegisterSchema):
    name = fields.Str(required=True, validate=validate.Length(min=2, max=100))
    address = fields.Str(required=True, validate=validate.Length(min=5, max=300))


class RestaurantRegisterSchema(BaseRegisterSchema):
    owner_name = fields.Str(required=True, validate=validate.Length(min=2, max=100))
    restaurant_name = fields.Str(required=True, validate=validate.Length(min=2, max=120))
    restaurant_address = fields.Str(
        required=True, validate=validate.Length(min=5, max=300)
    )
    cuisine = fields.Str(required=True, validate=validate.Length(min=2, max=60))
    description = fields.Str(
        load_default="Freshly prepared meals made to order.",
        validate=validate.Length(max=500),
    )


class DeliveryRegisterSchema(BaseRegisterSchema):
    name = fields.Str(required=True, validate=validate.Length(min=2, max=100))
    address = fields.Str(required=True, validate=validate.Length(min=5, max=300))


class LoginSchema(Schema):
    email = fields.Email(required=True)
    password = fields.Str(required=True, validate=validate.Length(min=1))


class UserProfileUpdateSchema(Schema):
    name = fields.Str(validate=validate.Length(min=2, max=100))
    phone = fields.Str(validate=validate_phone_number)
    address = fields.Str(validate=validate.Length(min=3, max=300))
    vehicle = fields.Str(validate=validate.Length(max=100))
    is_available = fields.Bool()


class RestaurantCreateSchema(Schema):
    restaurant_name = fields.Str(required=True, validate=validate.Length(min=2, max=120))
    description = fields.Str(required=True, validate=validate.Length(min=5, max=500))
    address = fields.Str(required=True, validate=validate.Length(min=5, max=300))
    cuisine = fields.Str(required=True, validate=validate.Length(min=2, max=60))
    contact_number = fields.Str(load_default="", validate=lambda v: validate_phone_number(v) if v else None)
    image_url = fields.Str(load_default="", validate=validate_optional_url)
    is_open = fields.Bool(load_default=True)


class RestaurantUpdateSchema(Schema):
    restaurant_name = fields.Str(validate=validate.Length(min=2, max=120))
    description = fields.Str(validate=validate.Length(min=5, max=500))
    address = fields.Str(validate=validate.Length(min=5, max=300))
    cuisine = fields.Str(validate=validate.Length(min=2, max=60))
    contact_number = fields.Str(validate=lambda v: validate_phone_number(v) if v else None)
    image_url = fields.Str(validate=validate_optional_url)
    is_open = fields.Bool()


class RestaurantStatusSchema(Schema):
    is_open = fields.Bool(required=True)


class MenuCreateSchema(Schema):
    food_name = fields.Str(required=True, validate=validate.Length(min=2, max=120))
    description = fields.Str(load_default="", validate=validate.Length(max=500))
    category = fields.Str(required=True, validate=validate.OneOf(VALID_FOOD_CATEGORIES))
    price = fields.Float(
        required=True,
        validate=validate.Range(min=0.01, error="Price must be greater than 0"),
    )
    image_url = fields.Str(load_default="", validate=validate_optional_url)
    availability = fields.Bool(load_default=True)
    availability_status = fields.Str(validate=validate.OneOf(VALID_AVAILABILITY_STATUSES))


class MenuUpdateSchema(Schema):
    food_name = fields.Str(validate=validate.Length(min=2, max=120))
    description = fields.Str(validate=validate.Length(max=500))
    category = fields.Str(validate=validate.OneOf(VALID_FOOD_CATEGORIES))
    price = fields.Float(
        validate=validate.Range(min=0.01, error="Price must be greater than 0")
    )
    image_url = fields.Str(validate=validate_optional_url)
    availability = fields.Bool()
    availability_status = fields.Str(validate=validate.OneOf(VALID_AVAILABILITY_STATUSES))


class MenuAvailabilitySchema(Schema):
    availability = fields.Bool()
    availability_status = fields.Str(validate=validate.OneOf(VALID_AVAILABILITY_STATUSES))

    @validates_schema
    def require_at_least_one(self, data, **_kwargs):
        if "availability" not in data and "availability_status" not in data:
            raise MarshmallowValidationError(
                {"availability_status": ["Provide availability or availability_status."]}
            )


class CartAddItemSchema(Schema):
    restaurant_id = fields.Str(load_default="")
    menu_id = fields.Str(required=True, validate=validate.Length(min=1))
    quantity = fields.Int(
        load_default=1,
        strict=True,
        validate=validate.Range(min=1, max=50, error="Quantity must be a positive integer (1 to 50)"),
    )


class CartUpdateItemSchema(Schema):
    quantity = fields.Int(
        required=True,
        strict=True,
        validate=validate.Range(min=1, max=50, error="Quantity must be a positive integer (1 to 50)"),
    )


class CheckoutPreviewSchema(Schema):
    delivery_address = fields.Str(load_default="", validate=validate.Length(max=300))
    payment_method = fields.Str(load_default="COD", validate=validate.OneOf(PAYMENT_METHODS))


class OrderItemInputSchema(Schema):
    menu_id = fields.Str(required=True, validate=validate.Length(min=1))
    quantity = fields.Int(
        required=True,
        strict=True,
        validate=validate.Range(min=1, max=50, error="Quantity must be between 1 and 50"),
    )


class OrderCreateSchema(Schema):
    restaurant_id = fields.Str(load_default="")
    delivery_address = fields.Str(load_default="", validate=validate.Length(max=300))
    payment_method = fields.Str(load_default="COD", validate=validate.OneOf(PAYMENT_METHODS))
    upi_id = fields.Str(load_default="", validate=validate.Length(max=120))
    idempotency_key = fields.Str(load_default="", validate=validate.Length(max=120))
    items = fields.List(
        fields.Nested(OrderItemInputSchema),
        load_default=None,
    )


class UpiCollectSchema(Schema):
    order_id = fields.Str(required=True, validate=validate.Length(min=1, max=64))
    upi_id = fields.Str(required=True, validate=validate_upi_id)


class CardPaymentInitiateSchema(Schema):
    order_id = fields.Str(required=True, validate=validate.Length(min=1, max=64))


class PaymentVerifySchema(Schema):
    order_id = fields.Str(required=True, validate=validate.Length(min=1, max=64))
    razorpay_order_id = fields.Str(required=True, validate=validate.Length(min=1, max=128))
    razorpay_payment_id = fields.Str(required=True, validate=validate.Length(min=1, max=128))
    razorpay_signature = fields.Str(required=True, validate=validate.Length(min=1, max=256))


class OrderStatusUpdateSchema(Schema):
    status = fields.Str(required=True, validate=validate.OneOf(ORDER_STATUSES))
    reason = fields.Str(load_default="", validate=validate.Length(max=250))


class DeliveryAssignSchema(Schema):
    order_id = fields.Str(required=True, validate=validate.Length(min=1))
    delivery_partner_id = fields.Str(load_default="")


class DeliveryStatusUpdateSchema(Schema):
    status = fields.Str(required=True, validate=validate.OneOf(DELIVERY_STATUSES))


class NotificationTestSchema(Schema):
    title = fields.Str(
        load_default="Test Order Notification",
        validate=validate.Length(min=2, max=120),
    )
    message = fields.Str(
        load_default="Development notification test.",
        validate=validate.Length(min=2, max=300),
    )


class NotificationPreferencesSchema(Schema):
    enabled = fields.Bool()
    order_updates = fields.Bool()
    delivery_updates = fields.Bool()


class AdminAccountStatusSchema(Schema):
    status = fields.Str(
        required=True,
        validate=validate.OneOf(("ACTIVE", "SUSPENDED")),
    )
    reason = fields.Str(load_default="", validate=validate.Length(max=250))


def validate_payload(schema_cls, payload):
    """Validate incoming JSON dict against a Marshmallow schema."""
    if payload is None or not isinstance(payload, dict):
        raise ValidationError(
            "Request body must be a valid JSON object",
            errors={"body": ["Invalid or missing JSON"]},
        )
    try:
        return schema_cls().load(payload)
    except MarshmallowValidationError as err:
        raise ValidationError("Validation failed", errors=err.messages) from err
