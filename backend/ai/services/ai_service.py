import logging
import time
from dataclasses import dataclass

from django.db import transaction
from django.utils import timezone

from ai.config import get_config
from ai.constants import ERROR_INTERNAL, GenerationStatus, GenerationType
from ai.exceptions import AIDisabledError, AIError, AIValidationError
from ai.models import AIGeneration
from ai.prompts.system_prompts import TEXT_SYSTEM_PROMPT
from ai.providers.base import TextGenerationRequest
from ai.providers.factory import get_text_provider
from ai.services.context_service import build_post_context
from ai.services.moderation_service import check_context, check_instruction
from ai.services.usage_service import record_text_usage, release_quota, reserve_quota
from ai.utils.sanitizers import sanitize_error_message
from ai.utils.validators import validate_post_ownership, validate_prompt

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class TextGenerationOutcome:
    generation: AIGeneration
    result: object
    data: object = None


class AIService:
    @staticmethod
    def _latency(started):
        return max(0, int((time.monotonic() - started) * 1000))

    @staticmethod
    def _reserve_and_create(user, post, generation_type, provider):
        reserve_quota(user, generation_type)
        try:
            return AIGeneration.objects.create(
                user=user,
                post=post,
                generation_type=generation_type,
                provider=provider.name,
                model=provider.model,
                status=GenerationStatus.QUEUED,
            )
        except Exception:
            release_quota(user, generation_type)
            raise

    @staticmethod
    def _mark_failed(generation, error, started):
        generation.status = GenerationStatus.FAILED
        generation.latency_ms = AIService._latency(started)
        generation.completed_at = timezone.now()
        generation.error_code = getattr(error, "code", ERROR_INTERNAL)
        generation.error_detail = sanitize_error_message(str(error))
        generation.save(
            update_fields=[
                "status",
                "latency_ms",
                "completed_at",
                "error_code",
                "error_detail",
            ]
        )

    @staticmethod
    def generate_text(
        user,
        instruction,
        post=None,
        system_prompt=None,
        *,
        context_block=None,
        result_parser=None,
        max_output_tokens=None,
        json_mode=False,
    ):
        config = get_config()
        if not config.enabled:
            raise AIDisabledError()
        provider = get_text_provider()
        cleaned_instruction = validate_prompt(instruction, config.max_input_length)
        validate_post_ownership(user, post)
        if context_block is None:
            resolved_context = build_post_context(post) if post is not None else ""
        else:
            resolved_context = context_block
        instruction_moderation = check_instruction(cleaned_instruction)
        if not instruction_moderation.allowed:
            raise AIValidationError(instruction_moderation.message, code=instruction_moderation.code)
        if resolved_context:
            context_moderation = check_context(resolved_context)
            if not context_moderation.allowed:
                raise AIValidationError(context_moderation.message, code=context_moderation.code)
        request = TextGenerationRequest(
            instruction=cleaned_instruction,
            system_prompt=system_prompt or TEXT_SYSTEM_PROMPT,
            context_block=resolved_context,
            max_output_tokens=max_output_tokens or config.max_output_tokens,
            json_mode=json_mode,
        )
        generation = AIService._reserve_and_create(user, post, GenerationType.TEXT, provider)
        started = time.monotonic()
        AIGeneration.objects.filter(pk=generation.pk).update(status=GenerationStatus.RUNNING)
        try:
            result = provider.generate(request)
            parsed_data = result_parser(result) if result_parser is not None else None
        except AIError as exc:
            AIService._mark_failed(generation, exc, started)
            raise
        except Exception:
            logger.exception("AI text generation failed", extra={"generation_id": generation.pk})
            AIService._mark_failed(generation, AIError("The AI generation failed unexpectedly."), started)
            raise
        try:
            latency_ms = AIService._latency(started)
            with transaction.atomic():
                generation.status = GenerationStatus.SUCCEEDED
                generation.latency_ms = latency_ms
                generation.completed_at = timezone.now()
                generation.error_code = ""
                generation.error_detail = ""
                generation.save(
                    update_fields=["status", "latency_ms", "completed_at", "error_code", "error_detail"]
                )
                record_text_usage(generation, result, config)
        except Exception:
            logger.exception("AI text generation finalization failed", extra={"generation_id": generation.pk})
            AIService._mark_failed(generation, AIError("The AI generation could not be finalized."), started)
            raise
        return TextGenerationOutcome(generation=generation, result=result, data=parsed_data)
