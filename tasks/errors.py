from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler


def flatten_errors(value, prefix=""):
    details = []
    if isinstance(value, dict):
        for key, child in value.items():
            field = f"{prefix}.{key}" if prefix else str(key)
            details.extend(flatten_errors(child, field))
    elif isinstance(value, (list, tuple)):
        for child in value:
            details.extend(flatten_errors(child, prefix))
    else:
        details.append({"field": prefix or "non_field_errors", "issue": str(value)})
    return details


def error_response(code, message, details=None, http_status=status.HTTP_400_BAD_REQUEST):
    return Response(
        {"error": {"code": str(code), "message": str(message), "details": details or []}},
        status=http_status,
    )


def serializer_error_response(
    errors,
    http_status=status.HTTP_400_BAD_REQUEST,
    code="VALIDATION_ERROR",
    message="Validation failed",
):
    return error_response(code, message, flatten_errors(errors), http_status)


def api_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return None

    if response.status_code == status.HTTP_404_NOT_FOUND:
        code, message, details = "NOT_FOUND", "Resource not found", []
    elif response.status_code == status.HTTP_400_BAD_REQUEST:
        code, message, details = "VALIDATION_ERROR", "Validation failed", flatten_errors(response.data)
    else:
        code, message, details = "API_ERROR", "Request failed", flatten_errors(response.data)

    response.data = {"error": {"code": str(code), "message": str(message), "details": details}}
    return response
