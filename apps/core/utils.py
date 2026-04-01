from typing import cast

from django.http import HttpRequest


def get_client_ip(request: HttpRequest) -> str | None:
    x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded_for:
        return cast(str, x_forwarded_for).split(",")[0].strip()
    return cast("str | None", request.META.get("REMOTE_ADDR"))
