import os
import shutil
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import IntegrityError, connection, transaction
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from ai.constants import GenerationStatus, GenerationType
from ai.exceptions import (
    AIProviderTimeout,
    AIQuotaExceeded,
)
from ai.models import (
    AIGeneratedImage,
    AIGeneration,
    AIQuotaCounter,
    AIUsageLog,
)
from ai.providers.base import TextGenerationResult
from ai.providers.text_provider import MockTextProvider
from ai.services.ai_service import AIService
from ai.services.usage_service import (
    get_quota_snapshot,
    get_usage_summary,
    record_image_usage,
    record_text_usage,
    release_quota,
    reserve_quota,
)
from api.models import Post

User = get_user_model()

AI_USAGE_SETTINGS = {
    "AI_ENABLED": True,
    "AI_TEXT_PROVIDER": "mock",
    "AI_TEXT_MODEL": "mock-text",
    "AI_IMAGE_PROVIDER": "mock",
    "AI_IMAGE_MODEL": "mock-image",
    "AI_DAILY_TEXT_LIMIT": 5,
    "AI_DAILY_IMAGE_LIMIT": 2,
    "AI_MAX_INPUT_LENGTH": 1000,
    "AI_MAX_OUTPUT_TOKENS": 128,
    "AI_REQUEST_TIMEOUT": 5,
    "AI_MAX_RETRIES": 0,
    "AI_TEXT_INPUT_COST_PER_1K": "",
    "AI_TEXT_OUTPUT_COST_PER_1K": "",
    "AI_IMAGE_COST_PER_IMAGE": "",
}


def make_user(email, username):
    return User.objects.create_user(
        username=username,
        email=email,
        password="StrongPass123!",
    )


def make_generation(user, generation_type=GenerationType.TEXT, **overrides):
    values = {
        "user": user,
        "generation_type": generation_type,
        "provider": "mock",
        "model": "mock-text",
        "status": GenerationStatus.SUCCEEDED,
    }
    values.update(overrides)
    return AIGeneration.objects.create(**values)


@override_settings(**AI_USAGE_SETTINGS)
class QuotaServiceTests(TestCase):
    def setUp(self):
        self.user = make_user("quota@example.com", "quota")

    def test_reserve_quota_increments_used(self):
        first = reserve_quota(self.user, GenerationType.TEXT)
        second = reserve_quota(self.user, GenerationType.TEXT)
        self.assertEqual(first.used, 1)
        self.assertEqual(first.remaining, 4)
        self.assertEqual(second.used, 2)
        self.assertEqual(second.remaining, 3)
        counter = AIQuotaCounter.objects.get(
            user=self.user,
            usage_date=timezone.localdate(),
            generation_type=GenerationType.TEXT,
        )
        self.assertEqual(counter.used_count, 2)

    @override_settings(AI_DAILY_TEXT_LIMIT=2)
    def test_quota_exhaustion_is_enforced(self):
        reserve_quota(self.user, GenerationType.TEXT)
        reserve_quota(self.user, GenerationType.TEXT)
        with self.assertRaises(AIQuotaExceeded) as context:
            reserve_quota(self.user, GenerationType.TEXT)
        self.assertEqual(context.exception.limit, 2)
        self.assertEqual(context.exception.used, 2)
        counter = AIQuotaCounter.objects.get(
            user=self.user,
            usage_date=timezone.localdate(),
            generation_type=GenerationType.TEXT,
        )
        self.assertEqual(counter.used_count, 2)

    @override_settings(AI_DAILY_TEXT_LIMIT=0)
    def test_zero_daily_limit_rejects_reservation(self):
        with self.assertRaises(AIQuotaExceeded):
            reserve_quota(self.user, GenerationType.TEXT)
        self.assertFalse(AIQuotaCounter.objects.exists())

    def test_release_quota_decrements_used(self):
        reserve_quota(self.user, GenerationType.TEXT)
        released = release_quota(self.user, GenerationType.TEXT)
        self.assertTrue(released)
        snapshot = get_quota_snapshot(self.user, GenerationType.TEXT)
        self.assertEqual(snapshot.used, 0)
        self.assertEqual(snapshot.remaining, 5)
        self.assertFalse(release_quota(self.user, GenerationType.TEXT))

    def test_quota_is_tracked_separately_per_generation_type(self):
        reserve_quota(self.user, GenerationType.TEXT)
        text_snapshot = get_quota_snapshot(self.user, GenerationType.TEXT)
        image_snapshot = get_quota_snapshot(self.user, GenerationType.IMAGE)
        self.assertEqual(text_snapshot.used, 1)
        self.assertEqual(image_snapshot.used, 0)
        self.assertEqual(image_snapshot.limit, 2)


@override_settings(**AI_USAGE_SETTINGS)
class UsageSummaryTests(TestCase):
    def setUp(self):
        self.user = make_user("summary@example.com", "summary")
        self.other = make_user("other-summary@example.com", "other-summary")

    @override_settings(
        AI_TEXT_INPUT_COST_PER_1K="0.01",
        AI_TEXT_OUTPUT_COST_PER_1K="0.02",
        AI_IMAGE_COST_PER_IMAGE="0.04",
    )
    def test_usage_summary_reports_tokens_images_and_cost(self):
        reserve_quota(self.user, GenerationType.TEXT)
        reserve_quota(self.user, GenerationType.IMAGE)
        text_generation = make_generation(self.user, GenerationType.TEXT)
        image_generation = make_generation(
            self.user,
            GenerationType.IMAGE,
            model="mock-image",
        )
        record_text_usage(
            text_generation,
            TextGenerationResult(
                text="hello",
                provider="mock",
                model="mock-text",
                input_tokens=1000,
                output_tokens=500,
            ),
        )
        record_image_usage(image_generation, 1)
        summary = get_usage_summary(self.user)
        self.assertTrue(summary["enabled"])
        self.assertEqual(summary["quota"]["text"]["used"], 1)
        self.assertEqual(summary["quota"]["text"]["remaining"], 4)
        self.assertEqual(summary["quota"]["image"]["used"], 1)
        self.assertEqual(summary["usage"]["text"]["generations"], 1)
        self.assertEqual(summary["usage"]["text"]["input_tokens"], 1000)
        self.assertEqual(summary["usage"]["text"]["output_tokens"], 500)
        self.assertEqual(summary["usage"]["image"]["generations"], 1)
        self.assertEqual(summary["usage"]["image"]["images"], 1)
        self.assertEqual(summary["usage"]["estimated_cost"], "0.060000")
        self.assertEqual(summary["usage"]["currency"], "USD")

    def test_usage_summary_returns_null_cost_without_pricing(self):
        generation = make_generation(self.user)
        record_text_usage(
            generation,
            TextGenerationResult(
                text="hello",
                provider="mock",
                model="mock-text",
                input_tokens=10,
                output_tokens=5,
            ),
        )
        summary = get_usage_summary(self.user)
        self.assertIsNone(summary["usage"]["estimated_cost"])
        self.assertIsNone(summary["usage"]["currency"])

    def test_usage_summary_excludes_other_users(self):
        other_generation = make_generation(self.other)
        record_text_usage(
            other_generation,
            TextGenerationResult(
                text="hello",
                provider="mock",
                model="mock-text",
                input_tokens=10,
                output_tokens=5,
            ),
        )
        summary = get_usage_summary(self.user)
        self.assertEqual(summary["usage"]["text"]["generations"], 0)
        self.assertEqual(summary["usage"]["text"]["input_tokens"], 0)

    @override_settings(AI_ENABLED=False)
    def test_usage_summary_reports_disabled_state(self):
        summary = get_usage_summary(self.user)
        self.assertFalse(summary["enabled"])
        self.assertEqual(summary["quota"]["text"]["limit"], 0)
        self.assertEqual(summary["quota"]["text"]["remaining"], 0)


@override_settings(**AI_USAGE_SETTINGS)
class AIServiceTests(TestCase):
    def setUp(self):
        self.user = make_user("service@example.com", "service")
        self.media_root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media_root, True)
        self.media_override = override_settings(MEDIA_ROOT=self.media_root)
        self.media_override.enable()
        self.addCleanup(self.media_override.disable)

    def test_generate_text_success_records_usage(self):
        outcome = AIService.generate_text(self.user, "Write a short greeting.")
        generation = AIGeneration.objects.get(pk=outcome.generation.pk)
        self.assertEqual(generation.status, GenerationStatus.SUCCEEDED)
        self.assertIsNotNone(generation.latency_ms)
        self.assertIsNotNone(generation.completed_at)
        self.assertEqual(generation.error_code, "")
        usage = AIUsageLog.objects.get(generation=generation)
        self.assertGreater(usage.input_tokens, 0)
        self.assertGreater(usage.output_tokens, 0)
        self.assertEqual(usage.image_count, 0)
        counter = AIQuotaCounter.objects.get(
            user=self.user,
            usage_date=timezone.localdate(),
            generation_type=GenerationType.TEXT,
        )
        self.assertEqual(counter.used_count, 1)

    def test_generate_text_passes_post_context_to_provider(self):
        class RecordingTextProvider(MockTextProvider):
            def __init__(self):
                super().__init__()
                self.last_request = None

            def generate(self, request):
                self.last_request = request
                return super().generate(request)

        provider = RecordingTextProvider()
        post = Post.objects.create(
            user=self.user,
            title="Context title",
            description="Context body",
        )
        with patch(
            "ai.services.ai_service.get_text_provider",
            return_value=provider,
        ):
            outcome = AIService.generate_text(
                self.user,
                "Summarize this.",
                post=post,
            )
        self.assertEqual(outcome.generation.post_id, post.id)
        self.assertIn("<untrusted_post_context", provider.last_request.context_block)
        self.assertIn("Context title", provider.last_request.context_block)
        self.assertIn("Context body", provider.last_request.context_block)

    def test_provider_failure_marks_generation_failed(self):
        provider = MockTextProvider(fail_mode="timeout", fail_times=None)
        with patch(
            "ai.services.ai_service.get_text_provider",
            return_value=provider,
        ):
            with self.assertRaises(AIProviderTimeout):
                AIService.generate_text(self.user, "Hello")
        generation = AIGeneration.objects.get(user=self.user)
        self.assertEqual(generation.status, GenerationStatus.FAILED)
        self.assertEqual(generation.error_code, "provider_timeout")
        self.assertIsNotNone(generation.latency_ms)
        self.assertIsNotNone(generation.completed_at)
        self.assertFalse(AIUsageLog.objects.filter(generation=generation).exists())
        counter = AIQuotaCounter.objects.get(
            user=self.user,
            usage_date=timezone.localdate(),
            generation_type=GenerationType.TEXT,
        )
        self.assertEqual(counter.used_count, 1)

    @override_settings(AI_DAILY_TEXT_LIMIT=0)
    def test_generate_text_respects_quota(self):
        with self.assertRaises(AIQuotaExceeded):
            AIService.generate_text(self.user, "Hello")
        self.assertFalse(AIGeneration.objects.exists())

    def test_generation_creation_failure_releases_quota(self):
        with patch(
            "ai.services.ai_service.AIGeneration.objects.create",
            side_effect=RuntimeError("database failure"),
        ):
            with self.assertRaises(RuntimeError):
                AIService.generate_text(self.user, "Hello")
        counter = AIQuotaCounter.objects.get(
            user=self.user,
            usage_date=timezone.localdate(),
            generation_type=GenerationType.TEXT,
        )
        self.assertEqual(counter.used_count, 0)

    def test_generate_image_success_stores_secure_reference(self):
        outcome = AIService.generate_image(self.user, "A simple dot.")
        generation = AIGeneration.objects.get(pk=outcome.generation.pk)
        self.assertEqual(generation.status, GenerationStatus.SUCCEEDED)
        self.assertEqual(generation.generation_type, GenerationType.IMAGE)
        self.assertEqual(len(outcome.images), 1)
        image = outcome.images[0]
        self.assertEqual(image.width, 1)
        self.assertEqual(image.height, 1)
        self.assertEqual(image.mime_type, "image/png")
        self.assertIsNotNone(image.reference_id)
        self.assertIsNotNone(image.expires_at)
        self.assertFalse(image.is_accepted)
        self.assertTrue(os.path.exists(image.image.path))
        usage = AIUsageLog.objects.get(generation=generation)
        self.assertEqual(usage.image_count, 1)
        counter = AIQuotaCounter.objects.get(
            user=self.user,
            usage_date=timezone.localdate(),
            generation_type=GenerationType.IMAGE,
        )
        self.assertEqual(counter.used_count, 1)


@override_settings(**{**AI_USAGE_SETTINGS, "AI_DAILY_TEXT_LIMIT": 5})
class ConcurrentQuotaTests(TransactionTestCase):
    def test_concurrent_reservations_do_not_exceed_limit(self):
        user = make_user("concurrent@example.com", "concurrent")
        user_id = user.pk
        worker_count = 10
        barrier = threading.Barrier(worker_count)

        def worker():
            barrier.wait()
            try:
                local_user = User.objects.get(pk=user_id)
                reserve_quota(local_user, GenerationType.TEXT)
                return "reserved"
            except AIQuotaExceeded:
                return "quota"
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=worker_count) as executor:
            futures = [executor.submit(worker) for _ in range(worker_count)]
            results = [future.result() for future in futures]

        self.assertEqual(results.count("reserved"), 5)
        self.assertEqual(results.count("quota"), 5)
        counter = AIQuotaCounter.objects.get(
            user_id=user_id,
            usage_date=timezone.localdate(),
            generation_type=GenerationType.TEXT,
        )
        self.assertEqual(counter.used_count, 5)


class DatabaseIntegrityTests(TestCase):
    def setUp(self):
        self.user = make_user("integrity@example.com", "integrity")

    def test_request_id_is_unique(self):
        generation = make_generation(self.user)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                make_generation(self.user, request_id=generation.request_id)

    def test_usage_log_is_one_to_one(self):
        generation = make_generation(self.user)
        AIUsageLog.objects.create(generation=generation)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                AIUsageLog.objects.create(generation=generation)

    def test_quota_counter_is_unique_per_user_day_and_type(self):
        usage_date = timezone.localdate()
        AIQuotaCounter.objects.create(
            user=self.user,
            usage_date=usage_date,
            generation_type=GenerationType.TEXT,
            used_count=1,
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                AIQuotaCounter.objects.create(
                    user=self.user,
                    usage_date=usage_date,
                    generation_type=GenerationType.TEXT,
                    used_count=1,
                )

    def test_deleting_generation_cascades_usage_and_images(self):
        generation = make_generation(self.user)
        AIUsageLog.objects.create(generation=generation, input_tokens=1)
        AIGeneratedImage.objects.create(
            generation=generation,
            image="ai/generated/test.png",
            mime_type="image/png",
        )
        generation.delete()
        self.assertFalse(AIUsageLog.objects.exists())
        self.assertFalse(AIGeneratedImage.objects.exists())

    def test_generation_defaults_to_queued(self):
        generation = make_generation(
            self.user,
            status=GenerationStatus.QUEUED,
        )
        self.assertEqual(generation.status, GenerationStatus.QUEUED)
        self.assertIsNone(generation.completed_at)
        self.assertIsNotNone(generation.created_at)

    def test_generated_image_acceptance_metadata(self):
        generation = make_generation(self.user, GenerationType.IMAGE)
        image = AIGeneratedImage.objects.create(
            generation=generation,
            image="ai/generated/test.png",
            width=1,
            height=1,
            mime_type="image/png",
        )
        image.mark_accepted()
        image.refresh_from_db()
        self.assertTrue(image.is_accepted)
        self.assertIsNotNone(image.accepted_at)
