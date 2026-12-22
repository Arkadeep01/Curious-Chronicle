"""Safe external link helpers for profile social URLs."""

import re
from urllib.parse import urlsplit

_SCHEME_PATTERN = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
_WHITESPACE_OR_CONTROL = re.compile(r"[\s\x00-\x1f\x7f]")


def normalize_social_url(value):
    """Normalize a social profile value to a safe http(s) URL or ``""``.

    Raises ``ValueError`` for unsupported schemes, credentials in URLs, or
    malformed values so API serializers can surface a useful validation error.
    """
    if value is None:
        return ""
    if not isinstance(value, str):
        value = str(value)
    value = value.strip()
    if not value:
        return ""
    if len(value) > 255:
        raise ValueError("URL must be 255 characters or fewer.")
    if _WHITESPACE_OR_CONTROL.search(value):
        raise ValueError("URL contains invalid characters.")
    if value.startswith("//"):
        raise ValueError("URL must use http or https.")

    candidate = value if _SCHEME_PATTERN.match(value) else f"https://{value}"
    parsed = urlsplit(candidate)
    if parsed.scheme.lower() not in {"http", "https"}:
        raise ValueError("URL must start with http:// or https://.")
    if not parsed.netloc or parsed.username or parsed.password:
        raise ValueError("Enter a valid web address.")
    try:
        parsed.port
    except ValueError as exc:
        raise ValueError("Enter a valid web address.") from exc
    return candidate


def safe_social_url(value):
    """Best-effort normalization for existing records and outbound links."""
    try:
        return normalize_social_url(value)
    except (TypeError, ValueError):
        return ""
