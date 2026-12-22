from drf_yasg.utils import swagger_auto_schema
from rest_framework.permissions import IsAuthenticated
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
from ai.services.writing_service import generate_writing
from ai.services.image_service import create_image_job, get_job_for_user, job_payload, get_image_for_user, image_payload, process_image_job
from ai.services.usage_service import get_usage_summary, get_quota_snapshot
from ai.constants import GenerationType
from ai.throttles import AIEndpointThrottle, AITextGenerationThrottle, AIImageGenerationThrottle
from rest_framework.permissions import AllowAny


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

class ImageGenerationView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [AIEndpointThrottle, AIImageGenerationThrottle]

    def post(self, request):
        from ai.serializers import ImageGenerationRequestSerializer
        serializer = ImageGenerationRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        idem = data.pop('idempotency_key', '') or request.headers.get('X-Idempotency-Key', '')
        try:
            job, created = create_image_job(request.user, data, idempotency_key=idem)
            from django.conf import settings
            if created and not getattr(settings, 'AI_IMAGE_ASYNC', True):
                process_image_job(job.id)
                job.refresh_from_db()
            elif created:
                # enqueue lightweight background processing for local/dev when no external worker is running
                import threading
                threading.Thread(target=process_image_job, args=(job.id,), daemon=True).start()
            payload = job_payload(job, request=request)
            quota = get_quota_snapshot(request.user, GenerationType.IMAGE)
            payload['remaining_quota'] = quota.remaining
            payload['quota'] = quota.as_dict()
        except AIError as exc:
            return _ai_error_response(exc)
        except Exception:
            return Response({'error': {'code': ERROR_INTERNAL, 'message': 'The AI request could not be completed.'}}, status=500)
        return Response(payload, status=202 if payload['status'] in {'queued', 'running'} else 200)


class ImageJobDetailView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [AIEndpointThrottle]

    def get(self, request, job_id):
        try:
            job = get_job_for_user(request.user, job_id)
            from django.conf import settings
            if job.status == 'queued' and not getattr(settings, 'AI_IMAGE_ASYNC', True):
                process_image_job(job.id)
                job = get_job_for_user(request.user, job_id)
            payload = job_payload(job, request=request)
            quota = get_quota_snapshot(request.user, GenerationType.IMAGE)
            payload['remaining_quota'] = quota.remaining
            payload['quota'] = quota.as_dict()
            return Response(payload)
        except AIError as exc:
            return _ai_error_response(exc)


class ImageAcceptView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [AIEndpointThrottle]

    def post(self, request, image_id):
        from django.utils import timezone
        try:
            image = get_image_for_user(request.user, image_id)
            image.is_accepted = True
            image.accepted_at = timezone.now()
            image.expires_at = None
            image.save(update_fields=['is_accepted', 'accepted_at', 'expires_at'])
            return Response({'message': 'Image accepted.', 'image': image_payload(image, request=request)})
        except AIError as exc:
            return _ai_error_response(exc)


class ImageDeleteView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [AIEndpointThrottle]

    def delete(self, request, image_id):
        try:
            image = get_image_for_user(request.user, image_id)
            # never delete images referenced by posts
            from api.models import Post
            if image.is_accepted and Post.objects.filter(user=request.user, image=image.image.name).exists():
                return Response({'error': {'code': 'invalid_input', 'message': 'Accepted images referenced by posts cannot be deleted.'}}, status=400)
            image.image.delete(save=False)
            image.delete()
            return Response(status=204)
        except AIError as exc:
            return _ai_error_response(exc)

class ImageFileView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [AIEndpointThrottle]

    def get(self, request, image_id):
        from django.http import FileResponse
        try:
            image = get_image_for_user(request.user, image_id)
            image.image.open('rb')
            return FileResponse(image.image.open('rb'), content_type=image.mime_type)
        except AIError as exc:
            return _ai_error_response(exc)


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
