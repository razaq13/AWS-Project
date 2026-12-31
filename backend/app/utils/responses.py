from flask import jsonify


def success_response(data=None, message="Operation completed successfully", status_code=200):
    """Build standardized JSON success payload."""
    payload = {
        "success": True,
        "message": message,
        "data": {} if data is None else data,
    }
    return jsonify(payload), status_code


def error_response(message="Invalid request", status_code=400, errors=None, code=None):
    """Build standardized JSON error payload."""
    payload = {
        "success": False,
        "message": message,
        "errors": {} if errors is None else errors,
    }
    if code:
        payload["code"] = code
    return jsonify(payload), status_code
