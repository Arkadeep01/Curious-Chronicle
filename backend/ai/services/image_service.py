import logging
import time
from dataclasses import dataclass
from datetime import timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from ai.config import get_config
from ai.constants import (
    DEFAULT_IMAGE_ASPECT_RATIO,
    DEFAULT_IMAGE_STYLE,
    ERROR_INTERNAL,
    GenerationStatus,
    GenerationType,
    IMAGE_ASPECT_RATIOS,
    IMAGE_STYLES,
    MAX_IMAGE_COUNT,
    MAX_IMAGE_PROMPT_LENGTH,
)
from ai.exceptions import AIDisabledError, AIPermissionDenied, AIProviderResponseError, AIValidationError
from ai.models import AIGeneratedImage, AIGeneration, AIImageJob
from ai.prompts.image_prompts import ASPECT_RATIO_SIZES, build_image_prompt, normalize_aspect_ratio, normalize_style
from ai.providers.base import ImageGenerationRequest
from ai.providers.factory import get_image_provider
from ai.services.moderation_service import check_instruction
from ai.services.usage_service import get_quota_snapshot, record_image_usage, release_quota, reserve_quota
from ai.utils.image_utils import normalize_image_content, validate_aspect_ratio
from ai.utils.sanitizers import sanitize_error_message, strip_control_characters

logger = logging.getLogger(__name__)

MAX_IMAGE_SUMMARY = 1000
MAX_IMAGE_TITLE = 200
MAX_IMAGE_CATEGORY = 100


@dataclass(frozen=True)
class ImageJobOutcome:
    job: AIImageJob
    images: tuple
    quota: object


def _clean(value, field, max_length, *, required=False):
    if value is None:
        value = ''
    if not isinstance(value, str):
        raise AIValidationError(f'The {field} field must be text.', code='invalid_input', details={'field': field})
    cleaned = ' '.join(strip_control_characters(value, allow_newlines=True).split()).strip()
    if required and not cleaned:
        raise AIValidationError(f'The {field} field is required.', code='empty_input', details={'field': field})
    if len(cleaned) > max_length:
        raise AIValidationError(f'The {field} field exceeds the maximum length of {max_length} characters.', code='input_too_long', details={'field': field, 'max_length': max_length})
    return cleaned


def _clean_int(value, field, *, default, minimum, maximum):
    if value in (None, ''):
        return default
    if isinstance(value, bool) or not isinstance(value, int):
        raise AIValidationError(f'The {field} field must be an integer.', code='invalid_input', details={'field': field})
    if value < minimum or value > maximum:
        raise AIValidationError(f'The {field} field must be between {minimum} and {maximum}.', code='invalid_input', details={'field': field, 'min': minimum, 'max': maximum})
    return value


def _resolve_post(user, post_id):
    if post_id in (None, ''):
        return None
    try:
        pk = int(post_id)
    except (TypeError, ValueError) as exc:
        raise AIValidationError('The post_id field must be a valid integer.', code='invalid_input', details={'field': 'post_id'}) from exc
    from api.models import Post
    post = Post.objects.filter(id=pk).first()
    if post is None or post.user_id != getattr(user, 'id', None):
        raise AIPermissionDenied('You do not have access to this post.')
    return post


def validate_image_request(user, data):
    prompt = _clean(data.get('prompt'), 'prompt', MAX_IMAGE_PROMPT_LENGTH)
    title = _clean(data.get('title') or data.get('blog_title'), 'title', MAX_IMAGE_TITLE)
    category = _clean(data.get('category') or data.get('blog_category'), 'category', MAX_IMAGE_CATEGORY)
    summary = _clean(data.get('summary') or data.get('content_summary') or data.get('content'), 'summary', MAX_IMAGE_SUMMARY)
    style = normalize_style(data.get('style') or data.get('image_style'))
    if style is None:
        raise AIValidationError('The requested image style is not supported.', code='invalid_input', details={'field': 'style', 'supported_styles': list(IMAGE_STYLES)})
    aspect_ratio = normalize_aspect_ratio(data.get('aspect_ratio'))
    if aspect_ratio is None:
        raise AIValidationError('The requested aspect ratio is not supported.', code='invalid_input', details={'field': 'aspect_ratio', 'supported_aspect_ratios': list(IMAGE_ASPECT_RATIOS)})
    count = _clean_int(data.get('image_count') or data.get('number_of_images'), 'image_count', default=1, minimum=1, maximum=MAX_IMAGE_COUNT)
    post = _resolve_post(user, data.get('post_id'))
    if not any([prompt, title, summary]):
        raise AIValidationError('Provide a prompt, title, or content summary for image generation.', code='empty_input', details={'field': 'prompt'})
    final_prompt = build_image_prompt(prompt=prompt, title=title, category=category, summary=summary, style=style, aspect_ratio=aspect_ratio)
    if len(final_prompt) > 4000:
        final_prompt = final_prompt[:4000].rstrip()
    return {
        'prompt': final_prompt,
        'raw_prompt': prompt,
        'title': title,
        'category': category,
        'summary': summary,
        'style': style,
        'aspect_ratio': aspect_ratio,
        'image_count': count,
        'post': post,
    }


def _reserve_and_create_generation(user, post, provider, *, image_count):
    for _ in range(image_count):
        reserve_quota(user, GenerationType.IMAGE)
    try:
        return AIGeneration.objects.create(
            user=user,
            post=post,
            generation_type=GenerationType.IMAGE,
            provider=provider.name,
            model=provider.model,
            status=GenerationStatus.QUEUED,
        )
    except Exception:
        for _ in range(image_count):
            release_quota(user, GenerationType.IMAGE)
        raise


def _mark_generation_failed(generation, error, started):
    if generation is None:
        return
    generation.status = GenerationStatus.FAILED
    generation.latency_ms = max(0, int((time.monotonic() - started) * 1000))
    generation.completed_at = timezone.now()
    generation.error_code = getattr(error, 'code', ERROR_INTERNAL)
    generation.error_detail = sanitize_error_message(str(error))
    generation.save(update_fields=['status', 'latency_ms', 'completed_at', 'error_code', 'error_detail'])


def _reserve_image_units(user, image_count):
    reserved = 0
    try:
        for _ in range(image_count):
            reserve_quota(user, GenerationType.IMAGE)
            reserved += 1
    except Exception:
        for _ in range(reserved):
            release_quota(user, GenerationType.IMAGE)
        raise


def _create_job(user, payload, *, idempotency_key=''):
    config = get_config()
    if not config.enabled or not config.image_enabled:
        raise AIDisabledError()
    validated = validate_image_request(user, payload)
    get_image_provider()  # validates config
    moderation = check_instruction(validated['prompt'])
    if not moderation.allowed:
        raise AIValidationError(moderation.message, code=moderation.code)

    if idempotency_key:
        existing = AIImageJob.objects.filter(user=user, idempotency_key=idempotency_key).order_by('-created_at').first()
        if existing:
            return existing, False

    # Reserve usage atomically per unit before generation; reservation is kept on provider failure
    _reserve_image_units(user, validated['image_count'])
    try:
        job = AIImageJob.objects.create(
            user=user,
            post=validated['post'],
            prompt=validated['prompt'],
            style=validated['style'],
            aspect_ratio=validated['aspect_ratio'],
            image_count=validated['image_count'],
            status=GenerationStatus.QUEUED,
            idempotency_key=idempotency_key or '',
            max_attempts=max(1, int(getattr(config, 'max_retries', 2))) + 1,
        )
    except Exception:
        for _ in range(validated['image_count']):
            release_quota(user, GenerationType.IMAGE)
        raise
    return job, True


def create_image_job(user, payload, *, idempotency_key=''):
    job, created = _create_job(user, payload, idempotency_key=idempotency_key)
    return job, created


def process_image_job(job_id):
    job = AIImageJob.objects.select_related('user', 'post').filter(id=job_id).first()
    if job is None:
        return None
    if job.status in {GenerationStatus.SUCCEEDED, GenerationStatus.FAILED, GenerationStatus.REJECTED}:
        return job

    config = get_config()
    if not config.enabled or not config.image_enabled:
        job.status = GenerationStatus.FAILED
        job.last_error = 'AI image generation is disabled.'
        job.completed_at = timezone.now()
        job.save(update_fields=['status', 'last_error', 'completed_at', 'updated_at'])
        return job

    provider = get_image_provider()
    started = time.monotonic()
    generation = job.generation
    try:
        if generation is None:
            generation = AIGeneration.objects.create(
                user=job.user,
                post=job.post,
                generation_type=GenerationType.IMAGE,
                provider=provider.name,
                model=provider.model,
                status=GenerationStatus.QUEUED,
            )
            job.generation = generation
        job.status = GenerationStatus.RUNNING
        job.attempts = (job.attempts or 0) + 1
        job.last_error = ''
        job.save(update_fields=['generation', 'status', 'attempts', 'last_error', 'updated_at'])

        AIGeneration.objects.filter(pk=generation.pk).update(status=GenerationStatus.RUNNING)
        saved_images = []
        for _ in range(job.image_count):
            request = ImageGenerationRequest(prompt=job.prompt, size=ASPECT_RATIO_SIZES.get(job.aspect_ratio))
            result = provider.generate(request)
            if not result.images:
                raise AIProviderResponseError('The AI provider returned no images.', provider=provider.name)
            for image_data in result.images:
                content, metadata = normalize_image_content(image_data.content, declared_mime_type=image_data.mime_type)
                # best-effort aspect ratio check; do not fail valid safe image if provider is approximate
                validate_aspect_ratio(metadata.width, metadata.height, job.aspect_ratio)
                ext = {'image/png': '.png', 'image/jpeg': '.jpg', 'image/webp': '.webp'}[metadata.mime_type]
                from django.core.files.base import ContentFile
                import uuid
                saved_images.append(AIGeneratedImage(
                    generation=generation,
                    job=job,
                    image=ContentFile(content, name=f"{uuid.uuid4().hex}{ext}"),
                    width=metadata.width,
                    height=metadata.height,
                    mime_type=metadata.mime_type,
                    prompt=job.prompt,
                    style=job.style,
                    aspect_ratio=job.aspect_ratio,
                    expires_at=timezone.now() + timedelta(days=config.image_retention_days),
                ))
                if len(saved_images) >= job.image_count:
                    break
            if len(saved_images) >= job.image_count:
                break

        if not saved_images:
            raise AIProviderResponseError('The AI provider returned no usable images.', provider=provider.name)

        with transaction.atomic():
            AIGeneratedImage.objects.bulk_create(saved_images)
            generation.status = GenerationStatus.SUCCEEDED
            generation.latency_ms = max(0, int((time.monotonic() - started) * 1000))
            generation.completed_at = timezone.now()
            generation.error_code = ''
            generation.error_detail = ''
            generation.save(update_fields=['status', 'latency_ms', 'completed_at', 'error_code', 'error_detail'])
            record_image_usage(generation, len(saved_images), config)
            job.status = GenerationStatus.SUCCEEDED
            job.completed_at = timezone.now()
            job.last_error = ''
            job.save(update_fields=['status', 'completed_at', 'last_error', 'updated_at'])
        return job
    except Exception as exc:
        logger.exception('AI image job failed', extra={'job_id': job.id})
        if generation is not None:
            _mark_generation_failed(generation, exc, started)
        # Requeue only when async worker mode is enabled and attempts remain.
        from django.conf import settings
        if getattr(settings, 'AI_IMAGE_ASYNC', True) and job.attempts < (job.max_attempts or 1):
            job.status = GenerationStatus.QUEUED
            job.last_error = sanitize_error_message(str(exc))[:500]
            job.completed_at = None
            job.save(update_fields=['status', 'last_error', 'completed_at', 'updated_at'])
            return job
        job.status = GenerationStatus.FAILED
        job.last_error = sanitize_error_message(str(exc))[:500]
        job.completed_at = timezone.now()
        job.save(update_fields=['status', 'last_error', 'completed_at', 'updated_at'])
        return job


def get_job_for_user(user, job_id):
    job = AIImageJob.objects.filter(request_id=job_id, user=user).select_related('generation').prefetch_related('images').first()
    if job is None:
        raise AIPermissionDenied('You do not have access to this image job.')
    return job


def get_image_for_user(user, image_id):
    image = AIGeneratedImage.objects.select_related('generation', 'job').filter(id=image_id, generation__user=user).first()
    if image is None:
        raise AIPermissionDenied('You do not have access to this image.')
    return image


def image_payload(image, request=None):
    # Auth-protected preview endpoint; avoid exposing raw media URLs.
    path = f"/api/ai/images/{image.id}/file/"
    url = request.build_absolute_uri(path) if request is not None else path
    return {
        'id': image.id,
        'reference_id': str(image.reference_id),
        'url': url,
        'width': image.width,
        'height': image.height,
        'mime_type': image.mime_type,
        'is_accepted': image.is_accepted,
        'style': image.style,
        'aspect_ratio': image.aspect_ratio,
        'created_at': image.created_at.isoformat() if image.created_at else None,
    }


def job_payload(job, request=None):
    images = [image_payload(img, request=request) for img in job.images.all().order_by('id')]
    return {
        'job_id': str(job.request_id),
        'id': job.id,
        'status': job.status,
        'prompt': job.prompt,
        'style': job.style,
        'aspect_ratio': job.aspect_ratio,
        'image_count': job.image_count,
        'images': images,
        'error': job.last_error or '',
        'created_at': job.created_at.isoformat() if job.created_at else None,
        'completed_at': job.completed_at.isoformat() if job.completed_at else None,
    }
