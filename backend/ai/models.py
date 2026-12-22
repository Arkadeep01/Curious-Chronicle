import os
import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

from ai.constants import GenerationStatus, GenerationType


def ai_image_upload_to(instance, filename):
    extension = os.path.splitext(filename)[1].lower()
    if extension not in {".png", ".jpg", ".jpeg", ".webp"}:
        extension = ".png"
    return f"ai/generated/{timezone.now():%Y/%m/%d}/{uuid.uuid4().hex}{extension}"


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


class AIImageJob(models.Model):
    request_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    idempotency_key = models.CharField(max_length=128, blank=True, db_index=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='ai_image_jobs')
    post = models.ForeignKey('api.Post', on_delete=models.SET_NULL, null=True, blank=True, related_name='ai_image_jobs')
    generation = models.OneToOneField('AIGeneration', on_delete=models.CASCADE, null=True, blank=True, related_name='image_job')
    prompt = models.TextField()
    style = models.CharField(max_length=40, blank=True)
    aspect_ratio = models.CharField(max_length=20, blank=True)
    image_count = models.PositiveSmallIntegerField(default=1)
    status = models.CharField(max_length=16, choices=GenerationStatus.choices, default=GenerationStatus.QUEUED)
    attempts = models.PositiveSmallIntegerField(default=0)
    max_attempts = models.PositiveSmallIntegerField(default=2)
    last_error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'created_at']),
            models.Index(fields=['status', 'created_at']),
        ]

    def __str__(self):
        return f"image-job {self.request_id}"


class AIGeneratedImage(models.Model):
    reference_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    generation = models.ForeignKey(
        AIGeneration,
        on_delete=models.CASCADE,
        related_name="images",
    )
    job = models.ForeignKey(
        'AIImageJob',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='images',
    )
    image = models.FileField(upload_to=ai_image_upload_to)
    width = models.PositiveIntegerField(null=True, blank=True)
    height = models.PositiveIntegerField(null=True, blank=True)
    mime_type = models.CharField(max_length=100)
    prompt = models.TextField(blank=True)
    style = models.CharField(max_length=40, blank=True)
    aspect_ratio = models.CharField(max_length=20, blank=True)
    is_accepted = models.BooleanField(default=False)
    accepted_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["expires_at"]),
        ]

    def mark_accepted(self, accepted=True):
        self.is_accepted = accepted
        self.accepted_at = timezone.now() if accepted else None
        self.save(update_fields=["is_accepted", "accepted_at"])

    def __str__(self):
        return str(self.reference_id)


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
