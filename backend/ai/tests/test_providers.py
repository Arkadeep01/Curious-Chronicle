import base64
from unittest.mock import Mock, patch

import requests
from django.test import SimpleTestCase, override_settings

from ai.constants import MAX_PROVIDER_RESPONSE_BYTES
from ai.exceptions import (
    AIConfigurationError,
    AIDisabledError,
    AIProviderAuthError,
    AIProviderRateLimited,
    AIProviderRequestError,
    AIProviderResponseError,
    AIProviderTimeout,
    AIProviderUnavailable,
)
from ai.providers.base import (
    ImageGenerationRequest,
    TextGenerationRequest,
)
from ai.providers.factory import get_image_provider, get_text_provider
from ai.providers.image_provider import MockImageProvider, OpenAIImageProvider
from ai.providers.text_provider import MockTextProvider, OpenAITextProvider
from ai.utils.validators import validate_image_payload


def make_response(status_code=200, payload=None, content=None, headers=None):
    response = Mock()
    response.status_code = status_code
    response.headers = headers or {}
    response.content = content if content is not None else b"{}"
    response.json.return_value = payload if payload is not None else {}
    return response


class MockProviderTests(SimpleTestCase):
    def test_mock_text_is_deterministic(self):
        provider = MockTextProvider(model="mock-text")
        request = TextGenerationRequest(instruction="hello", system_prompt="system")
        first = provider.generate(request)
        second = provider.generate(request)
        self.assertEqual(first.text, second.text)
        self.assertEqual(first.provider, "mock")
        self.assertEqual(first.model, "mock-text")
        self.assertGreaterEqual(first.input_tokens, 1)
        self.assertGreaterEqual(first.output_tokens, 1)

    def test_mock_text_can_fail_then_recover(self):
        provider = MockTextProvider(fail_mode="timeout", fail_times=1)
        request = TextGenerationRequest(instruction="hello", system_prompt="system")
        with self.assertRaises(AIProviderTimeout):
            provider.generate(request)
        result = provider.generate(request)
        self.assertTrue(result.text.startswith("Mock response"))

    def test_mock_text_can_fail_forever(self):
        provider = MockTextProvider(fail_mode="unavailable", fail_times=None)
        request = TextGenerationRequest(instruction="hello", system_prompt="system")
        with self.assertRaises(AIProviderUnavailable):
            provider.generate(request)

    def test_mock_image_returns_valid_png(self):
        provider = MockImageProvider(model="mock-image")
        result = provider.generate(ImageGenerationRequest(prompt="a dot"))
        self.assertEqual(result.image_count, 1)
        self.assertEqual(result.provider, "mock")
        metadata = validate_image_payload(result.images[0].content)
        self.assertEqual(metadata.mime_type, "image/png")
        self.assertEqual(metadata.width, 1)
        self.assertEqual(metadata.height, 1)


class ProviderFactoryTests(SimpleTestCase):
    @override_settings(AI_ENABLED=False)
    def test_factory_rejects_disabled_ai(self):
        with self.assertRaises(AIDisabledError):
            get_text_provider()
        with self.assertRaises(AIDisabledError):
            get_image_provider()

    @override_settings(
        AI_ENABLED=True,
        AI_TEXT_PROVIDER="",
        AI_TEXT_MODEL="",
        AI_TEXT_API_KEY="",
    )
    def test_factory_rejects_missing_text_provider(self):
        with self.assertRaises(AIConfigurationError) as context:
            get_text_provider()
        self.assertEqual(context.exception.code, "provider_not_configured")

    @override_settings(
        AI_ENABLED=True,
        AI_TEXT_PROVIDER="unsupported-provider",
        AI_TEXT_MODEL="model",
    )
    def test_factory_rejects_unsupported_provider(self):
        with self.assertRaises(AIConfigurationError) as context:
            get_text_provider()
        self.assertEqual(context.exception.code, "unsupported_provider")

    @override_settings(
        AI_ENABLED=True,
        AI_TEXT_PROVIDER="openai",
        AI_TEXT_MODEL="configured-model",
        AI_TEXT_API_KEY="",
        AI_TEXT_BASE_URL="https://api.example.com/v1",
    )
    def test_factory_requires_api_key(self):
        with self.assertRaises(AIConfigurationError) as context:
            get_text_provider()
        self.assertEqual(context.exception.code, "missing_api_key")

    @override_settings(
        AI_ENABLED=True,
        AI_TEXT_PROVIDER="openai",
        AI_TEXT_MODEL="",
        AI_TEXT_API_KEY="sk-test-secret-key-123456",
        AI_TEXT_BASE_URL="https://api.example.com/v1",
    )
    def test_factory_requires_model(self):
        with self.assertRaises(AIConfigurationError) as context:
            get_text_provider()
        self.assertEqual(context.exception.code, "missing_model")

    @override_settings(
        AI_ENABLED=True,
        DEBUG=False,
        AI_TEXT_PROVIDER="openai",
        AI_TEXT_MODEL="configured-model",
        AI_TEXT_API_KEY="sk-test-secret-key-123456",
        AI_TEXT_BASE_URL="http://api.example.com/v1",
    )
    def test_factory_rejects_insecure_base_url(self):
        with self.assertRaises(AIConfigurationError) as context:
            get_text_provider()
        self.assertEqual(context.exception.code, "insecure_base_url")

    @override_settings(
        AI_ENABLED=True,
        AI_TEXT_PROVIDER="mock",
        AI_TEXT_MODEL="",
        AI_IMAGE_PROVIDER="mock",
        AI_IMAGE_MODEL="",
    )
    def test_factory_builds_mock_providers(self):
        self.assertIsInstance(get_text_provider(), MockTextProvider)
        self.assertIsInstance(get_image_provider(), MockImageProvider)

    def test_provider_repr_does_not_expose_key(self):
        provider = OpenAITextProvider(
            api_key="sk-super-secret-key-123456",
            model="configured-model",
            base_url="https://api.example.com/v1",
            timeout=5,
            max_retries=0,
        )
        self.assertNotIn("sk-super", repr(provider))


class OpenAITextProviderTests(SimpleTestCase):
    def build_provider(self, max_retries=0):
        return OpenAITextProvider(
            api_key="sk-test-secret-key-123456",
            model="configured-model",
            base_url="https://api.example.com/v1",
            timeout=5,
            max_retries=max_retries,
        )

    def request(self):
        return TextGenerationRequest(instruction="hello", system_prompt="system")

    def test_successful_text_generation(self):
        payload = {
            "choices": [{"message": {"content": "Hello back"}}],
            "usage": {"prompt_tokens": 7, "completion_tokens": 3},
        }
        with patch("ai.providers.base.requests.post") as post:
            post.return_value = make_response(payload=payload)
            result = self.build_provider().generate(self.request())
            self.assertEqual(result.text, "Hello back")
            self.assertEqual(result.provider, "openai")
            self.assertEqual(result.model, "configured-model")
            self.assertEqual(result.input_tokens, 7)
            self.assertEqual(result.output_tokens, 3)
            called_url = post.call_args.args[0]
            self.assertEqual(called_url, "https://api.example.com/v1/chat/completions")
            self.assertEqual(
                post.call_args.kwargs["headers"]["Authorization"],
                "Bearer sk-test-secret-key-123456",
            )

    def test_timeout_is_retried_then_normalized(self):
        with patch(
            "ai.providers.base.requests.post",
            side_effect=requests.Timeout("timeout"),
        ) as post, patch("ai.providers.base.time.sleep") as sleep:
            with self.assertRaises(AIProviderTimeout):
                self.build_provider(max_retries=2).generate(self.request())
            self.assertEqual(post.call_count, 3)
            self.assertEqual(sleep.call_count, 2)

    def test_auth_error_is_not_retried_and_does_not_leak_key(self):
        response = make_response(
            status_code=401,
            content=b'{"error":{"message":"bad key"}}',
        )
        with patch("ai.providers.base.requests.post", return_value=response) as post:
            with self.assertRaises(AIProviderAuthError) as context:
                self.build_provider(max_retries=3).generate(self.request())
            self.assertEqual(post.call_count, 1)
            self.assertNotIn("sk-test-secret", str(context.exception))

    def test_rate_limit_is_retried_then_succeeds(self):
        rate_limited = make_response(
            status_code=429,
            headers={"Retry-After": "0"},
        )
        success = make_response(
            payload={"choices": [{"message": {"content": "Recovered"}}]},
        )
        with patch(
            "ai.providers.base.requests.post",
            side_effect=[rate_limited, success],
        ) as post, patch("ai.providers.base.time.sleep"):
            result = self.build_provider(max_retries=1).generate(self.request())
            self.assertEqual(result.text, "Recovered")
            self.assertEqual(post.call_count, 2)

    def test_rate_limit_exhaustion_is_normalized(self):
        rate_limited = make_response(
            status_code=429,
            headers={"Retry-After": "0"},
        )
        with patch(
            "ai.providers.base.requests.post",
            return_value=rate_limited,
        ) as post, patch("ai.providers.base.time.sleep"):
            with self.assertRaises(AIProviderRateLimited):
                self.build_provider(max_retries=1).generate(self.request())
            self.assertEqual(post.call_count, 2)

    def test_server_error_is_retried_then_normalized(self):
        server_error = make_response(status_code=500)
        with patch(
            "ai.providers.base.requests.post",
            return_value=server_error,
        ) as post, patch("ai.providers.base.time.sleep"):
            with self.assertRaises(AIProviderUnavailable):
                self.build_provider(max_retries=1).generate(self.request())
            self.assertEqual(post.call_count, 2)

    def test_bad_request_is_not_retried(self):
        bad_request = make_response(status_code=400)
        with patch(
            "ai.providers.base.requests.post",
            return_value=bad_request,
        ) as post:
            with self.assertRaises(AIProviderRequestError):
                self.build_provider(max_retries=2).generate(self.request())
            self.assertEqual(post.call_count, 1)

    def test_invalid_json_is_normalized(self):
        response = make_response()
        response.json.side_effect = ValueError("invalid json")
        with patch("ai.providers.base.requests.post", return_value=response):
            with self.assertRaises(AIProviderResponseError):
                self.build_provider().generate(self.request())

    def test_oversized_response_is_rejected(self):
        response = make_response(
            content=b"x" * (MAX_PROVIDER_RESPONSE_BYTES + 1)
        )
        with patch("ai.providers.base.requests.post", return_value=response):
            with self.assertRaises(AIProviderResponseError):
                self.build_provider().generate(self.request())

    def test_empty_text_response_is_normalized(self):
        payload = {"choices": [{"message": {"content": "   "}}]}
        with patch(
            "ai.providers.base.requests.post",
            return_value=make_response(payload=payload),
        ):
            with self.assertRaises(AIProviderResponseError):
                self.build_provider().generate(self.request())


class OpenAIImageProviderTests(SimpleTestCase):
    def build_provider(self):
        return OpenAIImageProvider(
            api_key="sk-test-image-secret-123456",
            model="configured-image-model",
            base_url="https://api.example.com/v1",
            timeout=5,
            max_retries=0,
        )

    def test_base64_image_generation(self):
        png = MockImageProvider().generate(
            ImageGenerationRequest(prompt="dot")
        ).images[0].content
        payload = {
            "data": [{"b64_json": base64.b64encode(png).decode("ascii")}]
        }
        with patch(
            "ai.providers.base.requests.post",
            return_value=make_response(payload=payload),
        ):
            result = self.build_provider().generate(
                ImageGenerationRequest(prompt="a dot")
            )
            self.assertEqual(result.image_count, 1)
            self.assertEqual(result.images[0].mime_type, "image/png")
            self.assertEqual(result.images[0].width, 1)

    def test_invalid_base64_image_is_normalized(self):
        payload = {"data": [{"b64_json": "not-valid-base64!!!"}]}
        with patch(
            "ai.providers.base.requests.post",
            return_value=make_response(payload=payload),
        ):
            with self.assertRaises(AIProviderResponseError):
                self.build_provider().generate(
                    ImageGenerationRequest(prompt="a dot")
                )

    def test_private_image_url_is_rejected(self):
        payload = {"data": [{"url": "https://127.0.0.1/image.png"}]}
        with patch(
            "ai.providers.base.requests.post",
            return_value=make_response(payload=payload),
        ), patch("ai.providers.base.requests.get") as get:
            with self.assertRaises(AIProviderResponseError):
                self.build_provider().generate(
                    ImageGenerationRequest(prompt="a dot")
                )
            get.assert_not_called()

    def test_insecure_image_url_is_rejected(self):
        payload = {"data": [{"url": "http://images.example.com/image.png"}]}
        with patch(
            "ai.providers.base.requests.post",
            return_value=make_response(payload=payload),
        ), patch("ai.providers.base.requests.get") as get:
            with self.assertRaises(AIProviderResponseError):
                self.build_provider().generate(
                    ImageGenerationRequest(prompt="a dot")
                )
            get.assert_not_called()
