import hashlib
import os
import re
import shutil
import tempfile
from datetime import timedelta
from io import BytesIO
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.conf import settings
from django.core import mail
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import CommandError, call_command
from django.test import RequestFactory, override_settings
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient, APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from api import models as api_models
from api import serializer as api_serializer
from api.middleware import RequestBodySizeLimitMiddleware

TEST_PASSWORD = "Str0ng!Passw0rd#2026"
NEW_PASSWORD = "N3w!SecurePassw0rd#2026"
TEST_MEDIA_ROOT = tempfile.mkdtemp(prefix="cc-test-media-")

LOGIN_URL = "/api/v1/user/token/"
REFRESH_URL = "/api/v1/user/token/refresh/"
LOGOUT_URL = "/api/v1/user/logout/"
REGISTER_URL = "/api/v1/user/register/"
PROFILE_URL = "/api/v1/user/profile/"
AUTHOR_PROFILE_URL = "/api/v1/user/profile/{user_id}/"
PASSWORD_RESET_URL = "/api/v1/user/password-reset/"
PASSWORD_CHANGE_URL = "/api/v1/user/password-change/"
POST_LIST_URL = "/api/v1/post/lists/"
POST_DETAIL_URL = "/api/v1/post/details/{slug}/"
POST_CREATE_URL = "/api/v1/author/dashboard/post-create/"
POST_DETAIL_DASHBOARD_URL = "/api/v1/author/dashboard/post-detail/{post_id}/"
LIKE_URL = "/api/v1/post/likes-post/"
COMMENT_URL = "/api/v1/post/comments/"
BOOKMARK_URL = "/api/v1/post/bookmarks/"
DASHBOARD_COMMENTS_URL = "/api/v1/author/dashboard/comment-list/"
DASHBOARD_NOTIFICATIONS_URL = "/api/v1/author/dashboard/noti-list/"
DASHBOARD_NOTIFY_SEEN_URL = "/api/v1/author/dashboard/noti-mark-seen/"
DASHBOARD_REPLY_URL = "/api/v1/author/dashboard/reply-comment/"
DASHBOARD_STATS_URL = "/api/v1/author/dashboard/stats/"
FEEDBACK_URL = "/api/v1/feedback/"


def make_image_bytes(fmt="PNG", size=(8, 8)):
    buffer = BytesIO()
    Image.new("RGB", size, (30, 80, 120)).save(buffer, format=fmt)
    return buffer.getvalue()


def upload_file(name="tiny.png", content_type="image/png"):
    return SimpleUploadedFile(name, make_image_bytes(), content_type=content_type)


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    MEDIA_ROOT=TEST_MEDIA_ROOT,
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
)
class SecurityRegressionTests(APITestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEST_MEDIA_ROOT, ignore_errors=True)

    @classmethod
    def setUpTestData(cls):
        cls.author = api_models.User.objects.create_user(
            username="author",
            email="author@example.com",
            password=TEST_PASSWORD,
            full_name="Author Person",
        )
        cls.other = api_models.User.objects.create_user(
            username="other",
            email="other@example.com",
            password=TEST_PASSWORD,
            full_name="Other Person",
        )
        cls.category = api_models.Category.objects.create(
            title="Testing", slug="testing"
        )
        cls.active_post = api_models.Post.objects.create(
            user=cls.author,
            profile=cls.author.profile,
            category=cls.category,
            title="Active post",
            description="<p>Safe description</p>",
            status="Active",
        )
        cls.draft_post = api_models.Post.objects.create(
            user=cls.author,
            profile=cls.author.profile,
            category=cls.category,
            title="Draft post",
            description="<p>Draft description</p>",
            status="Draft",
        )
        cls.disabled_post = api_models.Post.objects.create(
            user=cls.author,
            profile=cls.author.profile,
            category=cls.category,
            title="Disabled post",
            description="<p>Disabled description</p>",
            status="Disabled",
        )

    def setUp(self):
        cache.clear()
        if hasattr(mail, "outbox"):
            del mail.outbox[:]

    def _login(self, email, password=TEST_PASSWORD, client=None):
        client = client or APIClient()
        response = client.post(
            LOGIN_URL,
            {"email": email, "password": password},
            format="json",
        )
        return client, response

    def _auth_client(self, email, password=TEST_PASSWORD):
        client, response = self._login(email, password)
        self.assertEqual(response.status_code, 200, response.data)
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
        return client, response

    def _refresh_cookie_value(self, response):
        morsel = response.cookies.get(settings.AUTH_REFRESH_COOKIE_NAME)
        self.assertIsNotNone(morsel, "Refresh cookie was not set")
        return morsel.value

    def _client_with_cookie(self, raw_cookie):
        client = APIClient()
        client.cookies[settings.AUTH_REFRESH_COOKIE_NAME] = raw_cookie
        return client

    # ------------------------------------------------------------------
    # Serializer allowlists
    # ------------------------------------------------------------------
    def test_serializers_use_explicit_allowlists(self):
        serializer_classes = [
            api_serializer.PublicUserSerializer,
            api_serializer.PrivateUserSerializer,
            api_serializer.PublicProfileSerializer,
            api_serializer.ProfileSerializer,
            api_serializer.CategorySerializer,
            api_serializer.CommentSerializer,
            api_serializer.PostSummarySerializer,
            api_serializer.DashboardCommentSerializer,
            api_serializer.PostSerializer,
            api_serializer.BookmarkSerializer,
            api_serializer.NotificationSerializer,
            api_serializer.FeedbackSerializer,
            api_serializer.PostWriteSerializer,
        ]
        sensitive_fields = {
            "password",
            "otp",
            "otp_expiry",
            "reset_token",
            "reset_token_hash",
            "reset_token_expiry",
            "is_staff",
            "is_superuser",
            "user_permissions",
            "groups",
        }
        for serializer_class in serializer_classes:
            self.assertNotEqual(serializer_class.Meta.fields, "__all__")
            self.assertTrue(set(serializer_class.Meta.fields).isdisjoint(sensitive_fields))

    # ------------------------------------------------------------------
    # Authentication: cookie lifecycle, rotation, logout, claims
    # ------------------------------------------------------------------
    def test_login_returns_memory_access_token_and_httponly_refresh_cookie(self):
        client, response = self._auth_client(self.author.email)

        self.assertEqual(set(response.data.keys()), {"access"})
        self.assertNotIn("refresh", response.data)

        payload = AccessToken(response.data["access"]).payload
        self.assertEqual(payload["user_id"], str(self.author.pk))
        self.assertNotIn("email", payload)
        self.assertNotIn("vendor_id", payload)
        self.assertNotIn("password", payload)

        morsel = response.cookies[settings.AUTH_REFRESH_COOKIE_NAME]
        self.assertTrue(morsel["httponly"])
        self.assertEqual(morsel["path"], settings.AUTH_REFRESH_COOKIE_PATH)
        self.assertEqual(morsel["samesite"], "Lax")
        self.assertFalse(bool(morsel["secure"]))

    def test_refresh_rotates_cookie_rejects_replay_and_ignores_body_token(self):
        client, login_response = self._auth_client(self.author.email)
        original_refresh = self._refresh_cookie_value(login_response)

        refresh_response = client.post(REFRESH_URL, {}, format="json")
        self.assertEqual(refresh_response.status_code, 200)
        self.assertEqual(set(refresh_response.data.keys()), {"access"})
        rotated_refresh = self._refresh_cookie_value(refresh_response)
        self.assertNotEqual(original_refresh, rotated_refresh)

        replay_client = self._client_with_cookie(original_refresh)
        replay_response = replay_client.post(REFRESH_URL, {}, format="json")
        self.assertEqual(replay_response.status_code, 401)

        no_cookie_response = APIClient().post(
            REFRESH_URL, {"refresh": rotated_refresh}, format="json"
        )
        self.assertEqual(no_cookie_response.status_code, 401)

    def test_refresh_without_cookie_is_rejected(self):
        response = APIClient().post(REFRESH_URL, {}, format="json")
        self.assertEqual(response.status_code, 401)

    def test_logout_blacklists_refresh_token_and_clears_cookie(self):
        client, login_response = self._auth_client(self.author.email)
        refresh_token = self._refresh_cookie_value(login_response)

        logout_response = client.post(LOGOUT_URL, {}, format="json")
        self.assertEqual(logout_response.status_code, 200)
        cleared = logout_response.cookies.get(settings.AUTH_REFRESH_COOKIE_NAME)
        self.assertIsNotNone(cleared)
        self.assertEqual(cleared.value, "")

        replay_response = self._client_with_cookie(refresh_token).post(
            REFRESH_URL, {}, format="json"
        )
        self.assertEqual(replay_response.status_code, 401)

    def test_cookie_endpoints_reject_untrusted_browser_origins(self):
        client, login_response = self._auth_client(self.author.email)
        original_refresh = self._refresh_cookie_value(login_response)
        cookie_client = self._client_with_cookie(original_refresh)

        refresh_response = cookie_client.post(
            REFRESH_URL,
            {},
            format="json",
            HTTP_ORIGIN="https://attacker.example",
        )
        self.assertEqual(refresh_response.status_code, 403)

        logout_response = cookie_client.post(
            LOGOUT_URL,
            {},
            format="json",
            HTTP_ORIGIN="https://attacker.example",
        )
        self.assertEqual(logout_response.status_code, 403)
        self.assertNotIn(settings.AUTH_REFRESH_COOKIE_NAME, logout_response.cookies)

        allowed_response = cookie_client.post(
            REFRESH_URL,
            {},
            format="json",
            HTTP_ORIGIN=settings.FRONTEND_URL,
        )
        self.assertEqual(allowed_response.status_code, 200)

    def test_login_is_throttled(self):
        for _ in range(10):
            response = APIClient().post(
                LOGIN_URL,
                {"email": self.author.email, "password": "wrong-password"},
                format="json",
            )
            self.assertEqual(response.status_code, 401)

        throttled = APIClient().post(
            LOGIN_URL,
            {"email": self.author.email, "password": TEST_PASSWORD},
            format="json",
        )
        self.assertEqual(throttled.status_code, 429)

    # ------------------------------------------------------------------
    # Registration
    # ------------------------------------------------------------------
    def test_register_sanitizes_response_and_handles_username_collision(self):
        api_models.User.objects.create_user(
            username="collision",
            email="collision@old.example",
            password=TEST_PASSWORD,
        )
        response = APIClient().post(
            REGISTER_URL,
            {
                "full_name": "Collision User",
                "email": "  Collision@Example.com ",
                "password": NEW_PASSWORD,
                "password2": NEW_PASSWORD,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(set(response.data.keys()), {"full_name", "email"})
        self.assertNotIn("password", str(response.data))

        user = api_models.User.objects.get(email="collision@example.com")
        self.assertNotEqual(user.username, "collision")
        self.assertTrue(user.check_password(NEW_PASSWORD))

    def test_register_rejects_weak_mismatched_and_duplicate_email(self):
        weak = APIClient().post(
            REGISTER_URL,
            {
                "full_name": "Weak User",
                "email": "weak@example.com",
                "password": "short",
                "password2": "short",
            },
            format="json",
        )
        self.assertEqual(weak.status_code, 400)

        mismatch = APIClient().post(
            REGISTER_URL,
            {
                "full_name": "Mismatch User",
                "email": "mismatch@example.com",
                "password": NEW_PASSWORD,
                "password2": NEW_PASSWORD + "x",
            },
            format="json",
        )
        self.assertEqual(mismatch.status_code, 400)

        duplicate = APIClient().post(
            REGISTER_URL,
            {
                "full_name": "Duplicate User",
                "email": "AUTHOR@EXAMPLE.COM",
                "password": NEW_PASSWORD,
                "password2": NEW_PASSWORD,
            },
            format="json",
        )
        self.assertEqual(duplicate.status_code, 400)

    # ------------------------------------------------------------------
    # Password reset
    # ------------------------------------------------------------------
    def test_password_reset_flow_is_hashed_single_use_and_revokes_sessions(self):
        old_client, old_login = self._auth_client(self.author.email)
        old_access = old_login.data["access"]
        old_refresh = self._refresh_cookie_value(old_login)

        reset_response = APIClient().post(
            PASSWORD_RESET_URL, {"email": "AUTHOR@example.com"}, format="json"
        )
        self.assertEqual(reset_response.status_code, 200)
        self.assertEqual(
            reset_response.data["message"],
            "If an account with that email exists, a password reset link has been sent.",
        )
        self.assertEqual(len(mail.outbox), 1)
        email = mail.outbox[0]
        self.assertEqual(email.to, [self.author.email])
        self.assertTrue(email.body.strip())

        match = re.search(r"https?://\S+", email.body)
        self.assertIsNotNone(match, "Reset link missing from text email")
        link = match.group(0)
        self.assertTrue(link.startswith(settings.FRONTEND_URL))
        parts = urlsplit(link)
        self.assertTrue(parts.path.endswith("/create-password/"))
        self.assertEqual(parts.query, "")
        fragment = parse_qs(parts.fragment)
        self.assertIn("uid", fragment)
        self.assertIn("token", fragment)
        self.assertNotIn("otp", fragment)
        uid = fragment["uid"][0]
        raw_token = fragment["token"][0]

        self.author.refresh_from_db()
        self.assertNotEqual(self.author.reset_token_hash, raw_token)
        self.assertEqual(
            self.author.reset_token_hash,
            hashlib.sha256(raw_token.encode("utf-8")).hexdigest(),
        )
        self.assertEqual(len(self.author.reset_token_hash), 64)
        self.assertGreater(self.author.reset_token_expiry, timezone.now())

        self.assertNotIn("&amp;", link)

        weak_response = APIClient().post(
            PASSWORD_CHANGE_URL,
            {"uid": uid, "token": raw_token, "password": "short"},
            format="json",
        )
        self.assertEqual(weak_response.status_code, 400)

        change_response = APIClient().post(
            PASSWORD_CHANGE_URL,
            {"uid": uid, "token": raw_token, "password": NEW_PASSWORD},
            format="json",
        )
        self.assertEqual(change_response.status_code, 200, change_response.data)

        replay = APIClient().post(
            PASSWORD_CHANGE_URL,
            {"uid": uid, "token": raw_token, "password": NEW_PASSWORD},
            format="json",
        )
        self.assertEqual(replay.status_code, 400)

        self.author.refresh_from_db()
        self.assertIsNone(self.author.reset_token_hash)
        self.assertIsNone(self.author.reset_token_expiry)
        self.assertTrue(self.author.check_password(NEW_PASSWORD))

        old_client.credentials(HTTP_AUTHORIZATION=f"Bearer {old_access}")
        old_access_response = old_client.get(PROFILE_URL)
        self.assertEqual(old_access_response.status_code, 401)

        old_refresh_response = self._client_with_cookie(old_refresh).post(
            REFRESH_URL, {}, format="json"
        )
        self.assertEqual(old_refresh_response.status_code, 401)

        _, old_password_login = self._login(self.author.email, TEST_PASSWORD)
        self.assertEqual(old_password_login.status_code, 401)

        _, new_password_login = self._login(self.author.email, NEW_PASSWORD)
        self.assertEqual(new_password_login.status_code, 200)

    def test_password_reset_unknown_email_is_generic_and_silent(self):
        existing_response = APIClient().post(
            PASSWORD_RESET_URL, {"email": self.other.email}, format="json"
        )
        self.assertEqual(existing_response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)

        unknown_response = APIClient().post(
            PASSWORD_RESET_URL, {"email": "nobody@example.com"}, format="json"
        )
        self.assertEqual(unknown_response.status_code, 200)
        self.assertEqual(existing_response.data, unknown_response.data)
        self.assertEqual(len(mail.outbox), 1)

    def test_password_reset_rejects_expired_token(self):
        APIClient().post(
            PASSWORD_RESET_URL, {"email": self.other.email}, format="json"
        )
        link = re.search(r"https?://\S+", mail.outbox[0].body).group(0)
        fragment = parse_qs(urlsplit(link).fragment)
        uid = fragment["uid"][0]
        token = fragment["token"][0]

        api_models.User.objects.filter(pk=self.other.pk).update(
            reset_token_expiry=timezone.now() - timedelta(seconds=1)
        )

        response = APIClient().post(
            PASSWORD_CHANGE_URL,
            {"uid": uid, "token": token, "password": NEW_PASSWORD},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_password_reset_rejects_invalid_uid_and_token(self):
        response = APIClient().post(
            PASSWORD_CHANGE_URL,
            {"uid": "not-a-valid-uid", "token": "x" * 20, "password": NEW_PASSWORD},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    # ------------------------------------------------------------------
    # Profiles and uploads
    # ------------------------------------------------------------------
    def test_public_profile_and_post_responses_do_not_leak_private_fields(self):
        public_profile = APIClient().get(
            AUTHOR_PROFILE_URL.format(user_id=self.author.pk)
        )
        self.assertEqual(public_profile.status_code, 200)
        data = public_profile.data
        self.assertEqual(
            set(data.keys()),
            {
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
            },
        )
        self.assertEqual(set(data["user"].keys()), {"id", "username", "full_name"})
        self.assertNotIn("email", str(data))

        post_response = APIClient().get(
            POST_DETAIL_URL.format(slug=self.active_post.slug)
        )
        self.assertEqual(post_response.status_code, 200)
        post_data = post_response.data
        self.assertNotIn("email", post_data["user"])
        self.assertNotIn("email", post_data["profile"])
        self.assertNotIn("email", post_data["profile"]["user"])

    def test_profile_update_ignores_mass_assignment_and_validates_social_urls(self):
        client, _ = self._auth_client(self.other.email)
        response = client.patch(
            PROFILE_URL,
            {
                "full_name": "Updated Name",
                "bio": "Updated bio",
                "author": True,
                "email": "attacker@example.com",
                "user": {
                    "email": "attacker@example.com",
                    "is_staff": True,
                    "is_superuser": True,
                },
                "facebook": "facebook.com/other.handle",
                "twitter": "https://twitter.com/other",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertNotIn("password", str(response.data))
        self.other.refresh_from_db()
        self.other.profile.refresh_from_db()
        self.assertFalse(self.other.profile.author)
        self.assertFalse(self.other.is_staff)
        self.assertFalse(self.other.is_superuser)
        self.assertEqual(self.other.email, "other@example.com")
        self.assertEqual(self.other.profile.full_name, "Updated Name")
        self.assertEqual(
            self.other.profile.facebook, "https://facebook.com/other.handle"
        )
        self.assertEqual(self.other.profile.twitter, "https://twitter.com/other")

        unsafe = client.patch(
            PROFILE_URL,
            {"facebook": "javascript:alert(1)"},
            format="json",
        )
        self.assertEqual(unsafe.status_code, 400)

        unsafe_twitter = client.patch(
            PROFILE_URL,
            {"twitter": "data:text/html,<script>alert(1)</script>"},
            format="json",
        )
        self.assertEqual(unsafe_twitter.status_code, 400)

    def test_profile_upload_validation(self):
        client, _ = self._auth_client(self.other.email)

        valid = client.patch(
            PROFILE_URL,
            {"image": upload_file()},
            format="multipart",
        )
        self.assertEqual(valid.status_code, 200, valid.data)
        self.other.profile.refresh_from_db()
        self.assertTrue(self.other.profile.image.name.startswith("image/"))

        invalid_type = client.patch(
            PROFILE_URL,
            {
                "image": SimpleUploadedFile(
                    "evil.png", b"<script>alert(1)</script>", content_type="image/png"
                )
            },
            format="multipart",
        )
        self.assertEqual(invalid_type.status_code, 400)

        oversized = client.patch(
            PROFILE_URL,
            {
                "image": SimpleUploadedFile(
                    "huge.png",
                    b"x" * (5 * 1024 * 1024 + 1),
                    content_type="image/png",
                )
            },
            format="multipart",
        )
        self.assertEqual(oversized.status_code, 400)

    def test_uploaded_images_receive_generated_safe_filenames(self):
        client, _ = self._auth_client(self.other.email)
        response = client.patch(
            PROFILE_URL,
            {
                "image": SimpleUploadedFile(
                    "../../evil.png",
                    make_image_bytes(),
                    content_type="image/png",
                )
            },
            format="multipart",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.other.profile.refresh_from_db()
        self.assertRegex(
            self.other.profile.image.name, r"^image/[0-9a-f]{32}\.png$"
        )
        self.assertNotIn("evil", self.other.profile.image.name)
        self.assertNotIn("..", self.other.profile.image.name)

    # ------------------------------------------------------------------
    # Posts: sanitization, validation, ownership
    # ------------------------------------------------------------------
    def test_post_create_and_update_sanitize_html_and_reject_invalid_input(self):
        client, _ = self._auth_client(self.author.email)
        payload = (
            '<p>Hello <strong>world</strong>'
            '<script>alert("xss")</script>'
            '<img src=x onerror="alert(1)">'
            '<a href="javascript:alert(1)" onclick="alert(1)">bad</a>'
            '<a href="https://example.com" title="ok">safe</a></p>'
        )
        response = client.post(
            POST_CREATE_URL,
            {
                "title": "Sanitized post",
                "description": payload,
                "category": self.category.id,
                "tags": "<b>tag</b>",
                "post_status": "Draft",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        created = api_models.Post.objects.get(id=response.data["post_id"])
        self.assertEqual(created.status, "Draft")
        self.assertNotIn("<script", created.description.lower())
        self.assertNotIn("onerror", created.description.lower())
        self.assertNotIn("javascript:", created.description.lower())
        self.assertNotIn("onclick", created.description.lower())
        self.assertNotIn("<img", created.description.lower())
        self.assertIn("<strong>world</strong>", created.description)
        self.assertIn('href="https://example.com"', created.description)
        self.assertIn('rel="noopener noreferrer nofollow"', created.description)
        self.assertEqual(created.tags, "<b>tag</b>")

        updated = client.patch(
            POST_DETAIL_DASHBOARD_URL.format(post_id=created.id),
            {
                "description": "<p>Updated</p><iframe src='https://evil.test'></iframe><svg onload=alert(1)></svg>",
                "post_status": "Active",
            },
            format="json",
        )
        self.assertEqual(updated.status_code, 200, updated.data)
        created.refresh_from_db()
        self.assertEqual(created.status, "Active")
        self.assertNotIn("<iframe", created.description.lower())
        self.assertNotIn("<svg", created.description.lower())
        self.assertNotIn("onload", created.description.lower())
        self.assertIn("<p>Updated</p>", created.description)

        for bad_payload in (
            {"description": "<p>Missing title</p>", "category": self.category.id},
            {"title": "   ", "description": "<p>Blank title</p>", "category": self.category.id},
            {"title": "Empty body", "description": "<script>alert(1)</script>", "category": self.category.id},
            {"title": "Bad category", "description": "<p>Body</p>", "category": 999999},
            {"title": "Bad status", "description": "<p>Body</p>", "category": self.category.id, "post_status": "Deleted"},
        ):
            bad_response = client.post(POST_CREATE_URL, bad_payload, format="json")
            self.assertEqual(bad_response.status_code, 400, bad_payload)

        bad_image = client.post(
            POST_CREATE_URL,
            {
                "title": "Bad image",
                "description": "<p>Body</p>",
                "category": self.category.id,
                "image": SimpleUploadedFile(
                    "evil.png", b"not an image", content_type="image/png"
                ),
            },
            format="multipart",
        )
        self.assertEqual(bad_image.status_code, 400)

        good_image = client.post(
            POST_CREATE_URL,
            {
                "title": "Good image",
                "description": "<p>Body</p>",
                "category": self.category.id,
                "image": upload_file(),
            },
            format="multipart",
        )
        self.assertEqual(good_image.status_code, 201, good_image.data)

    def test_post_ownership_isolated_between_authors(self):
        other_client, _ = self._auth_client(self.other.email)

        patch_other = other_client.patch(
            POST_DETAIL_DASHBOARD_URL.format(post_id=self.active_post.id),
            {"title": "Hijacked"},
            format="json",
        )
        self.assertEqual(patch_other.status_code, 404)

        delete_other = other_client.delete(
            POST_DETAIL_DASHBOARD_URL.format(post_id=self.active_post.id)
        )
        self.assertEqual(delete_other.status_code, 404)

        get_other = other_client.get(
            POST_DETAIL_DASHBOARD_URL.format(post_id=self.active_post.id)
        )
        self.assertEqual(get_other.status_code, 404)

        self.active_post.refresh_from_db()
        self.assertEqual(self.active_post.title, "Active post")

    def test_only_active_posts_are_public_and_interactable(self):
        public_list = APIClient().get(POST_LIST_URL)
        self.assertEqual(public_list.status_code, 200)
        public_ids = {item["id"] for item in public_list.data["results"]}
        self.assertIn(self.active_post.id, public_ids)
        self.assertNotIn(self.draft_post.id, public_ids)
        self.assertNotIn(self.disabled_post.id, public_ids)

        for post in (self.draft_post, self.disabled_post):
            detail = APIClient().get(POST_DETAIL_URL.format(slug=post.slug))
            self.assertEqual(detail.status_code, 404)

        other_client, _ = self._auth_client(self.other.email)
        for post in (self.draft_post, self.disabled_post):
            like = other_client.post(LIKE_URL, {"post_id": post.id}, format="json")
            comment = other_client.post(
                COMMENT_URL,
                {"post_id": post.id, "comment": "Hidden post comment"},
                format="json",
            )
            bookmark = other_client.post(
                BOOKMARK_URL, {"post_id": post.id}, format="json"
            )
            self.assertEqual(like.status_code, 404)
            self.assertEqual(comment.status_code, 404)
            self.assertEqual(bookmark.status_code, 404)

        self.assertEqual(api_models.Comment.objects.count(), 0)
        self.assertEqual(api_models.Bookmark.objects.count(), 0)

    # ------------------------------------------------------------------
    # Interactions, notifications, comments
    # ------------------------------------------------------------------
    def test_interactions_sanitize_comments_and_enforce_ownership(self):
        other_client, _ = self._auth_client(self.other.email)
        author_client, _ = self._auth_client(self.author.email)

        like = other_client.post(
            LIKE_URL, {"post_id": self.active_post.id}, format="json"
        )
        self.assertEqual(like.status_code, 201)
        unlike = other_client.post(
            LIKE_URL, {"post_id": self.active_post.id}, format="json"
        )
        self.assertEqual(unlike.status_code, 200)

        like_again = other_client.post(
            LIKE_URL, {"post_id": self.active_post.id}, format="json"
        )
        self.assertEqual(like_again.status_code, 201)

        comment = other_client.post(
            COMMENT_URL,
            {
                "post_id": self.active_post.id,
                "comment": '<b>Nice</b><script>alert(1)</script><img src=x onerror=alert(2)>',
            },
            format="json",
        )
        self.assertEqual(comment.status_code, 201, comment.data)
        db_comment = api_models.Comment.objects.get()
        self.assertEqual(db_comment.comment, "Nice")
        self.assertEqual(db_comment.email, self.other.email)

        bookmark = other_client.post(
            BOOKMARK_URL, {"post_id": self.active_post.id}, format="json"
        )
        self.assertEqual(bookmark.status_code, 201)

        detail = other_client.get(
            POST_DETAIL_URL.format(slug=self.active_post.slug)
        )
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(
            set(detail.data["comments"][0].keys()),
            {"id", "name", "comment", "reply", "date"},
        )
        self.assertNotIn("email", str(detail.data["comments"]))
        self.assertEqual(detail.data["views"], 1)

        notifications = author_client.get(DASHBOARD_NOTIFICATIONS_URL)
        self.assertEqual(notifications.status_code, 200)
        self.assertEqual(len(notifications.data["results"]), 4)
        notification = notifications.data["results"][0]
        self.assertEqual(
            set(notification.keys()), {"id", "type", "post", "seen", "date"}
        )
        self.assertNotIn("email", str(notifications.data))

        non_owner_mark = other_client.post(
            DASHBOARD_NOTIFY_SEEN_URL, {"noti_id": notification["id"]}, format="json"
        )
        self.assertEqual(non_owner_mark.status_code, 404)

        owner_mark = author_client.post(
            DASHBOARD_NOTIFY_SEEN_URL, {"noti_id": notification["id"]}, format="json"
        )
        self.assertEqual(owner_mark.status_code, 200)

        dashboard_comments = author_client.get(DASHBOARD_COMMENTS_URL)
        self.assertEqual(dashboard_comments.status_code, 200)
        dashboard_comment = dashboard_comments.data["results"][0]
        self.assertEqual(
            set(dashboard_comment.keys()),
            {"id", "post", "name", "comment", "reply", "date"},
        )
        self.assertNotIn("email", str(dashboard_comments.data))

        non_owner_reply = other_client.post(
            DASHBOARD_REPLY_URL,
            {"comment_id": db_comment.id, "reply": "Not allowed"},
            format="json",
        )
        self.assertEqual(non_owner_reply.status_code, 404)

        owner_reply = author_client.post(
            DASHBOARD_REPLY_URL,
            {
                "comment_id": db_comment.id,
                "reply": "<p>Thanks</p><script>alert(1)</script>",
            },
            format="json",
        )
        self.assertEqual(owner_reply.status_code, 201)
        db_comment.refresh_from_db()
        self.assertEqual(db_comment.reply, "Thanks")

        stats = author_client.get(DASHBOARD_STATS_URL)
        self.assertEqual(stats.status_code, 200)
        self.assertEqual(
            stats.data[0],
            {"views": 1, "posts": 3, "likes": 1, "bookmarks": 1},
        )

    # ------------------------------------------------------------------
    # Feedback and security headers
    # ------------------------------------------------------------------
    def test_feedback_sanitizes_and_validates(self):
        valid = APIClient().post(
            FEEDBACK_URL,
            {"email": "User@Example.com", "message": "<p>Hello</p><script>alert(1)</script>"},
            format="json",
        )
        self.assertEqual(valid.status_code, 201, valid.data)
        feedback = api_models.Feedback.objects.get()
        self.assertEqual(feedback.message, "Hello")
        self.assertEqual(feedback.email, "user@example.com")

        invalid_email = APIClient().post(
            FEEDBACK_URL, {"email": "not-an-email", "message": "Hi"}, format="json"
        )
        self.assertEqual(invalid_email.status_code, 400)

        too_long = APIClient().post(
            FEEDBACK_URL,
            {"email": "user@example.com", "message": "x" * 5001},
            format="json",
        )
        self.assertEqual(too_long.status_code, 400)

    def test_security_headers_present_on_api_responses(self):
        response = APIClient().get(POST_LIST_URL)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response["X-Frame-Options"], "DENY")
        self.assertEqual(response["Referrer-Policy"], "same-origin")

    def test_oversized_request_bodies_are_rejected_before_parsing(self):
        request = RequestFactory().post(
            POST_CREATE_URL, data=b"{}", content_type="application/json"
        )
        request.META["CONTENT_LENGTH"] = str(settings.MAX_REQUEST_BODY_SIZE + 1)
        middleware = RequestBodySizeLimitMiddleware(lambda req: None)
        response = middleware(request)
        self.assertEqual(response.status_code, 413)
        self.assertIn(b"Request body too large", response.content)

    def test_seed_command_requires_explicit_password_and_production_opt_in(self):
        with patch.dict(os.environ, {"SEED_BLOG_PASSWORD": ""}):
            with self.assertRaisesMessage(CommandError, "explicit demo password"):
                call_command("seed_blog")

        with override_settings(DEBUG=False):
            with self.assertRaisesMessage(CommandError, "Refusing to seed"):
                call_command("seed_blog", password=TEST_PASSWORD)
