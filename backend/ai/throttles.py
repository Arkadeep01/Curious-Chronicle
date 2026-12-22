from django.conf import settings
from rest_framework.throttling import UserRateThrottle


class DynamicRateThrottle(UserRateThrottle):
    setting_name = None
    default_rate = None

    def get_rate(self):
        return getattr(settings, self.setting_name, self.default_rate)


class AIEndpointThrottle(DynamicRateThrottle):
    scope = "ai"
    setting_name = "AI_THROTTLE_RATE"
    default_rate = "60/min"


class AITextGenerationThrottle(DynamicRateThrottle):
    scope = "ai_text"
    setting_name = "AI_TEXT_THROTTLE_RATE"
    default_rate = "10/min"


class AIImageGenerationThrottle(DynamicRateThrottle):
    scope = "ai_image"
    setting_name = "AI_IMAGE_THROTTLE_RATE"
    default_rate = "3/min"
