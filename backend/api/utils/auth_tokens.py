"""Authentication cookie and token revocation helpers."""

from django.conf import settings
from rest_framework_simplejwt.token_blacklist.models import (
    BlacklistedToken,
    OutstandingToken,
)


def set_refresh_cookie(response, refresh_token):
    max_age = int(settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds())
    response.set_cookie(
        key=settings.AUTH_REFRESH_COOKIE_NAME,
        value=refresh_token,
        max_age=max_age,
        httponly=True,
        secure=settings.AUTH_REFRESH_COOKIE_SECURE,
        samesite=settings.AUTH_REFRESH_COOKIE_SAMESITE,
        path=settings.AUTH_REFRESH_COOKIE_PATH,
    )
    return response


def clear_refresh_cookie(response):
    response.set_cookie(
        key=settings.AUTH_REFRESH_COOKIE_NAME,
        value="",
        max_age=0,
        expires="Thu, 01 Jan 1970 00:00:00 GMT",
        httponly=True,
        secure=settings.AUTH_REFRESH_COOKIE_SECURE,
        samesite=settings.AUTH_REFRESH_COOKIE_SAMESITE,
        path=settings.AUTH_REFRESH_COOKIE_PATH,
    )
    return response


def revoke_user_refresh_tokens(user):
    """Blacklist all outstanding refresh tokens belonging to a user."""
    for outstanding in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=outstanding)


def is_trusted_origin(request):
    """Reject browser requests whose Origin is not an explicitly allowed site."""
    origin = request.META.get("HTTP_ORIGIN")
    if not origin:
        return True
    normalized = origin.rstrip("/")
    if normalized == "null":
        return False
    allowed = {item.rstrip("/") for item in settings.CORS_ALLOWED_ORIGINS}
    allowed.update(item.rstrip("/") for item in settings.CSRF_TRUSTED_ORIGINS)
    allowed.add(f"{request.scheme}://{request.get_host()}".rstrip("/"))
    return normalized in allowed
