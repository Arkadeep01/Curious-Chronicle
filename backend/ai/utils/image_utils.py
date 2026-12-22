from io import BytesIO
from PIL import Image, ImageOps

from ai.constants import MAX_IMAGE_BYTES, MAX_IMAGE_DIMENSION
from ai.exceptions import AIValidationError
from ai.utils.validators import ALLOWED_IMAGE_FORMATS, ALLOWED_IMAGE_MIME_TYPES, ImageMetadata

ASPECT_RATIO_MAP = {
    "16:9": (16, 9),
    "4:3": (4, 3),
    "1:1": (1, 1),
    "3:2": (3, 2),
    "9:16": (9, 16),
}


def normalize_image_content(content, *, declared_mime_type=None, max_bytes=MAX_IMAGE_BYTES):
    if not content:
        raise AIValidationError("The image is empty.", code="invalid_image")
    if len(content) > max_bytes:
        raise AIValidationError("The image exceeds the allowed size.", code="invalid_image")
    try:
        with Image.open(BytesIO(content)) as image:
            image.verify()
        with Image.open(BytesIO(content)) as image:
            image = ImageOps.exif_transpose(image)
            fmt = (image.format or "PNG").upper()
            if fmt == "JPG":
                fmt = "JPEG"
            if fmt not in ALLOWED_IMAGE_FORMATS:
                raise AIValidationError("The image format is not allowed.", code="invalid_image")
            mime_type = Image.MIME.get(fmt)
            if mime_type not in ALLOWED_IMAGE_MIME_TYPES:
                raise AIValidationError("The image MIME type is not allowed.", code="invalid_image")
            if declared_mime_type and declared_mime_type != mime_type:
                # trust actual bytes, not provider claim
                pass
            # strip metadata by re-encoding
            if fmt == "JPEG":
                image = image.convert("RGB")
                save_kwargs = {"format": "JPEG", "quality": 90, "optimize": True}
            elif fmt == "WEBP":
                save_kwargs = {"format": "WEBP", "quality": 90, "method": 6}
                if image.mode not in ("RGB", "RGBA"):
                    image = image.convert("RGBA")
            else:
                save_kwargs = {"format": "PNG", "optimize": True}
                if image.mode not in ("RGB", "RGBA", "L", "LA", "P"):
                    image = image.convert("RGBA")
            out = BytesIO()
            image.save(out, **save_kwargs)
            cleaned = out.getvalue()
            width, height = image.size
    except AIValidationError:
        raise
    except Exception as exc:
        raise AIValidationError("The image data is invalid.", code="invalid_image") from exc

    if len(cleaned) > max_bytes:
        raise AIValidationError("The image exceeds the allowed size.", code="invalid_image")
    if width <= 0 or height <= 0 or width > MAX_IMAGE_DIMENSION or height > MAX_IMAGE_DIMENSION:
        raise AIValidationError("The image dimensions are not allowed.", code="invalid_image")
    return cleaned, ImageMetadata(mime_type=mime_type, width=width, height=height)


def validate_aspect_ratio(width, height, aspect_ratio, tolerance=0.08):
    expected = ASPECT_RATIO_MAP.get(aspect_ratio)
    if not expected:
        return True
    ew, eh = expected
    if not width or not height:
        return False
    actual = width / height
    target = ew / eh
    return abs(actual - target) / target <= tolerance
