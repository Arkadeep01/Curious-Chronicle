from django.conf import settings
from rest_framework.permissions import BasePermission


class IsAIConfigured(BasePermission):
    message = "AI features are not enabled."

    def has_permission(self, request, view):
        return bool(getattr(settings, "AI_ENABLED", False))


class IsGenerationOwner(BasePermission):
    message = "You do not have access to this AI generation."

    def has_object_permission(self, request, view, obj):
        user = getattr(request, "user", None)
        return bool(
            user
            and user.is_authenticated
            and getattr(obj, "user_id", None) == user.id
        )
