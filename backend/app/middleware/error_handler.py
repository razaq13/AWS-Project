from werkzeug.exceptions import HTTPException
from app.utils.exceptions import AppError
from app.utils.responses import error_response


def register_error_handlers(app):
    """Register centralized JSON error handlers on the Flask app."""

    @app.errorhandler(AppError)
    def handle_app_error(error):
        return error_response(
            message=error.message,
            status_code=error.status_code,
            errors=error.errors,
            code=error.code,
        )

    @app.errorhandler(HTTPException)
    def handle_http_exception(error):
        code = error.name.upper().replace(" ", "_")
        return error_response(
            message=error.description,
            status_code=error.code or 500,
            errors={},
            code=code,
        )

    @app.errorhandler(Exception)
    def handle_unexpected_error(error):
        app.logger.exception("Unhandled exception: %s", error)
        return error_response(
            message="An unexpected internal error occurred.",
            status_code=500,
            errors={},
            code="INTERNAL_SERVER_ERROR",
        )
