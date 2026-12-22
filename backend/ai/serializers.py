import re

from rest_framework import serializers

from ai.models import AIGeneratedImage, AIGeneration, AIUsageLog


class AIGenerationSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIGeneration
        fields = [
            "id",
            "request_id",
            "generation_type",
            "provider",
            "model",
            "status",
            "latency_ms",
            "error_code",
            "created_at",
            "completed_at",
        ]
        read_only_fields = fields


class AIUsageLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIUsageLog
        fields = [
            "input_tokens",
            "output_tokens",
            "image_count",
            "estimated_cost",
            "currency",
            "created_at",
        ]
        read_only_fields = fields


class AIGeneratedImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIGeneratedImage
        fields = [
            "reference_id",
            "width",
            "height",
            "mime_type",
            "is_accepted",
            "accepted_at",
            "expires_at",
            "created_at",
        ]
        read_only_fields = fields


class ProviderStatusSerializer(serializers.Serializer):
    available = serializers.BooleanField()
    provider = serializers.CharField(allow_null=True)
    model = serializers.CharField(allow_null=True)
    reason = serializers.CharField(allow_null=True)


class CapabilitiesSerializer(serializers.Serializer):
    enabled = serializers.BooleanField()
    features = serializers.DictField(child=serializers.BooleanField(), required=False)
    generation_types = serializers.ListField(child=serializers.CharField())
    providers = serializers.DictField(child=ProviderStatusSerializer())
    limits = serializers.DictField(child=serializers.IntegerField())


class QuotaSerializer(serializers.Serializer):
    limit = serializers.IntegerField()
    used = serializers.IntegerField()
    remaining = serializers.IntegerField()


class TextUsageSerializer(serializers.Serializer):
    generations = serializers.IntegerField()
    input_tokens = serializers.IntegerField()
    output_tokens = serializers.IntegerField()


class ImageUsageSerializer(serializers.Serializer):
    generations = serializers.IntegerField()
    images = serializers.IntegerField()


class UsageTotalsSerializer(serializers.Serializer):
    text = TextUsageSerializer()
    image = ImageUsageSerializer()
    estimated_cost = serializers.CharField(allow_null=True)
    currency = serializers.CharField(allow_null=True)


class UsageSerializer(serializers.Serializer):
    enabled = serializers.BooleanField()
    date = serializers.CharField()
    quota = serializers.DictField(child=QuotaSerializer())
    usage = UsageTotalsSerializer()


class KeywordsField(serializers.Field):
    default_error_messages = {
        "invalid": "Keywords must be a comma-separated string or a list of strings."
    }

    def to_internal_value(self, data):
        if data is None:
            return []
        if isinstance(data, str):
            return [part.strip() for part in re.split(r"[,;\n]+", data) if part.strip()]
        if isinstance(data, (list, tuple)):
            if not all(isinstance(item, str) for item in data):
                self.fail("invalid")
            return list(data)
        self.fail("invalid")

    def to_representation(self, value):
        return value


class TitleGenerationRequestSerializer(serializers.Serializer):
    topic = serializers.CharField(trim_whitespace=True, allow_blank=False)
    existing_title = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        trim_whitespace=True,
    )
    content = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        trim_whitespace=False,
    )
    category = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        trim_whitespace=True,
    )
    keywords = KeywordsField(required=False, default=list)
    target_audience = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        trim_whitespace=True,
    )
    language = serializers.CharField(
        required=False,
        allow_blank=True,
        default="en",
        trim_whitespace=True,
    )
    tone = serializers.CharField(
        required=False,
        allow_blank=True,
        default="professional",
        trim_whitespace=True,
    )
    number_of_suggestions = serializers.IntegerField(required=False, default=5)


class TitleSuggestionSerializer(serializers.Serializer):
    title = serializers.CharField()
    tone = serializers.CharField()
    character_count = serializers.IntegerField()


class TitleGenerationResponseSerializer(serializers.Serializer):
    generation_id = serializers.CharField()
    suggestions = TitleSuggestionSerializer(many=True)
    provider = serializers.CharField()
    model = serializers.CharField()
    status = serializers.CharField()
    remaining_quota = serializers.IntegerField()
    quota = QuotaSerializer()
    language = serializers.CharField()
    tone = serializers.CharField()
    number_of_suggestions = serializers.IntegerField()


class WritingRequestSerializer(serializers.Serializer):
    action = serializers.CharField(required=False, allow_blank=True, default="")
    mode = serializers.CharField(required=False, allow_blank=True, default="paragraph")
    tone = serializers.CharField(required=False, allow_blank=True, default="professional")
    language = serializers.CharField(required=False, allow_blank=True, default="en")
    output_length = serializers.CharField(required=False, allow_blank=True, default="medium")
    instruction = serializers.CharField(required=False, allow_blank=True, default="", trim_whitespace=False)
    prompt = serializers.CharField(required=False, allow_blank=True, default="", trim_whitespace=False)
    title = serializers.CharField(required=False, allow_blank=True, default="")
    category = serializers.CharField(required=False, allow_blank=True, default="")
    selected_text = serializers.CharField(required=False, allow_blank=True, default="", trim_whitespace=False)
    before_text = serializers.CharField(required=False, allow_blank=True, default="", trim_whitespace=False)
    after_text = serializers.CharField(required=False, allow_blank=True, default="", trim_whitespace=False)
    context_before = serializers.CharField(required=False, allow_blank=True, default="", trim_whitespace=False)
    context_after = serializers.CharField(required=False, allow_blank=True, default="", trim_whitespace=False)
    post_id = serializers.IntegerField(required=False, allow_null=True)


class WritingResponseSerializer(serializers.Serializer):
    generation_id = serializers.CharField()
    action = serializers.CharField()
    mode = serializers.CharField(allow_blank=True)
    tone = serializers.CharField()
    language = serializers.CharField()
    language_code = serializers.CharField()
    output = serializers.CharField()
    word_count = serializers.IntegerField()
    provider = serializers.CharField()
    model = serializers.CharField()
    status = serializers.CharField()
    remaining_quota = serializers.IntegerField()
    quota = QuotaSerializer()

class ImageGenerationRequestSerializer(serializers.Serializer):
    prompt = serializers.CharField(required=False, allow_blank=True, default='', trim_whitespace=False)
    title = serializers.CharField(required=False, allow_blank=True, default='')
    blog_title = serializers.CharField(required=False, allow_blank=True, default='')
    category = serializers.CharField(required=False, allow_blank=True, default='')
    blog_category = serializers.CharField(required=False, allow_blank=True, default='')
    summary = serializers.CharField(required=False, allow_blank=True, default='', trim_whitespace=False)
    content_summary = serializers.CharField(required=False, allow_blank=True, default='', trim_whitespace=False)
    content = serializers.CharField(required=False, allow_blank=True, default='', trim_whitespace=False)
    style = serializers.CharField(required=False, allow_blank=True, default='editorial')
    image_style = serializers.CharField(required=False, allow_blank=True, default='')
    aspect_ratio = serializers.CharField(required=False, allow_blank=True, default='16:9')
    image_count = serializers.IntegerField(required=False, default=1)
    number_of_images = serializers.IntegerField(required=False)
    post_id = serializers.IntegerField(required=False, allow_null=True)
    idempotency_key = serializers.CharField(required=False, allow_blank=True, default='', max_length=128)


class GeneratedImageSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    reference_id = serializers.CharField()
    url = serializers.CharField()
    width = serializers.IntegerField(allow_null=True)
    height = serializers.IntegerField(allow_null=True)
    mime_type = serializers.CharField()
    is_accepted = serializers.BooleanField()
    style = serializers.CharField(allow_blank=True)
    aspect_ratio = serializers.CharField(allow_blank=True)
    created_at = serializers.CharField(allow_null=True)


class ImageJobSerializer(serializers.Serializer):
    job_id = serializers.CharField()
    id = serializers.IntegerField()
    status = serializers.CharField()
    prompt = serializers.CharField()
    style = serializers.CharField(allow_blank=True)
    aspect_ratio = serializers.CharField(allow_blank=True)
    image_count = serializers.IntegerField()
    images = GeneratedImageSerializer(many=True)
    error = serializers.CharField(allow_blank=True)
    created_at = serializers.CharField(allow_null=True)
    completed_at = serializers.CharField(allow_null=True)
    remaining_quota = serializers.IntegerField(required=False)
    quota = QuotaSerializer(required=False)
