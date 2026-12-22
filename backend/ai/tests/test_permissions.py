from django.contrib.auth import get_user_model
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIRequestFactory, APITestCase

from ai.constants import GenerationStatus, GenerationType
from ai.models import AIGeneration, AIQuotaCounter, AIUsageLog
from ai.permissions import IsAIConfigured, IsGenerationOwner

User = get_user_model()

AI_ENABLED_SETTINGS = {
    "AI_ENABLED": True,
    "AI_TEXT_PROVIDER": "mock",
    "AI_TEXT_MODEL": "mock-text",
    "AI_IMAGE_PROVIDER": "mock",
    "AI_IMAGE_MODEL": "mock-image",
}


def make_user(email, username):
    return User.objects.create_user(
        username=username,
        email=email,
        password="StrongPass123!",
    )


class AIEndpointPermissionTests(APITestCase):
    def setUp(self):
        self.user = make_user("user@example.com", "user")
        self.other = make_user("other@example.com", "other")

    def test_capabilities_requires_authentication(self):
        response = self.client.get("/api/ai/capabilities/")
        self.assertEqual(response.status_code, 401)

    def test_usage_requires_authentication(self):
        response = self.client.get("/api/ai/usage/")
        self.assertEqual(response.status_code, 401)

    @override_settings(AI_ENABLED=False)
    def test_capabilities_reports_disabled_ai(self):
        self.client.force_authenticate(self.user)
        response = self.client.get("/api/ai/capabilities/")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["enabled"])
        self.assertEqual(response.data["generation_types"], [])
        self.assertFalse(response.data["providers"]["text"]["available"])
        self.assertFalse(response.data["providers"]["image"]["available"])

    @override_settings(**AI_ENABLED_SETTINGS)
    def test_capabilities_reports_mock_providers(self):
        self.client.force_authenticate(self.user)
        response = self.client.get("/api/ai/capabilities/")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["enabled"])
        self.assertEqual(response.data["generation_types"], ["text", "image"])
        self.assertTrue(response.data["providers"]["text"]["available"])
        self.assertTrue(response.data["providers"]["image"]["available"])
        self.assertEqual(response.data["providers"]["text"]["provider"], "mock")

    @override_settings(
        AI_ENABLED=True,
        AI_TEXT_PROVIDER="openai",
        AI_TEXT_MODEL="configured-model",
        AI_TEXT_API_KEY="sk-test-secret-key-123456789",
        AI_TEXT_BASE_URL="https://api.example.com/v1",
        AI_IMAGE_PROVIDER="openai",
        AI_IMAGE_MODEL="configured-image-model",
        AI_IMAGE_API_KEY="sk-test-image-secret-123456789",
        AI_IMAGE_BASE_URL="https://api.example.com/v1",
    )
    def test_capabilities_does_not_expose_api_keys(self):
        self.client.force_authenticate(self.user)
        response = self.client.get("/api/ai/capabilities/")
        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")
        self.assertNotIn("sk-test-secret-key", content)
        self.assertNotIn("sk-test-image-secret", content)
        self.assertNotIn("AI_TEXT_API_KEY", content)
        self.assertNotIn("AI_IMAGE_API_KEY", content)
        self.assertTrue(response.data["providers"]["text"]["available"])

    @override_settings(**AI_ENABLED_SETTINGS)
    def test_usage_is_scoped_to_requesting_user(self):
        generation = AIGeneration.objects.create(
            user=self.other,
            generation_type=GenerationType.TEXT,
            provider="mock",
            model="mock-text",
            status=GenerationStatus.SUCCEEDED,
        )
        AIUsageLog.objects.create(
            generation=generation,
            input_tokens=100,
            output_tokens=50,
        )
        AIQuotaCounter.objects.create(
            user=self.other,
            usage_date=timezone.localdate(),
            generation_type=GenerationType.TEXT,
            used_count=3,
        )
        self.client.force_authenticate(self.user)
        response = self.client.get("/api/ai/usage/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["quota"]["text"]["used"], 0)
        self.assertEqual(response.data["usage"]["text"]["generations"], 0)
        self.assertEqual(response.data["usage"]["text"]["input_tokens"], 0)

    def test_is_ai_configured_permission(self):
        request = APIRequestFactory().get("/")
        request.user = self.user
        permission = IsAIConfigured()
        with override_settings(AI_ENABLED=False):
            self.assertFalse(permission.has_permission(request, None))
        with override_settings(AI_ENABLED=True):
            self.assertTrue(permission.has_permission(request, None))

    def test_generation_owner_permission(self):
        generation = AIGeneration.objects.create(
            user=self.user,
            generation_type=GenerationType.TEXT,
            provider="mock",
            model="mock-text",
            status=GenerationStatus.SUCCEEDED,
        )
        permission = IsGenerationOwner()
        request = APIRequestFactory().get("/")
        request.user = self.user
        self.assertTrue(permission.has_object_permission(request, None, generation))
        request.user = self.other
        self.assertFalse(permission.has_object_permission(request, None, generation))
