from django.core.cache import cache
from django.test import override_settings
from rest_framework.test import APITestCase

from ai.tests.test_permissions import AI_ENABLED_SETTINGS, make_user

THROTTLE_SETTINGS = {
    **AI_ENABLED_SETTINGS,
    "AI_THROTTLE_RATE": "2/min",
    "AI_TEXT_THROTTLE_RATE": "2/min",
    "AI_IMAGE_THROTTLE_RATE": "2/min",
}


@override_settings(**THROTTLE_SETTINGS)
class AIThrottleTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.user = make_user("throttle@example.com", "throttle")
        self.client.force_authenticate(self.user)

    def test_capabilities_throttle_returns_429(self):
        for _ in range(2):
            response = self.client.get("/api/ai/capabilities/")
            self.assertEqual(response.status_code, 200)
        response = self.client.get("/api/ai/capabilities/")
        self.assertEqual(response.status_code, 429)

    def test_usage_throttle_returns_429(self):
        for _ in range(2):
            response = self.client.get("/api/ai/usage/")
            self.assertEqual(response.status_code, 200)
        response = self.client.get("/api/ai/usage/")
        self.assertEqual(response.status_code, 429)
