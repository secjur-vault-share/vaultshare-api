import time
import uuid
from collections.abc import Callable

import structlog
import structlog.contextvars
from django.http import HttpRequest, HttpResponse


class RequestLoggingMiddleware:
    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        request_id = str(uuid.uuid4())
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)

        start = time.monotonic()
        response = self.get_response(request)
        duration_ms = round((time.monotonic() - start) * 1000)

        user_id = (
            str(request.user.pk)
            if hasattr(request, "user") and request.user.is_authenticated
            else None
        )

        structlog.get_logger().info(
            "http_request",
            method=request.method,
            path=request.path,
            status_code=response.status_code,
            duration_ms=duration_ms,
            user_id=user_id,
        )

        response["X-Request-ID"] = request_id
        return response
