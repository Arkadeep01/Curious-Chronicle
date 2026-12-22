"""Upload validation for user-provided images."""

import uuid

from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError

MAX_IMAGE_UPLOAD_SIZE = 5 * 1024 * 1024
MAX_IMAGE_DIMENSION = 4096
ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}
SAFE_IMAGE_EXTENSIONS = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}


def validate_image_upload(uploaded_file):
    """Validate image size, real format, and dimensions before storage."""
    if uploaded_file is None:
        return

    if isinstance(uploaded_file, str):
        raise ValidationError("Upload a valid image file.")

    size = getattr(uploaded_file, "size", None)
    if size is None or size <= 0:
        raise ValidationError("The uploaded image is empty.")
    if size > MAX_IMAGE_UPLOAD_SIZE:
        raise ValidationError("Images must be 5 MB or smaller.")

    try:
        uploaded_file.seek(0)
        with Image.open(uploaded_file) as image:
            image_format = (image.format or "").upper()
            if image_format not in ALLOWED_IMAGE_FORMATS:
                raise ValidationError("Only JPEG, PNG, and WebP images are allowed.")
            width, height = image.size
            if width < 1 or height < 1:
                raise ValidationError("The uploaded image has invalid dimensions.")
            if width > MAX_IMAGE_DIMENSION or height > MAX_IMAGE_DIMENSION:
                raise ValidationError("Images must be 4096 x 4096 pixels or smaller.")
            image.verify()
            uploaded_file.name = (
                f"{uuid.uuid4().hex}.{SAFE_IMAGE_EXTENSIONS[image_format]}"
            )
    except ValidationError:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError, ValueError):
        raise ValidationError("Upload a valid JPEG, PNG, or WebP image.")
    finally:
        try:
            uploaded_file.seek(0)
        except (AttributeError, OSError, ValueError):
            pass
