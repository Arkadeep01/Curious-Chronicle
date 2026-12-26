import os
import uuid

from django.utils import timezone


def ai_image_upload_to(instance, filename):
    """Legacy helper kept for historical migrations (0001_initial)."""
    extension = os.path.splitext(filename)[1].lower()
    if extension not in {".png", ".jpg", ".jpeg", ".webp"}:
        extension = ".png"
    return f"ai/generated/{timezone.now():%Y/%m/%d}/{uuid.uuid4().hex}{extension}"

from django.conf import settings
from django.db import models

from ai.constants import GenerationStatus, GenerationType


class AIGeneration(models.Model):
    request_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="ai_generations",
    )
    post = models.ForeignKey(
        "api.Post",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ai_generations",
    )
    generation_type = models.CharField(max_length=16, choices=GenerationType.choices)
    provider = models.CharField(max_length=64, blank=True)
    model = models.CharField(max_length=128, blank=True)
    status = models.CharField(
        max_length=16,
        choices=GenerationStatus.choices,
        default=GenerationStatus.QUEUED,
    )
    latency_ms = models.PositiveIntegerField(null=True, blank=True)
    error_code = models.CharField(max_length=64, blank=True)
    error_detail = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "created_at"]),
            models.Index(fields=["status", "created_at"]),
        ]

    def __str__(self):
        return f"{self.generation_type} {self.request_id}"


class AIUsageLog(models.Model):
    generation = models.OneToOneField(
        AIGeneration,
        on_delete=models.CASCADE,
        related_name="usage",
    )
    input_tokens = models.PositiveIntegerField(null=True, blank=True)
    output_tokens = models.PositiveIntegerField(null=True, blank=True)
    image_count = models.PositiveIntegerField(default=0)
    estimated_cost = models.DecimalField(
        max_digits=12,
        decimal_places=6,
        null=True,
        blank=True,
    )
    currency = models.CharField(max_length=3, default="USD")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Usage for {self.generation.request_id}"


class AIQuotaCounter(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="ai_quota_counters",
    )
    usage_date = models.DateField()
    generation_type = models.CharField(max_length=16, choices=GenerationType.choices)
    used_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "usage_date", "generation_type"],
                name="ai_quota_counter_unique_per_user_day_type",
            ),
        ]
        indexes = [
            models.Index(fields=["user", "usage_date"]),
        ]

    def __str__(self):
        return f"{self.user_id} {self.usage_date} {self.generation_type}: {self.used_count}"
