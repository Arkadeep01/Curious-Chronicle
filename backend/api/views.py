import binascii
import hashlib
import hmac
import logging
import secrets
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.db.models import Count, F, OuterRef, Q, Subquery, Sum
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.template.loader import render_to_string
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.utils.timezone import now, timedelta
from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from rest_framework import generics, status
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from api import models as api_models
from api.cache_utils import bump_post_list_cache, get_post_list_version
from api import serializer as api_serializer
from api.utils.auth_tokens import (
    clear_refresh_cookie,
    is_trusted_origin,
    revoke_user_refresh_tokens,
    set_refresh_cookie,
)

logger = logging.getLogger(__name__)

PASSWORD_RESET_TTL = timedelta(minutes=30)
PASSWORD_RESET_GENERIC_MESSAGE = (
    "If an account with that email exists, a password reset link has been sent."
)


class PostPagination(PageNumberPagination):
    page_size = 6
    page_size_query_param = "page_size"
    max_page_size = 50


class DashboardPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 50


class MyTokenObtainPairView(TokenObtainPairView):
    serializer_class = api_serializer.MyTokenObtainPairSerializer
    parser_classes = [JSONParser]
    throttle_scope = "login"

    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        if response.status_code == 200:
            data = dict(response.data)
            refresh = data.pop("refresh", None)
            if refresh:
                set_refresh_cookie(response, refresh)
            response.data = data
        return response


class CookieTokenRefreshView(TokenRefreshView):
    """Refresh an access token using the HttpOnly refresh cookie only."""

    parser_classes = [JSONParser]
    throttle_scope = "token_refresh"

    def post(self, request, *args, **kwargs):
        if not is_trusted_origin(request):
            return Response(
                {"detail": "Request origin is not allowed."},
                status=status.HTTP_403_FORBIDDEN,
            )
        raw_refresh = request.COOKIES.get(settings.AUTH_REFRESH_COOKIE_NAME)
        if not raw_refresh:
            return Response(
                {"detail": "Refresh token cookie missing."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        serializer = self.get_serializer(data={"refresh": raw_refresh})
        try:
            serializer.is_valid(raise_exception=True)
        except TokenError:
            response = Response(
                {"detail": "Token is invalid or expired."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
            clear_refresh_cookie(response)
            return response

        validated = dict(serializer.validated_data)
        access = validated.get("access")
        rotated_refresh = validated.get("refresh")
        response = Response({"access": access})
        set_refresh_cookie(response, str(rotated_refresh or raw_refresh))
        return response


class LogoutView(APIView):
    permission_classes = (AllowAny,)
    parser_classes = [JSONParser]
    throttle_scope = "token_refresh"

    def post(self, request):
        if not is_trusted_origin(request):
            return Response(
                {"detail": "Request origin is not allowed."},
                status=status.HTTP_403_FORBIDDEN,
            )
        raw_refresh = request.COOKIES.get(settings.AUTH_REFRESH_COOKIE_NAME)
        if raw_refresh:
            try:
                RefreshToken(raw_refresh).blacklist()
            except (TokenError, AttributeError):
                pass
        response = Response({"message": "Logged out successfully"}, status=status.HTTP_200_OK)
        clear_refresh_cookie(response)
        return response


class RegisterView(generics.CreateAPIView):
    queryset = api_models.User.objects.all()
    permission_classes = (AllowAny,)
    parser_classes = [JSONParser]
    serializer_class = api_serializer.RegisterSerializer
    throttle_scope = "register"


class ProfileView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = api_serializer.ProfileSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_object(self):
        user = self.request.user
        return get_object_or_404(api_models.Profile, user=user)


class AuthorProfileView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, user_id):
        try:
            user = api_models.User.objects.get(id=user_id)
            profile = api_models.Profile.objects.get(user=user)
            serializer = api_serializer.PublicProfileSerializer(
                profile, context={"request": request}
            )
            return Response(serializer.data)
        except api_models.User.DoesNotExist:
            return Response({"message": "User not found"}, status=404)
        except api_models.Profile.DoesNotExist:
            return Response({"message": "Profile not found"}, status=404)


def decode_password_reset_uid(raw_uid):
    try:
        return int(force_str(urlsafe_base64_decode(raw_uid)))
    except (TypeError, ValueError, OverflowError, UnicodeDecodeError, binascii.Error):
        return None


# --------------------------
# Password Reset Request
# --------------------------
class PasswordEmailVerify(APIView):
    permission_classes = (AllowAny,)
    parser_classes = [JSONParser]
    throttle_scope = "password_reset"

    def post(self, request, *args, **kwargs):
        serializer = api_serializer.PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].strip().lower()

        user = api_models.User.objects.filter(email__iexact=email, is_active=True).first()
        if user:
            raw_token = secrets.token_urlsafe(48)
            user.reset_token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
            user.reset_token_expiry = now() + PASSWORD_RESET_TTL
            user.save(update_fields=["reset_token_hash", "reset_token_expiry"])

            uid = urlsafe_base64_encode(force_bytes(user.pk))
            fragment = urlencode({"uid": uid, "token": raw_token})
            link = f"{settings.FRONTEND_URL}/create-password/#{fragment}"
            merge_data = {"link": link, "username": user.username}

            subject = "Password Reset Request"
            text_body = render_to_string("email/password_reset.txt", merge_data)
            html_body = render_to_string("email/password_reset.html", merge_data)

            message = EmailMultiAlternatives(
                subject=subject,
                from_email=settings.FROM_EMAIL,
                to=[user.email],
                body=text_body,
            )
            message.attach_alternative(html_body, "text/html")
            try:
                message.send()
            except Exception:
                # Never expose account existence or mail configuration details.
                logger.exception("Password reset email delivery failed for user id %s", user.pk)

        return Response({"message": PASSWORD_RESET_GENERIC_MESSAGE}, status=200)


# --------------------------
# Password Change View
# --------------------------
class PasswordChangeView(APIView):
    permission_classes = (AllowAny,)
    parser_classes = [JSONParser]
    throttle_scope = "password_change"

    def post(self, request, *args, **kwargs):
        serializer = api_serializer.PasswordChangeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        invalid_link = Response(
            {"message": "Invalid or expired reset link."},
            status=status.HTTP_400_BAD_REQUEST,
        )
        user_id = decode_password_reset_uid(data["uid"])
        if user_id is None:
            return invalid_link

        with transaction.atomic():
            user = (
                api_models.User.objects.select_for_update()
                .filter(id=user_id, is_active=True)
                .first()
            )
            submitted_hash = hashlib.sha256(data["token"].encode("utf-8")).hexdigest()
            if (
                not user
                or not user.reset_token_hash
                or not user.reset_token_expiry
                or user.reset_token_expiry <= now()
                or not hmac.compare_digest(submitted_hash, user.reset_token_hash)
            ):
                return invalid_link

            password = data["password"]
            try:
                validate_password(password, user=user)
            except DjangoValidationError as exc:
                messages = list(exc.messages)
                return Response(
                    {"password": messages, "message": " ".join(messages)},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            user.set_password(password)
            user.reset_token_hash = None
            user.reset_token_expiry = None
            user.save(
                update_fields=[
                    "password",
                    "reset_token_hash",
                    "reset_token_expiry",
                ]
            )
            revoke_user_refresh_tokens(user)

        return Response({"message": "Password changed successfully"}, status=200)


######################################## POST APIs ########################################
# --------------------------
# Post Category APIs
# --------------------------

def _post_list_queryset(base_qs):
    return (
        base_qs.select_related("user", "profile", "profile__user", "category")
        .prefetch_related("Likes")
        .defer("description")
    )


def _post_list_context(view, context, posts):
    # Batch-resolve counts to avoid N+1 per-row serializer method fields.
    user_ids = {p.user_id for p in posts if p.user_id}
    category_ids = {p.category_id for p in posts if p.category_id}
    if user_ids:
        from api.models import Post
        rows = (
            Post.objects.filter(user_id__in=user_ids, status="Active")
            .values("user_id")
            .annotate(c=Count("id"))
        )
        context["profile_post_counts_by_user"] = {r["user_id"]: r["c"] for r in rows}
    else:
        context["profile_post_counts_by_user"] = {}
    if category_ids:
        from api.models import Category
        rows = (
            Category.objects.filter(id__in=category_ids)
            .annotate(c=Count("posts", filter=Q(posts__status="Active"), distinct=True))
            .values("id", "c")
        )
        context["category_post_counts"] = {r["id"]: r["c"] for r in rows}
    else:
        context["category_post_counts"] = {}
    request = view.request
    user = getattr(request, "user", None)
    if user and user.is_authenticated:
        from api.models import Bookmark
        post_ids = [p.id for p in posts]
        context["bookmarked_post_ids"] = set(
            Bookmark.objects.filter(user=user, post_id__in=post_ids).values_list("post_id", flat=True)
        ) if post_ids else set()
    return context


def _cache_get_public_list(request, prefix):
    user = getattr(request, "user", None)
    if user and user.is_authenticated:
        return None, None
    from django.core.cache import cache
    key = f"{prefix}:v{get_post_list_version()}:{request.get_full_path()}"
    return key, cache.get(key)


def _cache_set_public_list(key, data, timeout=None):
    if not key:
        return
    from django.core.cache import cache
    from django.conf import settings as django_settings
    cache.set(key, data, timeout or getattr(django_settings, "PUBLIC_API_CACHE_TTL", 60))
class CategoryListAPIView(generics.ListAPIView):
    serializer_class = api_serializer.CategorySerializer
    permission_classes = (AllowAny,)

    def get_queryset(self):
        return api_models.Category.objects.annotate(
            active_post_count=Count("posts", filter=Q(posts__status="Active"), distinct=True)
        ).order_by("title")

    def list(self, request, *args, **kwargs):
        cache_key, cached = _cache_get_public_list(request, "category_list")
        if cached is not None:
            return Response(cached)
        response = super().list(request, *args, **kwargs)
        _cache_set_public_list(cache_key, response.data)
        return response


class PostCategoryListAPIView(generics.ListAPIView):
    serializer_class = api_serializer.PostListSerializer
    permission_classes = [AllowAny]
    pagination_class = PostPagination

    def get_queryset(self):
        category = get_object_or_404(api_models.Category, slug=self.kwargs["category_slug"])
        return _post_list_queryset(
            api_models.Post.objects.filter(category=category, status="Active")
        ).order_by("-date")

    def list(self, request, *args, **kwargs):
        cache_key, cached = _cache_get_public_list(request, "post_list")
        if cached is not None:
            return Response(cached)
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        posts = page if page is not None else list(queryset)
        context = _post_list_context(self, self.get_serializer_context(), posts)
        serializer = self.get_serializer(posts, many=True, context=context)
        response = self.get_paginated_response(serializer.data) if page is not None else Response(serializer.data)
        _cache_set_public_list(cache_key, response.data)
        return response


# --------------------------
# Post List APIs
# --------------------------
class PostListAPIView(generics.ListAPIView):
    serializer_class = api_serializer.PostListSerializer
    permission_classes = (AllowAny,)
    pagination_class = PostPagination

    def get_queryset(self):
        return _post_list_queryset(
            api_models.Post.objects.filter(status="Active")
        ).order_by("-date")

    def list(self, request, *args, **kwargs):
        cache_key, cached = _cache_get_public_list(request, "post_list")
        if cached is not None:
            return Response(cached)
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        posts = page if page is not None else list(queryset)
        context = _post_list_context(self, self.get_serializer_context(), posts)
        serializer = self.get_serializer(posts, many=True, context=context)
        response = self.get_paginated_response(serializer.data) if page is not None else Response(serializer.data)
        _cache_set_public_list(cache_key, response.data)
        return response


class PostDetailAPIView(generics.RetrieveAPIView):
    serializer_class = api_serializer.PostSerializer
    permission_classes = (AllowAny,)

    def get_object(self):
        slug = self.kwargs["slug"]
        post = get_object_or_404(
            api_models.Post.objects.select_related("user", "profile", "category").prefetch_related(
                "Likes", "comment_set"
            ),
            slug=slug,
            status="Active",
        )
        api_models.Post.objects.filter(pk=post.pk).update(views=F("views") + 1)
        post.refresh_from_db(fields=["views"])
        return post


# --------------------------
# Post Likes APIs
# --------------------------
class LikePostAPIView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser]
    throttle_scope = "interactions"

    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={"post_id": openapi.Schema(type=openapi.TYPE_INTEGER)},
            required=["post_id"],
        ),
    )
    def post(self, request):
        serializer = api_serializer.PostIDSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        post = (
            api_models.Post.objects.filter(
                id=serializer.validated_data["post_id"], status="Active"
            )
            .only("id", "user_id")
            .first()
        )
        if not post:
            return Response({"message": "Post not found"}, status=status.HTTP_404_NOT_FOUND)

        user = request.user
        if post.Likes.filter(pk=user.pk).exists():
            post.Likes.remove(user)
            return Response({"message": "Post Disliked"}, status=status.HTTP_200_OK)

        post.Likes.add(user)
        if post.user_id != user.pk:
            api_models.Notification.objects.create(user=post.user, post=post, type="Like")
        return Response({"message": "Post Liked"}, status=status.HTTP_201_CREATED)


# --------------------------
# Post Comments APIs
# --------------------------
class PostCommentAPIView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser]
    throttle_scope = "interactions"

    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "post_id": openapi.Schema(type=openapi.TYPE_INTEGER),
                "comment": openapi.Schema(type=openapi.TYPE_STRING),
            },
            required=["post_id", "comment"],
        ),
    )
    def post(self, request):
        serializer = api_serializer.CommentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        post = api_models.Post.objects.filter(
            id=serializer.validated_data["post_id"], status="Active"
        ).first()
        if not post:
            return Response({"message": "Post not found"}, status=status.HTTP_404_NOT_FOUND)

        profile = getattr(request.user, "profile", None)
        display_name = (
            getattr(profile, "full_name", None)
            or request.user.full_name
            or request.user.username
        )
        api_models.Comment.objects.create(
            post=post,
            name=display_name,
            email=request.user.email,
            comment=serializer.validated_data["comment"],
        )

        if post.user_id != request.user.pk:
            api_models.Notification.objects.create(
                user=post.user, post=post, type="Comment"
            )
        return Response({"message": "Comment Posted"}, status=status.HTTP_201_CREATED)


# --------------------------
# Post Bookmark APIs
# --------------------------
class BookmarkPostAPIView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser]
    throttle_scope = "interactions"

    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={"post_id": openapi.Schema(type=openapi.TYPE_INTEGER)},
            required=["post_id"],
        ),
    )
    def post(self, request):
        serializer = api_serializer.PostIDSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        post = (
            api_models.Post.objects.filter(
                id=serializer.validated_data["post_id"], status="Active"
            )
            .only("id", "user_id")
            .first()
        )
        if not post:
            return Response({"message": "Post not found"}, status=status.HTTP_404_NOT_FOUND)

        user = request.user
        bookmark, created = api_models.Bookmark.objects.get_or_create(post=post, user=user)
        if not created:
            bookmark.delete()
            return Response({"message": "Post Un-Bookmarked"}, status=status.HTTP_200_OK)

        if post.user_id != user.pk:
            api_models.Notification.objects.create(
                user=post.user, post=post, type="Bookmark"
            )
        return Response({"message": "Post Bookmarked"}, status=status.HTTP_201_CREATED)


######################################## DASHBOARD APIs ########################################
# --------------------------
# Dashboard Stats APIs
# --------------------------
class DashboardStats(generics.ListAPIView):
    serializer_class = api_serializer.AuthorStats
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        posts = api_models.Post.objects.filter(user=user)
        views = posts.aggregate(total_views=Sum("views"))["total_views"] or 0
        return [
            {
                "views": views,
                "posts": posts.count(),
                "likes": api_models.Post.Likes.through.objects.filter(post__user=user).count(),
                "bookmarks": api_models.Bookmark.objects.filter(post__user=user).count(),
            }
        ]

    def list(self, request, *args, **kwargs):
        serializer = self.get_serializer(self.get_queryset(), many=True)
        return Response(serializer.data)


# --------------------------
# Dashboard Post List APIs
# --------------------------
class DashboardPostList(generics.ListAPIView):
    serializer_class = api_serializer.PostListSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = DashboardPagination

    def get_queryset(self):
        return _post_list_queryset(
            api_models.Post.objects.filter(user=self.request.user)
        ).order_by("-id")

    def list(self, request, *args, **kwargs):
        cache_key, cached = _cache_get_public_list(request, "post_list")
        if cached is not None:
            return Response(cached)
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        posts = page if page is not None else list(queryset)
        context = _post_list_context(self, self.get_serializer_context(), posts)
        serializer = self.get_serializer(posts, many=True, context=context)
        response = self.get_paginated_response(serializer.data) if page is not None else Response(serializer.data)
        _cache_set_public_list(cache_key, response.data)
        return response


# --------------------------
# Dashboard Comment List APIs
# --------------------------
class DashboardCommentList(generics.ListAPIView):
    serializer_class = api_serializer.DashboardCommentSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = DashboardPagination

    def get_queryset(self):
        return api_models.Comment.objects.filter(
            post__user=self.request.user
        ).select_related("post")


# --------------------------
# Dashboard Notification List APIs
# --------------------------
class DashboardNotificationList(generics.ListAPIView):
    serializer_class = api_serializer.NotificationSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = DashboardPagination

    def get_queryset(self):
        queryset = api_models.Notification.objects.filter(
            user=self.request.user
        ).select_related("post")
        if self.request.query_params.get("seen") != "all":
            queryset = queryset.filter(seen=False)
        return queryset


# --------------------------
# Dashboard Mark Notification Seen API
# --------------------------
class DashboardMarkNotificationList(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser]
    throttle_scope = "interactions"

    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={"noti_id": openapi.Schema(type=openapi.TYPE_INTEGER)},
            required=["noti_id"],
        ),
    )
    def post(self, request):
        serializer = api_serializer.NotificationSeenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        notification = api_models.Notification.objects.filter(
            id=serializer.validated_data["noti_id"], user=request.user
        ).first()
        if not notification:
            return Response(
                {"message": "Notification not found"}, status=status.HTTP_404_NOT_FOUND
            )
        notification.seen = True
        notification.save(update_fields=["seen"])
        return Response({"message": "Notification Marked as Seen"}, status=status.HTTP_200_OK)


# --------------------------
# Dashboard Reply Comment API
# --------------------------
class DashboardReplyCommentAPIView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser]
    throttle_scope = "interactions"

    @swagger_auto_schema(
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                "comment_id": openapi.Schema(type=openapi.TYPE_INTEGER),
                "reply": openapi.Schema(type=openapi.TYPE_STRING),
            },
            required=["comment_id", "reply"],
        ),
    )
    def post(self, request):
        serializer = api_serializer.ReplyCommentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        comment = api_models.Comment.objects.filter(
            id=serializer.validated_data["comment_id"], post__user=request.user
        ).first()
        if not comment:
            return Response({"message": "Comment not found"}, status=status.HTTP_404_NOT_FOUND)
        comment.reply = serializer.validated_data["reply"]
        comment.save(update_fields=["reply"])
        return Response({"message": "Comment Response Sent"}, status=status.HTTP_201_CREATED)


# --------------------------
# Dashboard Post Creation API
# --------------------------
class DashboardPostCreateAPIView(generics.CreateAPIView):
    serializer_class = api_serializer.PostWriteSerializer
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        post = serializer.save()
        return Response(
            {"message": "Post Created Successfully", "post_id": post.id},
            status=status.HTTP_201_CREATED,
        )


# --------------------------
# Dashboard Post Editing API
# --------------------------
class DashboardUpdatePostAPIView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = api_serializer.PostSerializer
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_object(self):
        return get_object_or_404(
            api_models.Post,
            id=self.kwargs.get("post_id"),
            user=self.request.user,
        )

    def get_serializer_class(self):
        if self.request.method in ("PUT", "PATCH"):
            return api_serializer.PostWriteSerializer
        return api_serializer.PostSerializer

    def update(self, request, *args, **kwargs):
        post_instance = self.get_object()
        serializer = api_serializer.PostWriteSerializer(
            post_instance,
            data=request.data,
            partial=True,
            context=self.get_serializer_context(),
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({"message": "Post Updated Successfully"}, status=status.HTTP_200_OK)


# --------------------------
# Feedback API
# --------------------------
class FeedbackAPIView(generics.CreateAPIView):
    serializer_class = api_serializer.FeedbackSerializer
    permission_classes = [AllowAny]
    parser_classes = [JSONParser]
    throttle_scope = "feedback"
