from django.contrib import admin

from ai.models import (
    AIGeneratedImage,
    AIGeneration,
    AIQuotaCounter,
    AIUsageLog,
)


class AIUsageLogInline(admin.StackedInline):
    model = AIUsageLog
    extra = 0
    can_delete = False
    readonly_fields = [
        "input_tokens",
        "output_tokens",
        "image_count",
        "estimated_cost",
        "currency",
        "created_at",
    ]

    def has_add_permission(self, request, obj=None):
        return False


class AIGeneratedImageInline(admin.TabularInline):
    model = AIGeneratedImage
    extra = 0
    can_delete = False
    readonly_fields = [
        "reference_id",
        "image",
        "width",
        "height",
        "mime_type",
        "is_accepted",
        "accepted_at",
        "expires_at",
        "created_at",
    ]

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(AIGeneration)
class AIGenerationAdmin(admin.ModelAdmin):
    list_display = [
        "request_id",
        "user",
        "generation_type",
        "provider",
        "model",
        "status",
        "latency_ms",
        "created_at",
    ]
    list_filter = ["generation_type", "status", "provider", "created_at"]
    search_fields = [
        "request_id",
        "user__email",
        "user__username",
        "provider",
        "model",
    ]
    readonly_fields = [
        "request_id",
        "user",
        "post",
        "generation_type",
        "provider",
        "model",
        "status",
        "latency_ms",
        "error_code",
        "error_detail",
        "created_at",
        "completed_at",
    ]
    date_hierarchy = "created_at"
    inlines = [AIUsageLogInline, AIGeneratedImageInline]

    def has_add_permission(self, request):
        return False


@admin.register(AIUsageLog)
class AIUsageLogAdmin(admin.ModelAdmin):
    list_display = [
        "generation",
        "input_tokens",
        "output_tokens",
        "image_count",
        "estimated_cost",
        "created_at",
    ]
    readonly_fields = [
        "generation",
        "input_tokens",
        "output_tokens",
        "image_count",
        "estimated_cost",
        "currency",
        "created_at",
    ]
    date_hierarchy = "created_at"

    def has_add_permission(self, request):
        return False


@admin.register(AIGeneratedImage)
class AIGeneratedImageAdmin(admin.ModelAdmin):
    list_display = [
        "reference_id",
        "generation",
        "mime_type",
        "width",
        "height",
        "is_accepted",
        "expires_at",
        "created_at",
    ]
    list_filter = ["mime_type", "is_accepted", "created_at"]
    readonly_fields = [
        "reference_id",
        "generation",
        "image",
        "width",
        "height",
        "mime_type",
        "is_accepted",
        "accepted_at",
        "expires_at",
        "created_at",
    ]
    date_hierarchy = "created_at"

    def has_add_permission(self, request):
        return False


@admin.register(AIQuotaCounter)
class AIQuotaCounterAdmin(admin.ModelAdmin):
    list_display = [
        "user",
        "usage_date",
        "generation_type",
        "used_count",
        "updated_at",
    ]
    list_filter = ["generation_type", "usage_date"]
    search_fields = ["user__email", "user__username"]
    readonly_fields = [
        "user",
        "usage_date",
        "generation_type",
        "used_count",
        "created_at",
        "updated_at",
    ]

    def has_add_permission(self, request):
        return False
