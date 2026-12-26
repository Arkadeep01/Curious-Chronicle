from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from urllib.parse import urlparse

from django.conf import settings

from ai.constants import (
    ERROR_AI_DISABLED,
    ERROR_INSECURE_BASE_URL,
    ERROR_MISSING_API_KEY,
    ERROR_MISSING_MODEL,
    ERROR_PROVIDER_NOT_CONFIGURED,
    ERROR_UNSUPPORTED_PROVIDER,
    MOCK_TEXT_MODEL,
    SUPPORTED_TEXT_PROVIDERS,
    GenerationType,
)


@dataclass(frozen=True)
class ProviderStatus:
    available: bool
    provider: str
    model: str
    reason: str | None

    def as_dict(self):
        return {
            "available": self.available,
            "provider": self.provider or None,
            "model": self.model or None,
            "reason": self.reason,
        }


def _to_int(value, default, minimum=0):
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return parsed if parsed >= minimum else default


def _to_float(value, default, minimum=0.0):
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return default
    return parsed if parsed >= minimum else default


def _to_decimal(value):
    if value is None or value == "":
        return None
    try:
        parsed = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None
    return parsed if parsed >= 0 else None


def _is_secure_base_url(base_url):
    parsed = urlparse((base_url or "").strip())
    if parsed.scheme == "https" and parsed.netloc:
        return True
    if (
        getattr(settings, "DEBUG", False)
        and parsed.scheme == "http"
        and parsed.hostname in {"localhost", "127.0.0.1", "::1"}
    ):
        return True
    return False


@dataclass(frozen=True)
class AIConfig:
    enabled: bool
    title_enabled: bool
    writing_enabled: bool
    global_daily_text_limit: int
    text_provider: str
    text_model: str
    text_api_key: str
    text_base_url: str
    request_timeout: float
    max_retries: int
    max_input_length: int
    max_output_tokens: int
    title_max_topic_length: int
    title_max_existing_title_length: int
    title_max_content_length: int
    title_max_category_length: int
    title_max_keywords: int
    title_max_keywords_length: int
    title_max_audience_length: int
    title_max_suggestions: int
    title_max_length: int
    title_max_output_tokens: int
    writing_max_instruction_length: int
    writing_max_selected_text_length: int
    writing_max_context_length: int
    writing_max_output_tokens: int
    daily_text_limit: int
    text_input_cost_per_1k: Decimal | None
    text_output_cost_per_1k: Decimal | None

    @classmethod
    def from_settings(cls):
        return cls(
            enabled=bool(getattr(settings, "AI_ENABLED", False)),
            title_enabled=bool(getattr(settings, "AI_TITLE_ENABLED", True)),
            writing_enabled=bool(getattr(settings, "AI_WRITING_ENABLED", True)),
            global_daily_text_limit=_to_int(getattr(settings, "AI_GLOBAL_DAILY_TEXT_LIMIT", 0), 0, minimum=0),
            text_provider=str(getattr(settings, "AI_TEXT_PROVIDER", "") or "").strip().lower(),
            text_model=str(getattr(settings, "AI_TEXT_MODEL", "") or "").strip(),
            text_api_key=str(getattr(settings, "AI_TEXT_API_KEY", "") or "").strip(),
            text_base_url=str(getattr(settings, "AI_TEXT_BASE_URL", "") or "").strip(),
            request_timeout=_to_float(getattr(settings, "AI_REQUEST_TIMEOUT", 30), 30, minimum=1.0),
            max_retries=_to_int(getattr(settings, "AI_MAX_RETRIES", 2), 2, minimum=0),
            max_input_length=_to_int(getattr(settings, "AI_MAX_INPUT_LENGTH", 8000), 8000, minimum=1),
            max_output_tokens=_to_int(getattr(settings, "AI_MAX_OUTPUT_TOKENS", 512), 512, minimum=1),
            title_max_topic_length=_to_int(getattr(settings, "AI_TITLE_MAX_TOPIC_LENGTH", 300), 300, minimum=1),
            title_max_existing_title_length=_to_int(getattr(settings, "AI_TITLE_MAX_EXISTING_TITLE_LENGTH", 200), 200, minimum=1),
            title_max_content_length=_to_int(getattr(settings, "AI_TITLE_MAX_CONTENT_LENGTH", 6000), 6000, minimum=1),
            title_max_category_length=_to_int(getattr(settings, "AI_TITLE_MAX_CATEGORY_LENGTH", 100), 100, minimum=1),
            title_max_keywords=_to_int(getattr(settings, "AI_TITLE_MAX_KEYWORDS", 15), 15, minimum=1),
            title_max_keywords_length=_to_int(getattr(settings, "AI_TITLE_MAX_KEYWORDS_LENGTH", 300), 300, minimum=1),
            title_max_audience_length=_to_int(getattr(settings, "AI_TITLE_MAX_AUDIENCE_LENGTH", 200), 200, minimum=1),
            title_max_suggestions=_to_int(getattr(settings, "AI_TITLE_MAX_SUGGESTIONS", 8), 8, minimum=1),
            title_max_length=_to_int(getattr(settings, "AI_TITLE_MAX_LENGTH", 120), 120, minimum=1),
            title_max_output_tokens=_to_int(getattr(settings, "AI_TITLE_MAX_OUTPUT_TOKENS", 700), 700, minimum=1),
            writing_max_instruction_length=_to_int(getattr(settings, "AI_WRITING_MAX_INSTRUCTION_LENGTH", 2000), 2000, minimum=1),
            writing_max_selected_text_length=_to_int(getattr(settings, "AI_WRITING_MAX_SELECTED_TEXT_LENGTH", 4000), 4000, minimum=1),
            writing_max_context_length=_to_int(getattr(settings, "AI_WRITING_MAX_CONTEXT_LENGTH", 4000), 4000, minimum=1),
            writing_max_output_tokens=_to_int(getattr(settings, "AI_WRITING_MAX_OUTPUT_TOKENS", 900), 900, minimum=1),
            daily_text_limit=_to_int(getattr(settings, "AI_DAILY_TEXT_LIMIT", 20), 20, minimum=0),
            text_input_cost_per_1k=_to_decimal(getattr(settings, "AI_TEXT_INPUT_COST_PER_1K", "")),
            text_output_cost_per_1k=_to_decimal(getattr(settings, "AI_TEXT_OUTPUT_COST_PER_1K", "")),
        )

    def daily_limit(self, generation_type):
        if not self.enabled:
            return 0
        if generation_type == GenerationType.TEXT:
            return self.daily_text_limit
        return 0

    def _provider_status(self, *, provider, model, api_key, base_url, supported, mock_model):
        if not self.enabled:
            return ProviderStatus(False, provider, model, ERROR_AI_DISABLED)
        if not provider or provider == "none":
            return ProviderStatus(False, provider, model, ERROR_PROVIDER_NOT_CONFIGURED)
        if provider not in supported:
            return ProviderStatus(False, provider, model, ERROR_UNSUPPORTED_PROVIDER)
        if provider == "mock":
            return ProviderStatus(True, provider, model or mock_model, None)
        if not api_key:
            return ProviderStatus(False, provider, model, ERROR_MISSING_API_KEY)
        if not model:
            return ProviderStatus(False, provider, model, ERROR_MISSING_MODEL)
        if not _is_secure_base_url(base_url):
            return ProviderStatus(False, provider, model, ERROR_INSECURE_BASE_URL)
        return ProviderStatus(True, provider, model, None)

    def text_status(self):
        return self._provider_status(
            provider=self.text_provider,
            model=self.text_model,
            api_key=self.text_api_key,
            base_url=self.text_base_url,
            supported=SUPPORTED_TEXT_PROVIDERS,
            mock_model=MOCK_TEXT_MODEL,
        )

    def capability_report(self):
        text_status = self.text_status()
        generation_types = []
        if text_status.available:
            generation_types.append(GenerationType.TEXT.value)
        features = {
            "title": bool(self.enabled and self.title_enabled and text_status.available),
            "writing": bool(self.enabled and self.writing_enabled and text_status.available),
            "image": False,
        }
        return {
            "enabled": self.enabled,
            "features": features,
            "generation_types": generation_types,
            "providers": {
                GenerationType.TEXT.value: text_status.as_dict(),
            },
            "limits": {
                "max_input_length": self.max_input_length,
                "max_output_tokens": self.max_output_tokens,
                "daily_text_limit": self.daily_text_limit,
            },
        }

    def cost_tracking_enabled(self):
        return (
            self.text_input_cost_per_1k is not None
            and self.text_output_cost_per_1k is not None
        )

    def text_cost(self, input_tokens, output_tokens):
        if self.text_input_cost_per_1k is None or self.text_output_cost_per_1k is None:
            return None
        if input_tokens is None and output_tokens is None:
            return None
        input_cost = (Decimal(input_tokens or 0) / Decimal(1000)) * self.text_input_cost_per_1k
        output_cost = (Decimal(output_tokens or 0) / Decimal(1000)) * self.text_output_cost_per_1k
        return (input_cost + output_cost).quantize(Decimal("0.000001"))


def get_config():
    return AIConfig.from_settings()
