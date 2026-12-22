import base64
import binascii

from ai.exceptions import AIProviderResponseError


def _nonnegative_int(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int) and value >= 0:
        return value
    return None


def extract_chat_text(payload):
    try:
        content = payload["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise AIProviderResponseError(
            "The AI provider returned an unexpected text response."
        ) from exc
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, dict):
                text = part.get("text")
                if isinstance(text, str):
                    parts.append(text)
        content = "".join(parts)
    if not isinstance(content, str) or not content.strip():
        raise AIProviderResponseError(
            "The AI provider returned an empty text response."
        )
    return content.strip()


def extract_chat_usage(payload):
    usage = payload.get("usage") if isinstance(payload, dict) else None
    if not isinstance(usage, dict):
        return None, None
    input_tokens = _nonnegative_int(usage.get("prompt_tokens"))
    if input_tokens is None:
        input_tokens = _nonnegative_int(usage.get("input_tokens"))
    output_tokens = _nonnegative_int(usage.get("completion_tokens"))
    if output_tokens is None:
        output_tokens = _nonnegative_int(usage.get("output_tokens"))
    return input_tokens, output_tokens


def extract_image_items(payload):
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, list) or not data:
        raise AIProviderResponseError("The AI provider returned no images.")
    items = []
    for item in data:
        if not isinstance(item, dict):
            continue
        encoded = item.get("b64_json")
        url = item.get("url")
        if isinstance(encoded, str) and encoded.strip():
            items.append(("b64", encoded.strip()))
        elif isinstance(url, str) and url.strip():
            items.append(("url", url.strip()))
    if not items:
        raise AIProviderResponseError("The AI provider returned no usable images.")
    return items


def decode_base64_image(encoded, max_bytes):
    if not isinstance(encoded, str):
        raise AIProviderResponseError("The AI provider returned invalid image data.")
    value = encoded.strip()
    if value.startswith("data:"):
        parts = value.split(",", 1)
        if len(parts) != 2:
            raise AIProviderResponseError("The AI provider returned invalid image data.")
        value = parts[1]
    try:
        content = base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise AIProviderResponseError(
            "The AI provider returned invalid image data."
        ) from exc
    if not content or len(content) > max_bytes:
        raise AIProviderResponseError(
            "The AI provider returned an image that exceeded the allowed size."
        )
    return content
