from typing import Any

from rest_framework.exceptions import APIException, NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

ERROR_CODE_MAP: dict[type[Exception], str] = {
    NotFound: "NOT_FOUND",
    PermissionDenied: "PERMISSION_DENIED",
    ValidationError: "VALIDATION_FAILED",
}


def custom_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    response = drf_exception_handler(exc, context)
    if response is not None and isinstance(exc, APIException):
        code = ERROR_CODE_MAP.get(type(exc), "ERROR")
        response.data = {"error": {"code": code, "message": str(exc.detail)}}
    return response
