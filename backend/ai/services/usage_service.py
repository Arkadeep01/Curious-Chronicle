import time
from dataclasses import dataclass
from decimal import Decimal

from django.db import OperationalError
from django.db.models import F, Sum
from django.utils import timezone

from ai.config import get_config
from ai.constants import GenerationType
from ai.exceptions import AIQuotaExceeded
from ai.models import AIQuotaCounter, AIUsageLog


@dataclass(frozen=True)
class QuotaReservation:
    generation_type: str
    usage_date: object
    limit: int
    used: int
    remaining: int

    def as_dict(self):
        return {
            "limit": self.limit,
            "used": self.used,
            "remaining": self.remaining,
        }


def _run_with_lock_retry(operation, attempts=15):
    for attempt in range(attempts):
        try:
            return operation()
        except OperationalError as exc:
            if "locked" not in str(exc).lower() or attempt == attempts - 1:
                raise
            time.sleep(min(0.02 * (attempt + 1), 0.2))


def reserve_quota(user, generation_type):
    config = get_config()
    limit = config.daily_limit(generation_type)
    usage_date = timezone.localdate()
    if limit <= 0:
        raise AIQuotaExceeded(
            generation_type=str(generation_type),
            limit=limit,
            used=0,
            reset_date=usage_date,
        )

    counter, _ = _run_with_lock_retry(
        lambda: AIQuotaCounter.objects.get_or_create(
            user=user,
            usage_date=usage_date,
            generation_type=generation_type,
            defaults={"used_count": 0},
        )
    )

    def increment():
        return AIQuotaCounter.objects.filter(
            pk=counter.pk,
            used_count__lt=limit,
        ).update(
            used_count=F("used_count") + 1,
            updated_at=timezone.now(),
        )

    updated = _run_with_lock_retry(increment)
    if updated != 1:
        used = AIQuotaCounter.objects.values_list(
            "used_count",
            flat=True,
        ).get(pk=counter.pk)
        raise AIQuotaExceeded(
            generation_type=str(generation_type),
            limit=limit,
            used=used,
            reset_date=usage_date,
        )
    used = _run_with_lock_retry(
        lambda: AIQuotaCounter.objects.values_list(
            "used_count",
            flat=True,
        ).get(pk=counter.pk)
    )
    return QuotaReservation(
        generation_type=str(generation_type),
        usage_date=usage_date,
        limit=limit,
        used=used,
        remaining=max(0, limit - used),
    )


def release_quota(user, generation_type):
    usage_date = timezone.localdate()

    def decrement():
        updated = AIQuotaCounter.objects.filter(
            user=user,
            usage_date=usage_date,
            generation_type=generation_type,
            used_count__gt=0,
        ).update(
            used_count=F("used_count") - 1,
            updated_at=timezone.now(),
        )
        return updated == 1

    return _run_with_lock_retry(decrement)


def get_quota_snapshot(user, generation_type):
    config = get_config()
    usage_date = timezone.localdate()
    limit = config.daily_limit(generation_type)
    used = (
        AIQuotaCounter.objects.filter(
            user=user,
            usage_date=usage_date,
            generation_type=generation_type,
        )
        .values_list("used_count", flat=True)
        .first()
        or 0
    )
    return QuotaReservation(
        generation_type=str(generation_type),
        usage_date=usage_date,
        limit=limit,
        used=used,
        remaining=max(0, limit - used),
    )


def record_text_usage(generation, result, config=None):
    config = config or get_config()
    estimated_cost = config.text_cost(result.input_tokens, result.output_tokens)
    usage, _ = AIUsageLog.objects.update_or_create(
        generation=generation,
        defaults={
            "input_tokens": result.input_tokens,
            "output_tokens": result.output_tokens,
            "image_count": 0,
            "estimated_cost": estimated_cost,
            "currency": "USD",
        },
    )
    return usage


def record_image_usage(generation, image_count, config=None):
    config = config or get_config()
    estimated_cost = config.image_cost(image_count)
    usage, _ = AIUsageLog.objects.update_or_create(
        generation=generation,
        defaults={
            "input_tokens": None,
            "output_tokens": None,
            "image_count": image_count,
            "estimated_cost": estimated_cost,
            "currency": "USD",
        },
    )
    return usage


def get_usage_summary(user):
    config = get_config()
    usage_date = timezone.localdate()
    text_snapshot = get_quota_snapshot(user, GenerationType.TEXT)
    image_snapshot = get_quota_snapshot(user, GenerationType.IMAGE)
    logs = AIUsageLog.objects.filter(
        generation__user=user,
        generation__created_at__date=usage_date,
    )
    text_logs = logs.filter(generation__generation_type=GenerationType.TEXT)
    image_logs = logs.filter(generation__generation_type=GenerationType.IMAGE)
    text_totals = text_logs.aggregate(
        input_tokens=Sum("input_tokens"),
        output_tokens=Sum("output_tokens"),
    )
    image_totals = image_logs.aggregate(image_count=Sum("image_count"))
    estimated_cost = None
    currency = None
    if config.cost_tracking_enabled():
        total = logs.aggregate(total=Sum("estimated_cost"))["total"] or Decimal("0")
        estimated_cost = str(total.quantize(Decimal("0.000001")))
        currency = "USD"
    return {
        "enabled": config.enabled,
        "date": usage_date.isoformat(),
        "quota": {
            GenerationType.TEXT.value: text_snapshot.as_dict(),
            GenerationType.IMAGE.value: image_snapshot.as_dict(),
        },
        "usage": {
            "text": {
                "generations": text_logs.count(),
                "input_tokens": text_totals["input_tokens"] or 0,
                "output_tokens": text_totals["output_tokens"] or 0,
            },
            "image": {
                "generations": image_logs.count(),
                "images": image_totals["image_count"] or 0,
            },
            "estimated_cost": estimated_cost,
            "currency": currency,
        },
    }
