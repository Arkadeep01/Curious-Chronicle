from django.db import models


class GenerationType(models.TextChoices):
    TEXT = "text", "Text"
    IMAGE = "image", "Image"


class GenerationStatus(models.TextChoices):
    QUEUED = "queued", "Queued"
    RUNNING = "running", "Running"
    SUCCEEDED = "succeeded", "Succeeded"
    FAILED = "failed", "Failed"
    REJECTED = "rejected", "Rejected"


SUPPORTED_TEXT_PROVIDERS = ("mock", "openai")
SUPPORTED_IMAGE_PROVIDERS = ("mock", "openai")

ERROR_AI_DISABLED = "ai_disabled"
ERROR_PROVIDER_NOT_CONFIGURED = "provider_not_configured"
ERROR_UNSUPPORTED_PROVIDER = "unsupported_provider"
ERROR_MISSING_API_KEY = "missing_api_key"
ERROR_MISSING_MODEL = "missing_model"
ERROR_INSECURE_BASE_URL = "insecure_base_url"
ERROR_INVALID_INPUT = "invalid_input"
ERROR_EMPTY_INPUT = "empty_input"
ERROR_INPUT_TOO_LONG = "input_too_long"
ERROR_MODERATION_BLOCKED = "moderation_blocked"
ERROR_UNSAFE_CONTENT = "unsafe_content"
ERROR_PROMPT_INJECTION = "prompt_injection"
ERROR_SECRET_EXFILTRATION = "secret_exfiltration"
ERROR_QUOTA_EXCEEDED = "quota_exceeded"
ERROR_PERMISSION_DENIED = "permission_denied"
ERROR_PROVIDER_TIMEOUT = "provider_timeout"
ERROR_PROVIDER_RATE_LIMITED = "provider_rate_limited"
ERROR_PROVIDER_AUTH = "provider_auth_error"
ERROR_PROVIDER_UNAVAILABLE = "provider_unavailable"
ERROR_PROVIDER_RESPONSE = "provider_response_error"
ERROR_PROVIDER_REQUEST = "provider_request_error"
ERROR_INTERNAL = "internal_error"

MOCK_TEXT_MODEL = "mock-text"
MOCK_IMAGE_MODEL = "mock-image"

MAX_CONTEXT_CHARS = 4000
MAX_ERROR_DETAIL_LENGTH = 500
MAX_PROVIDER_RESPONSE_BYTES = 15 * 1024 * 1024
MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_IMAGE_DIMENSION = 8192
DEFAULT_IMAGE_RETENTION_DAYS = 7

IMAGE_STYLES = (
    "photorealistic", "editorial", "digital_illustration", "minimalist",
    "cinematic", "abstract", "flat_illustration", "watercolor", "concept_art",
)
IMAGE_ASPECT_RATIOS = ("16:9", "4:3", "1:1", "3:2", "9:16")
DEFAULT_IMAGE_ASPECT_RATIO = "16:9"
DEFAULT_IMAGE_STYLE = "editorial"
MAX_IMAGE_PROMPT_LENGTH = 1000
MAX_IMAGE_COUNT = 4
