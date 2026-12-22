import base64

from ai.constants import MAX_IMAGE_BYTES, MOCK_IMAGE_MODEL
from ai.exceptions import AIProviderResponseError, AIValidationError
from ai.providers.base import (
    BaseProvider,
    GeneratedImageData,
    HTTPProvider,
    ImageGenerationResult,
    ImageProvider,
    MockFailureMixin,
)
from ai.utils.response_parser import decode_base64_image, extract_image_items
from ai.utils.validators import validate_image_payload

_MOCK_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)


class MockImageProvider(MockFailureMixin, ImageProvider):
    name = "mock"

    def __init__(
        self,
        *,
        model=MOCK_IMAGE_MODEL,
        timeout=5.0,
        max_retries=0,
        fail_mode=None,
        fail_times=0,
    ):
        BaseProvider.__init__(self, model=model, timeout=timeout, max_retries=max_retries)
        self._configure_failures(fail_mode=fail_mode, fail_times=fail_times)

    def generate(self, request):
        self._maybe_fail()
        return ImageGenerationResult(
            images=(
                GeneratedImageData(
                    content=_MOCK_PNG,
                    mime_type="image/png",
                    width=1,
                    height=1,
                ),
            ),
            provider=self.name,
            model=self.model,
            image_count=1,
        )


class OpenAIImageProvider(HTTPProvider, ImageProvider):
    name = "openai"

    def __init__(self, *, api_key, model, base_url, timeout, max_retries):
        HTTPProvider.__init__(
            self,
            api_key=api_key,
            base_url=base_url,
            model=model,
            timeout=timeout,
            max_retries=max_retries,
        )

    def generate(self, request):
        payload = {"model": self.model, "prompt": request.prompt, "n": 1}
        if request.size:
            payload["size"] = request.size
        data = self._post_json("/images/generations", payload)
        items = extract_image_items(data)
        images = []
        for item_type, item_value in items:
            if item_type == "b64":
                content = decode_base64_image(item_value, MAX_IMAGE_BYTES)
            else:
                content = self._download_bytes(item_value, max_bytes=MAX_IMAGE_BYTES)
            try:
                metadata = validate_image_payload(content)
            except AIValidationError as exc:
                raise AIProviderResponseError(
                    "The AI provider returned an invalid image.",
                    provider=self.name,
                ) from exc
            images.append(
                GeneratedImageData(
                    content=content,
                    mime_type=metadata.mime_type,
                    width=metadata.width,
                    height=metadata.height,
                )
            )
        if not images:
            raise AIProviderResponseError(
                "The AI provider returned no images.",
                provider=self.name,
            )
        return ImageGenerationResult(
            images=tuple(images),
            provider=self.name,
            model=self.model,
            image_count=len(images),
        )
