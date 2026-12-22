from ai.config import get_config
from ai.constants import MOCK_IMAGE_MODEL, MOCK_TEXT_MODEL
from ai.exceptions import AIConfigurationError, AIDisabledError
from ai.providers.image_provider import MockImageProvider, OpenAIImageProvider
from ai.providers.text_provider import MockTextProvider, OpenAITextProvider


def get_text_provider():
    config = get_config()
    if not config.enabled:
        raise AIDisabledError()
    status = config.text_status()
    if not status.available:
        raise AIConfigurationError(status.reason)
    if config.text_provider == "mock":
        return MockTextProvider(
            model=config.text_model or MOCK_TEXT_MODEL,
            timeout=config.request_timeout,
            max_retries=0,
        )
    if config.text_provider == "openai":
        return OpenAITextProvider(
            api_key=config.text_api_key,
            model=config.text_model,
            base_url=config.text_base_url,
            timeout=config.request_timeout,
            max_retries=config.max_retries,
        )
    raise AIConfigurationError("unsupported_provider")


def get_image_provider():
    config = get_config()
    if not config.enabled:
        raise AIDisabledError()
    status = config.image_status()
    if not status.available:
        raise AIConfigurationError(status.reason)
    if config.image_provider == "mock":
        return MockImageProvider(
            model=config.image_model or MOCK_IMAGE_MODEL,
            timeout=config.request_timeout,
            max_retries=0,
        )
    if config.image_provider == "openai":
        return OpenAIImageProvider(
            api_key=config.image_api_key,
            model=config.image_model,
            base_url=config.image_base_url,
            timeout=config.request_timeout,
            max_retries=config.max_retries,
        )
    raise AIConfigurationError("unsupported_provider")
