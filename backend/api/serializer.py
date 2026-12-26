import secrets

from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from api import models as api_models
from api.fields import AbsoluteImageField
from api.utils.links import normalize_social_url
from api.utils.sanitize import sanitize_html, sanitize_plain_text
from api.utils.uploads import validate_image_upload

MAX_POST_DESCRIPTION_LENGTH = 100_000
MAX_COMMENT_LENGTH = 2_000
MAX_FEEDBACK_LENGTH = 5_000


class MyTokenObtainPairSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["username"] = user.username
        token["full_name"] = user.full_name or ""
        return token


class RegisterSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(max_length=255, trim_whitespace=True)
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(
        write_only=True,
        required=True,
        max_length=128,
        validators=[validate_password],
    )
    password2 = serializers.CharField(write_only=True, required=True, max_length=128)

    class Meta:
        model = api_models.User
        fields = ("full_name", "email", "password", "password2")

    def to_internal_value(self, data):
        if hasattr(data, "get") and hasattr(data, "copy"):
            mutable = data.copy()
            email = mutable.get("email")
            if isinstance(email, str):
                mutable["email"] = email.strip().lower()
            data = mutable
        return super().to_internal_value(data)

    def validate_full_name(self, value):
        value = " ".join(value.split())
        if not value:
            raise serializers.ValidationError("Full name is required.")
        return value

    def validate_email(self, value):
        value = value.strip().lower()
        if api_models.User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value

    def validate(self, attrs):
        if attrs["password"] != attrs["password2"]:
            raise serializers.ValidationError({"password": "Password fields didn't match."})
        return attrs

    def create(self, validated_data):
        email = validated_data["email"]
        full_name = validated_data["full_name"]

        # RefreshToken.for_user() and login both require a unique username.
        base_username = email.split("@")[0][:200] or "user"
        username = base_username
        while api_models.User.objects.filter(username__iexact=username).exists():
            username = f"{base_username[:200]}-{secrets.token_hex(3)}"

        user = api_models.User(full_name=full_name, email=email, username=username)
        user.set_password(validated_data["password"])
        user.save()
        return user


class PublicUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = api_models.User
        fields = ("id", "username", "full_name")
        read_only_fields = fields


class PrivateUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = api_models.User
        fields = ("id", "username", "email", "full_name", "date_joined")
        read_only_fields = fields


class PublicProfileSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)
    user = PublicUserSerializer(read_only=True)
    post_count = serializers.SerializerMethodField()
    image = AbsoluteImageField(read_only=True)

    class Meta:
        model = api_models.Profile
        fields = (
            "id",
            "username",
            "user",
            "image",
            "full_name",
            "bio",
            "about",
            "author",
            "country",
            "facebook",
            "twitter",
            "date",
            "post_count",
        )
        read_only_fields = fields

    def get_post_count(self, profile):
        annotated = getattr(profile, "active_post_count", None)
        if annotated is not None:
            return annotated
        by_user = self.context.get("profile_post_counts_by_user", {})
        if profile.user_id in by_user:
            return by_user[profile.user_id]
        return api_models.Post.objects.filter(user_id=profile.user_id, status="Active").count()


class ProfileSerializer(serializers.ModelSerializer):
    """Private profile representation for the authenticated owner."""

    username = serializers.CharField(source="user.username", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    user = PrivateUserSerializer(read_only=True)
    post_count = serializers.SerializerMethodField()
    image = AbsoluteImageField(
        required=False,
        allow_null=True,
        validators=[validate_image_upload],
    )
    full_name = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, max_length=255
    )
    bio = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, max_length=2_000
    )
    about = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, max_length=5_000
    )
    country = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, max_length=100
    )
    facebook = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, max_length=255
    )
    twitter = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, max_length=255
    )

    class Meta:
        model = api_models.Profile
        fields = (
            "id",
            "username",
            "email",
            "user",
            "image",
            "full_name",
            "bio",
            "about",
            "author",
            "country",
            "facebook",
            "twitter",
            "date",
            "post_count",
        )
        read_only_fields = (
            "id",
            "username",
            "email",
            "user",
            "author",
            "date",
            "post_count",
        )

    def get_post_count(self, profile):
        annotated = getattr(profile, "active_post_count", None)
        if annotated is not None:
            return annotated
        by_user = self.context.get("profile_post_counts_by_user", {})
        if profile.user_id in by_user:
            return by_user[profile.user_id]
        return api_models.Post.objects.filter(user_id=profile.user_id, status="Active").count()

    def validate_facebook(self, value):
        try:
            return normalize_social_url(value)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc)) from exc

    def validate_twitter(self, value):
        try:
            return normalize_social_url(value)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc)) from exc


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)


class PasswordChangeSerializer(serializers.Serializer):
    uid = serializers.CharField(max_length=256, trim_whitespace=True)
    token = serializers.CharField(max_length=256, trim_whitespace=True)
    password = serializers.CharField(write_only=True, max_length=128)


class CategorySerializer(serializers.ModelSerializer):
    post_count = serializers.SerializerMethodField()
    image = AbsoluteImageField(read_only=True)

    def get_post_count(self, category):
        annotated = getattr(category, "active_post_count", None)
        if annotated is not None:
            return annotated
        annotated = self.context.get("category_post_counts", {}).get(category.id)
        if annotated is not None:
            return annotated
        return category.posts.filter(status="Active").count()

    class Meta:
        model = api_models.Category
        fields = ("id", "title", "image", "slug", "post_count")
        read_only_fields = fields


class CommentSerializer(serializers.ModelSerializer):
    class Meta:
        model = api_models.Comment
        fields = ("id", "name", "comment", "reply", "date")
        read_only_fields = fields


class PostSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = api_models.Post
        fields = ("id", "title", "slug")
        read_only_fields = fields


class DashboardCommentSerializer(serializers.ModelSerializer):
    post = PostSummarySerializer(read_only=True)

    class Meta:
        model = api_models.Comment
        fields = ("id", "post", "name", "comment", "reply", "date")
        read_only_fields = fields


class PostSerializer(serializers.ModelSerializer):
    comments = CommentSerializer(source="comment_set", many=True, read_only=True)
    Likes = serializers.PrimaryKeyRelatedField(many=True, read_only=True)
    user_has_liked = serializers.SerializerMethodField()
    user_has_bookmarked = serializers.SerializerMethodField()
    profile = PublicProfileSerializer(read_only=True)
    category = CategorySerializer(read_only=True)
    user = PublicUserSerializer(read_only=True)
    image = AbsoluteImageField(read_only=True)

    class Meta:
        model = api_models.Post
        fields = (
            "id",
            "title",
            "description",
            "image",
            "status",
            "tags",
            "views",
            "slug",
            "date",
            "Likes",
            "user_has_liked",
            "user_has_bookmarked",
            "profile",
            "category",
            "user",
            "comments",
        )
        read_only_fields = fields

    def get_user_has_liked(self, obj):
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if not user or not user.is_authenticated:
            return False
        liked_ids = self.context.get("liked_post_ids")
        if liked_ids is not None:
            return obj.id in liked_ids
        prefetched = getattr(obj, "_prefetched_objects_cache", {})
        if "Likes" in prefetched:
            return any(u.pk == user.pk for u in obj.Likes.all())
        return obj.Likes.filter(pk=user.pk).exists()

    def get_user_has_bookmarked(self, obj):
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if not user or not user.is_authenticated:
            return False
        bookmarked_ids = self.context.get("bookmarked_post_ids")
        if bookmarked_ids is not None:
            return obj.id in bookmarked_ids
        return api_models.Bookmark.objects.filter(post=obj, user=user).exists()


class PostListSerializer(PostSerializer):
    """Lighter serializer for list endpoints (no comments/description body)."""

    class Meta(PostSerializer.Meta):
        fields = (
            "id",
            "title",
            "image",
            "status",
            "tags",
            "views",
            "slug",
            "date",
            "Likes",
            "user_has_liked",
            "user_has_bookmarked",
            "profile",
            "category",
            "user",
        )
        read_only_fields = fields


class PostWriteSerializer(serializers.ModelSerializer):
    title = serializers.CharField(max_length=255, trim_whitespace=True)
    description = serializers.CharField(
        max_length=MAX_POST_DESCRIPTION_LENGTH, trim_whitespace=False
    )
    tags = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, max_length=255
    )
    post_status = serializers.ChoiceField(
        choices=[value for value, _ in api_models.Post.STATUS],
        source="status",
        required=False,
    )
    category = serializers.PrimaryKeyRelatedField(
        queryset=api_models.Category.objects.all()
    )
    image = serializers.ImageField(
        required=False,
        allow_null=True,
        validators=[validate_image_upload],
    )

    class Meta:
        model = api_models.Post
        fields = ("title", "description", "image", "category", "tags", "post_status")

    def validate_title(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Title is required.")
        return value

    def validate_description(self, value):
        cleaned = sanitize_html(value)
        if not cleaned.strip():
            raise serializers.ValidationError("Description is required.")
        if len(cleaned) > MAX_POST_DESCRIPTION_LENGTH:
            raise serializers.ValidationError("Description is too long.")
        return cleaned

    def validate_tags(self, value):
        if value is None:
            return ""
        value = value.strip()
        if len(value) > 255:
            raise serializers.ValidationError("Tags must be 255 characters or fewer.")
        return value

    def create(self, validated_data):
        user = self.context["request"].user
        profile, _ = api_models.Profile.objects.get_or_create(user=user)
        validated_data.setdefault("status", "Active")
        return api_models.Post.objects.create(user=user, profile=profile, **validated_data)

    def update(self, instance, validated_data):
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save()
        return instance


class BookmarkSerializer(serializers.ModelSerializer):
    post = PostSummarySerializer(read_only=True)

    class Meta:
        model = api_models.Bookmark
        fields = ("id", "post", "date")
        read_only_fields = fields


class NotificationSerializer(serializers.ModelSerializer):
    post = PostSummarySerializer(read_only=True)

    class Meta:
        model = api_models.Notification
        fields = ("id", "type", "post", "seen", "date")
        read_only_fields = fields


class AuthorStats(serializers.Serializer):
    views = serializers.IntegerField(default=0)
    posts = serializers.IntegerField(default=0)
    likes = serializers.IntegerField(default=0)
    bookmarks = serializers.IntegerField(default=0)


class FeedbackSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(max_length=254)
    message = serializers.CharField(max_length=MAX_FEEDBACK_LENGTH, trim_whitespace=True)

    class Meta:
        model = api_models.Feedback
        fields = ("id", "email", "message", "date")
        read_only_fields = ("id", "date")

    def validate_email(self, value):
        return value.strip().lower()

    def validate_message(self, value):
        cleaned = sanitize_plain_text(value).strip()
        if not cleaned:
            raise serializers.ValidationError("Message is required.")
        return cleaned


class PostIDSerializer(serializers.Serializer):
    post_id = serializers.IntegerField(min_value=1)


class CommentCreateSerializer(PostIDSerializer):
    comment = serializers.CharField(max_length=MAX_COMMENT_LENGTH, trim_whitespace=True)

    def validate_comment(self, value):
        cleaned = sanitize_plain_text(value).strip()
        if not cleaned:
            raise serializers.ValidationError("Comment is required.")
        return cleaned


class NotificationSeenSerializer(serializers.Serializer):
    noti_id = serializers.IntegerField(min_value=1)


class ReplyCommentSerializer(serializers.Serializer):
    comment_id = serializers.IntegerField(min_value=1)
    reply = serializers.CharField(max_length=MAX_COMMENT_LENGTH, trim_whitespace=True)

    def validate_reply(self, value):
        cleaned = sanitize_plain_text(value).strip()
        if not cleaned:
            raise serializers.ValidationError("Reply is required.")
        return cleaned
