from dataclasses import dataclass
from io import BytesIO

from PIL import Image, UnidentifiedImageError

from ai.constants import MAX_IMAGE_BYTES, MAX_IMAGE_DIMENSION
from ai.exceptions import AIPermissionDenied, AIValidationError
from ai.utils.sanitizers import strip_control_characters

ALLOWED_IMAGE_MIME_TYPES = {"image/png", "image/jpeg", "image/webp"}
ALLOWED_IMAGE_FORMATS = {"PNG", "JPEG", "WEBP"}


@dataclass(frozen=True)
class ImageMetadata:
    mime_type: str
    width: int
    height: int


def validate_prompt(text, max_length):
    if not isinstance(text, str):
        raise AIValidationError("The input must be text.", code="invalid_input")
    cleaned = strip_control_characters(text).strip()
    if not cleaned:
        raise AIValidationError("The input cannot be empty.", code="empty_input")
    if len(cleaned) > max_length:
        raise AIValidationError(
            f"The input exceeds the maximum length of {max_length} characters.",
            code="input_too_long",
        )
    return cleaned


def validate_post_ownership(user, post):
    if post is None:
        return
    if not getattr(user, "is_authenticated", False):
        raise AIPermissionDenied("Authentication is required.")
    if getattr(post, "user_id", None) != getattr(user, "id", None):
        raise AIPermissionDenied("You do not have access to this post.")


def validate_image_payload(content, declared_mime_type=None):
    if not content:
        raise AIValidationError("The image is empty.", code="invalid_image")
    if len(content) > MAX_IMAGE_BYTES:
        raise AIValidationError("The image exceeds the allowed size.", code="invalid_image")
    try:
        with Image.open(BytesIO(content)) as image:
            image.verify()
        with Image.open(BytesIO(content)) as image:
            width, height = image.size
            image_format = image.format
    except (
        Image.DecompressionBombError,
        UnidentifiedImageError,
        OSError,
        ValueError,
    ) as exc:
        raise AIValidationError("The image data is invalid.", code="invalid_image") from exc
    if image_format not in ALLOWED_IMAGE_FORMATS:
        raise AIValidationError("The image format is not allowed.", code="invalid_image")
    mime_type = Image.MIME.get(image_format)
    if mime_type not in ALLOWED_IMAGE_MIME_TYPES:
        raise AIValidationError("The image MIME type is not allowed.", code="invalid_image")
    if declared_mime_type and declared_mime_type != mime_type:
        raise AIValidationError(
            "The image MIME type does not match its content.",
            code="invalid_image",
        )
    if (
        width <= 0
        or height <= 0
        or width > MAX_IMAGE_DIMENSION
        or height > MAX_IMAGE_DIMENSION
    ):
        raise AIValidationError("The image dimensions are not allowed.", code="invalid_image")
    return ImageMetadata(mime_type=mime_type, width=width, height=height)
