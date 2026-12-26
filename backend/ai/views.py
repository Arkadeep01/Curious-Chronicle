from drf_yasg.utils import swagger_auto_schema
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from ai.config import get_config
from ai.constants import ERROR_INTERNAL
from ai.exceptions import (
    AIConfigurationError,
    AIDisabledError,
    AIError,
    AIPermissionDenied,
    AIProviderError,
    AIProviderRateLimited,
    AIProviderTimeout,
    AIQuotaExceeded,
    AIValidationError,
)
from ai.serializers import (
    CapabilitiesSerializer,
    TitleGenerationRequestSerializer,
    TitleGenerationResponseSerializer,
    UsageSerializer,
    WritingRequestSerializer,
    WritingResponseSerializer,
)
from ai.services.title_service import generate_titles
from ai.services.usage_service import get_usage_summary
from ai.services.writing_service import generate_writing
from ai.throttles import AIEndpointThrottle, AITextGenerationThrottle


def _ai_error_status(exc):
    if isinstance(exc, (AIDisabledError, AIConfigurationError)):
        return 503
    if isinstance(exc, AIValidationError):
        return 400
    if isinstance(exc, AIQuotaExceeded):
        return 429
    if isinstance(exc, AIPermissionDenied):
        return 403
    if isinstance(exc, AIProviderTimeout):
        return 504
    if isinstance(exc, AIProviderRateLimited):
        return 429
    if isinstance(exc, AIProviderError):
        return 502
    return 500


def _ai_error_response(exc):
    return Response({"error": exc.as_dict()}, status=_ai_error_status(exc))


class CapabilitiesView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [AIEndpointThrottle]

    @swagger_auto_schema(responses={200: CapabilitiesSerializer})
    def get(self, request):
        report = get_config().capability_report()
        return Response(CapabilitiesSerializer(report).data)


class UsageView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [AIEndpointThrottle]

    @swagger_auto_schema(responses={200: UsageSerializer})
    def get(self, request):
        summary = get_usage_summary(request.user)
        return Response(UsageSerializer(summary).data)


class TitleGenerationView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [AIEndpointThrottle, AITextGenerationThrottle]

    @swagger_auto_schema(
        request_body=TitleGenerationRequestSerializer,
        responses={200: TitleGenerationResponseSerializer},
    )
    def post(self, request):
        serializer = TitleGenerationRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            outcome = generate_titles(request.user, **serializer.validated_data)
        except AIError as exc:
            return _ai_error_response(exc)
        except Exception:
            return Response(
                {
                    "error": {
                        "code": ERROR_INTERNAL,
                        "message": "The AI request could not be completed.",
                    }
                },
                status=500,
            )
        payload = {
            "generation_id": str(outcome.generation.request_id),
            "suggestions": list(outcome.suggestions),
            "provider": outcome.generation.provider,
            "model": outcome.generation.model,
            "status": outcome.generation.status,
            "remaining_quota": outcome.quota.remaining,
            "quota": outcome.quota.as_dict(),
            "language": outcome.language,
            "tone": outcome.tone,
            "number_of_suggestions": len(outcome.suggestions),
        }
        return Response(TitleGenerationResponseSerializer(payload).data)


class WritingActionView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [AIEndpointThrottle, AITextGenerationThrottle]
    action = None

    @swagger_auto_schema(request_body=WritingRequestSerializer, responses={200: WritingResponseSerializer})
    def post(self, request):
        serializer = WritingRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        action = self.action or data.get('action') or ''
        try:
            outcome = generate_writing(request.user, data, action_override=action)
        except AIError as exc:
            return _ai_error_response(exc)
        except Exception:
            return Response(
                {"error": {"code": ERROR_INTERNAL, "message": "The AI request could not be completed."}},
                status=500,
            )
        payload = {
            "generation_id": str(outcome.generation.request_id),
            "action": outcome.action,
            "mode": outcome.mode,
            "tone": outcome.tone,
            "language": outcome.language,
            "language_code": outcome.language_code,
            "output": outcome.output,
            "word_count": outcome.word_count,
            "provider": outcome.generation.provider,
            "model": outcome.generation.model,
            "status": outcome.generation.status,
            "remaining_quota": outcome.quota.remaining,
            "quota": outcome.quota.as_dict(),
        }
        return Response(WritingResponseSerializer(payload).data)


class PhraseGenerationView(WritingActionView):
    action = "phrase"


class WritingRewriteView(WritingActionView):
    action = "rewrite"


class WritingContinueView(WritingActionView):
    action = "continue"


class WritingExpandView(WritingActionView):
    action = "expand"


class WritingShortenView(WritingActionView):
    action = "shorten"


class WritingGrammarView(WritingActionView):
    action = "grammar"


class WritingToneView(WritingActionView):
    action = "tone"


class HealthView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        return Response({"status": "ok"})


class AIHealthView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        config = get_config()
        return Response({"status": "ok", "ai_enabled": config.enabled, "features": config.capability_report().get("features", {})})
