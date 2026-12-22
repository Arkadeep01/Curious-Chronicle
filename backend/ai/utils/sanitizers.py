import html
import re

from ai.constants import MAX_ERROR_DETAIL_LENGTH

_CONTROL_CHARACTERS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_SECRET_PATTERNS = (
    re.compile(r"\bsk-[A-Za-z0-9_-]{8,}\b"),
    re.compile(r"\bBearer\s+[A-Za-z0-9._~+/=-]{8,}\b", re.IGNORECASE),
    re.compile(r"(?i)\b(api[_-]?key|access[_-]?token|secret|password)\b\s*[:=]\s*\S+"),
)


def strip_control_characters(value, allow_newlines=True):
    if not isinstance(value, str):
        return ""
    normalized = value.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = _CONTROL_CHARACTERS.sub("", normalized)
    if not allow_newlines:
        cleaned = cleaned.replace("\n", " ")
    return cleaned


def escape_untrusted_text(value):
    return html.escape(strip_control_characters(value), quote=False)


def sanitize_error_message(message, max_length=MAX_ERROR_DETAIL_LENGTH):
    text = strip_control_characters(str(message or ""), allow_newlines=False).strip()
    for pattern in _SECRET_PATTERNS:
        text = pattern.sub("[redacted]", text)
    return text[:max_length]
