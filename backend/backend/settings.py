from pathlib import Path
from datetime import timedelta
from urllib.parse import urlparse

from django.core.exceptions import ImproperlyConfigured
from environs import Env
import dj_database_url
import os 

BASE_DIR = Path(__file__).resolve().parent.parent
env = Env()
env.read_env()

SECRET_KEY = env("SECRET_KEY")
DEBUG = env.bool("DEBUG", default=False)
ALLOWED_HOSTS = env.list(
    "ALLOWED_HOSTS", default=["localhost", "127.0.0.1", "[::1]"]
)

# Render injects the service hostname; include it so deploys do not fail with
# DisallowedHost when ALLOWED_HOSTS is incomplete/misconfigured.
RENDER_EXTERNAL_HOSTNAME = env("RENDER_EXTERNAL_HOSTNAME", default="").strip()
if RENDER_EXTERNAL_HOSTNAME:
    ALLOWED_HOSTS.append(RENDER_EXTERNAL_HOSTNAME)

RENDER_EXTERNAL_URL = env("RENDER_EXTERNAL_URL", default="").strip()
if RENDER_EXTERNAL_URL:
    render_url_host = urlparse(RENDER_EXTERNAL_URL).hostname
    if render_url_host:
        ALLOWED_HOSTS.append(render_url_host)

# De-duplicate while preserving order.
ALLOWED_HOSTS = list(dict.fromkeys([host.strip() for host in ALLOWED_HOSTS if host and host.strip()]))

if not DEBUG and "*" in ALLOWED_HOSTS:
    raise ImproperlyConfigured("ALLOWED_HOSTS must not contain '*' when DEBUG is False.")
if not DEBUG and len(SECRET_KEY) < 32:
    raise ImproperlyConfigured("SECRET_KEY must be at least 32 characters when DEBUG is False.")

CSRF_TRUSTED_ORIGINS = env.list(
    "CSRF_TRUSTED_ORIGINS",
    default=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
)

CORS_ALLOWED_ORIGINS = env.list(
    "CORS_ALLOWED_ORIGINS",
    default=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
)
if "*" in CORS_ALLOWED_ORIGINS:
    raise ImproperlyConfigured(
        "CORS_ALLOWED_ORIGINS must list explicit origins when credentials are enabled."
    )

FRONTEND_URL = env(
    "FRONTEND_URL", default="http://localhost:5173" if DEBUG else ""
).rstrip("/")
if not DEBUG and not FRONTEND_URL:
    raise ImproperlyConfigured("FRONTEND_URL must be set when DEBUG is False.")

# Ensure the configured frontend is allowed for credentialed browser requests.
if FRONTEND_URL:
    if FRONTEND_URL not in CORS_ALLOWED_ORIGINS:
        CORS_ALLOWED_ORIGINS.append(FRONTEND_URL)
    if FRONTEND_URL not in CSRF_TRUSTED_ORIGINS:
        CSRF_TRUSTED_ORIGINS.append(FRONTEND_URL)

if RENDER_EXTERNAL_URL:
    render_origin = RENDER_EXTERNAL_URL.rstrip("/")
    if render_origin.startswith(("http://", "https://")):
        if render_origin not in CSRF_TRUSTED_ORIGINS:
            CSRF_TRUSTED_ORIGINS.append(render_origin)

if RENDER_EXTERNAL_HOSTNAME:
    render_origin = f"https://{RENDER_EXTERNAL_HOSTNAME}"
    if render_origin not in CSRF_TRUSTED_ORIGINS:
        CSRF_TRUSTED_ORIGINS.append(render_origin)

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
CORS_ALLOW_CREDENTIALS = True

# Fail-closed transport/cookie defaults for production; local env keeps these off.
SECURE_SSL_REDIRECT = env.bool("SECURE_SSL_REDIRECT", default=not DEBUG)
SESSION_COOKIE_SECURE = env.bool("SESSION_COOKIE_SECURE", default=not DEBUG)
CSRF_COOKIE_SECURE = env.bool("CSRF_COOKIE_SECURE", default=not DEBUG)
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SECURE_HSTS_SECONDS = env.int("SECURE_HSTS_SECONDS", default=31536000 if not DEBUG else 0)
SECURE_HSTS_INCLUDE_SUBDOMAINS = env.bool(
    "SECURE_HSTS_INCLUDE_SUBDOMAINS", default=not DEBUG
)
SECURE_HSTS_PRELOAD = env.bool("SECURE_HSTS_PRELOAD", default=False)
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

# Refresh token is kept in an HttpOnly cookie and never exposed to JS.
AUTH_REFRESH_COOKIE_NAME = "cc_refresh_token"
AUTH_REFRESH_COOKIE_PATH = "/api/v1/user/"
AUTH_REFRESH_COOKIE_SAMESITE = env(
    "REFRESH_COOKIE_SAMESITE", default="Lax" if DEBUG else "None"
)
if AUTH_REFRESH_COOKIE_SAMESITE not in {"Lax", "Strict", "None"}:
    raise ImproperlyConfigured(
        "REFRESH_COOKIE_SAMESITE must be one of Lax, Strict, or None."
    )
AUTH_REFRESH_COOKIE_SECURE = env.bool("REFRESH_COOKIE_SECURE", default=not DEBUG)
if AUTH_REFRESH_COOKIE_SAMESITE == "None" and not AUTH_REFRESH_COOKIE_SECURE:
    raise ImproperlyConfigured(
        "REFRESH_COOKIE_SECURE must be True when REFRESH_COOKIE_SAMESITE is None."
    )

# Application definition
INSTALLED_APPS = [
    "jazzmin",

    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",

    # Custom Apps
    # "api" must precede staticfiles so its runserver command (port 8010
    # override) wins over staticfiles' runserver during command discovery.
    "api",

    "django.contrib.staticfiles",
    "ai",

    # Third Party Apps
    "corsheaders",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "drf_yasg",
    "anymail",
    "django_ckeditor_5",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.gzip.GZipMiddleware",
    "api.middleware.RequestBodySizeLimitMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "backend.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [os.path.join(BASE_DIR, "templates")],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "backend.wsgi.application"

_DATABASE_URL = env("DATABASE_URL")
_DATABASE_AUTH_TOKEN = env.str("DATABASE_AUTH_TOKEN", default="")

if _DATABASE_URL.startswith(("libsql://", "libsql:")):
    _db_options = {}
    if _DATABASE_AUTH_TOKEN:
        _db_options["auth_token"] = _DATABASE_AUTH_TOKEN
    DATABASES = {
        "default": {
            "ENGINE": "libsql_turso",
            "NAME": _DATABASE_URL,
            "OPTIONS": _db_options,
            "CONN_MAX_AGE": 0,
            "CONN_HEALTH_CHECKS": False,
        }
    }
else:
    DATABASES = {
        "default": dj_database_url.parse(
            _DATABASE_URL,
            conn_max_age=env.int("DB_CONN_MAX_AGE", default=60),
            conn_health_checks=True,
        )
    }

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]


LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static",]
STATIC_ROOT = BASE_DIR / 'staticfiles'

USE_SUPABASE_STORAGE = env.bool("USE_SUPABASE_STORAGE", default=False)
SUPABASE_URL = env("SUPABASE_URL", default="").rstrip("/")
SUPABASE_SECRET_KEY = env("SUPABASE_SECRET_KEY", default="")
SUPABASE_STORAGE_BUCKET = env("SUPABASE_STORAGE_BUCKET", default="")

if USE_SUPABASE_STORAGE:
    missing = [
        name for name, value in {
            "SUPABASE_URL": SUPABASE_URL,
            "SUPABASE_SECRET_KEY": SUPABASE_SECRET_KEY,
            "SUPABASE_STORAGE_BUCKET": SUPABASE_STORAGE_BUCKET,
        }.items() if not value
    ]
    if missing:
        raise ImproperlyConfigured(
            "USE_SUPABASE_STORAGE=True but required settings are missing: " + ", ".join(missing)
        )
    STORAGES = {
        "default": {
            "BACKEND": "api.storage_backends.SupabaseStorage",
            "OPTIONS": {
                "url": SUPABASE_URL,
                "key": SUPABASE_SECRET_KEY,
                "bucket": SUPABASE_STORAGE_BUCKET,
            },
        },
        "staticfiles": {
            "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
        },
    }
    MEDIA_URL = f"{SUPABASE_URL}/storage/v1/object/public/{SUPABASE_STORAGE_BUCKET}/"
    MEDIA_ROOT = BASE_DIR / "media"  # kept for local migration/backup use; active storage is Supabase
else:
    STORAGES = {
        "default": {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
        },
        "staticfiles": {
            "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
        },
    }
    MEDIA_URL = env("MEDIA_URL", "/media/")
    if not MEDIA_URL.endswith("/"):
        MEDIA_URL = f"{MEDIA_URL}/"
    MEDIA_ROOT = BASE_DIR / "media"
    MEDIA_ROOT.mkdir(parents=True, exist_ok=True)

AUTH_USER_MODEL = "api.User"
# Public backend URL used for absolute media links in API responses
SITE_URL = env(
    "SITE_URL", default="http://127.0.0.1:8010" if DEBUG else ""
).rstrip("/")
if not SITE_URL:
    raise ImproperlyConfigured("SITE_URL must be set when DEBUG is False.")

AI_ENABLED = env.bool("AI_ENABLED", default=False)
AI_TITLE_ENABLED = env.bool("AI_TITLE_ENABLED", default=True)
AI_WRITING_ENABLED = env.bool("AI_WRITING_ENABLED", default=True)
AI_GLOBAL_DAILY_TEXT_LIMIT = env.int("AI_GLOBAL_DAILY_TEXT_LIMIT", default=0)
AI_TEXT_PROVIDER = env.str("AI_TEXT_PROVIDER", default="")
AI_TEXT_MODEL = env.str("AI_TEXT_MODEL", default="")
AI_TEXT_API_KEY = env.str("AI_TEXT_API_KEY", default="")
AI_TEXT_BASE_URL = env.str("AI_TEXT_BASE_URL", default="https://api.openai.com/v1")
AI_REQUEST_TIMEOUT = env.float("AI_REQUEST_TIMEOUT", default=30.0)
AI_MAX_RETRIES = env.int("AI_MAX_RETRIES", default=2)
AI_MAX_INPUT_LENGTH = env.int("AI_MAX_INPUT_LENGTH", default=8000)
AI_MAX_OUTPUT_TOKENS = env.int("AI_MAX_OUTPUT_TOKENS", default=512)
AI_TITLE_MAX_TOPIC_LENGTH = env.int("AI_TITLE_MAX_TOPIC_LENGTH", default=300)
AI_TITLE_MAX_EXISTING_TITLE_LENGTH = env.int(
    "AI_TITLE_MAX_EXISTING_TITLE_LENGTH", default=200
)
AI_TITLE_MAX_CONTENT_LENGTH = env.int("AI_TITLE_MAX_CONTENT_LENGTH", default=6000)
AI_TITLE_MAX_CATEGORY_LENGTH = env.int("AI_TITLE_MAX_CATEGORY_LENGTH", default=100)
AI_TITLE_MAX_KEYWORDS = env.int("AI_TITLE_MAX_KEYWORDS", default=15)
AI_TITLE_MAX_KEYWORDS_LENGTH = env.int("AI_TITLE_MAX_KEYWORDS_LENGTH", default=300)
AI_TITLE_MAX_AUDIENCE_LENGTH = env.int("AI_TITLE_MAX_AUDIENCE_LENGTH", default=200)
AI_TITLE_MAX_SUGGESTIONS = env.int("AI_TITLE_MAX_SUGGESTIONS", default=8)
AI_TITLE_MAX_LENGTH = env.int("AI_TITLE_MAX_LENGTH", default=120)
AI_TITLE_MAX_OUTPUT_TOKENS = env.int("AI_TITLE_MAX_OUTPUT_TOKENS", default=700)

AI_WRITING_MAX_INSTRUCTION_LENGTH = env.int("AI_WRITING_MAX_INSTRUCTION_LENGTH", default=2000)
AI_WRITING_MAX_SELECTED_TEXT_LENGTH = env.int("AI_WRITING_MAX_SELECTED_TEXT_LENGTH", default=4000)
AI_WRITING_MAX_CONTEXT_LENGTH = env.int("AI_WRITING_MAX_CONTEXT_LENGTH", default=4000)
AI_WRITING_MAX_OUTPUT_TOKENS = env.int("AI_WRITING_MAX_OUTPUT_TOKENS", default=900)
AI_DAILY_TEXT_LIMIT = env.int("AI_DAILY_TEXT_LIMIT", default=20)
AI_TEXT_INPUT_COST_PER_1K = env.str("AI_TEXT_INPUT_COST_PER_1K", default="")
AI_TEXT_OUTPUT_COST_PER_1K = env.str("AI_TEXT_OUTPUT_COST_PER_1K", default="")
AI_THROTTLE_RATE = env.str("AI_THROTTLE_RATE", default="60/min")
AI_TEXT_THROTTLE_RATE = env.str("AI_TEXT_THROTTLE_RATE", default="10/min")

DATA_UPLOAD_MAX_MEMORY_SIZE = env.int(
    "DATA_UPLOAD_MAX_MEMORY_SIZE", default=10 * 1024 * 1024
)
FILE_UPLOAD_MAX_MEMORY_SIZE = env.int(
    "FILE_UPLOAD_MAX_MEMORY_SIZE", default=5 * 1024 * 1024
)
DATA_UPLOAD_MAX_NUMBER_FIELDS = env.int("DATA_UPLOAD_MAX_NUMBER_FIELDS", default=200)
MAX_REQUEST_BODY_SIZE = env.int(
    "MAX_REQUEST_BODY_SIZE", default=6 * 1024 * 1024
)

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
    ),
    "DEFAULT_RENDERER_CLASSES": (
        "rest_framework.renderers.JSONRenderer",
    ),
    "DEFAULT_PARSER_CLASSES": (
        "rest_framework.parsers.JSONParser",
        "rest_framework.parsers.MultiPartParser",
        "rest_framework.parsers.FormParser",
    ),
    "DEFAULT_THROTTLE_CLASSES": (
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
        "rest_framework.throttling.ScopedRateThrottle",
    ),
    "DEFAULT_THROTTLE_RATES": {
        "anon": env("THROTTLE_ANON", default="120/min"),
        "user": env("THROTTLE_USER", default="300/min"),
        "login": env("THROTTLE_LOGIN", default="10/min"),
        "register": env("THROTTLE_REGISTER", default="5/min"),
        "token_refresh": env("THROTTLE_TOKEN_REFRESH", default="60/min"),
        "password_reset": env("THROTTLE_PASSWORD_RESET", default="5/min"),
        "password_change": env("THROTTLE_PASSWORD_CHANGE", default="10/min"),
        "feedback": env("THROTTLE_FEEDBACK", default="10/min"),
        "interactions": env("THROTTLE_INTERACTIONS", default="60/min"),
        "ai": AI_THROTTLE_RATE,
        "ai_text": AI_TEXT_THROTTLE_RATE,
    },
}

EMAIL_BACKEND = env(
    "EMAIL_BACKEND",
    default=(
        "django.core.mail.backends.console.EmailBackend"
        if DEBUG
        else "django.core.mail.backends.smtp.EmailBackend"
    ),
)
EMAIL_HOST = env("EMAIL_HOST", default="localhost")
EMAIL_PORT = env.int("EMAIL_PORT", default=587)
EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=True)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
EMAIL_TIMEOUT = env.int("EMAIL_TIMEOUT", default=10)
DEFAULT_FROM_EMAIL = env(
    "DEFAULT_FROM_EMAIL",
    default=EMAIL_HOST_USER or "no-reply@curiouschronicle.local",
)
FROM_EMAIL = env("FROM_EMAIL", default=DEFAULT_FROM_EMAIL)

ANYMAIL = {
    "MAILERSEND_API_TOKEN": env("MAILERSEND_API_TOKEN", default=""),
}

SIMPLE_JWT = {
    # Access token is short-lived in memory; refresh cookie restores it on reload.
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=15),
    # Re-login required after 2 hours of inactivity; active use/refresh extends session.
    'REFRESH_TOKEN_LIFETIME': timedelta(hours=2),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'UPDATE_LAST_LOGIN': False,
    'CHECK_REVOKE_TOKEN': True,

    'ALGORITHM': 'HS256',

    'VERIFYING_KEY': None,
    'AUDIENCE': None,
    'ISSUER': None,
    'JWK_URL': None,
    'LEEWAY': 0,

    'AUTH_HEADER_TYPES': ('Bearer',),
    'AUTH_HEADER_NAME': 'HTTP_AUTHORIZATION',
    'USER_ID_FIELD': 'id',
    'USER_ID_CLAIM': 'user_id',
    'USER_AUTHENTICATION_RULE': 'rest_framework_simplejwt.authentication.default_user_authentication_rule',

    'AUTH_TOKEN_CLASSES': ('rest_framework_simplejwt.tokens.AccessToken',),
    'TOKEN_TYPE_CLAIM': 'token_type',
    'TOKEN_USER_CLASS': 'rest_framework_simplejwt.models.TokenUser',

    'JTI_CLAIM': 'jti',

    'SLIDING_TOKEN_REFRESH_EXP_CLAIM': 'refresh_exp',
    'SLIDING_TOKEN_LIFETIME': timedelta(minutes=5),
    'SLIDING_TOKEN_REFRESH_LIFETIME': timedelta(days=1),
}


# Custom Admin Settings
JAZZMIN_SETTINGS = {
    "site_title": "Curious Chronicle Admin",
    "site_header": "Curious Chronicle Blog",
    "site_brand": "Curious Chronicle Blog",
    "site_logo": "logo.png",

    "welcome_sign": "Welcome to Curious Chronicle Blog Dashboard",
    "copyright": "Curious Chronicle Blog",

    "topmenu_links": [
        {"name": "Home", "url": "/", "icon": "fas fa-globe", "target": "_blank"},
        {"name": "Dashboard", "url": "admin:index", "icon": "fas fa-tachometer-alt"},
        {"name": "View Site", "url": "/", "icon": "fas fa-external-link-alt", "target": "_blank"},
    ],

    "show_sidebar": True,
    "navigation_expanded": True,

    "order_with_respect_to": [
        "api.User",
        "api.Profile",
        "api.Category",
        "api.Post",
        "api.Comment",
        "api.Bookmark",
        "api.Notification",
        "api.Feedback",
    ],

    "icons": {
        "admin.LogEntry": "fas fa-history",
        "auth": "fas fa-shield-alt",
        "auth.user": "fas fa-user-gear",
        "auth.group": "fas fa-users-gear",
        "api.User": "fas fa-users",
        "api.Profile": "fas fa-id-card-alt",
        "api.Post": "fas fa-newspaper",
        "api.Category": "fas fa-folder-tree",
        "api.Comment": "fas fa-comments",
        "api.Notification": "fas fa-bell",
        "api.Bookmark": "fas fa-bookmark",
        "api.Feedback": "fas fa-envelope-open-text",
    },

    "default_icon_parents": "fas fa-folder-open",
    "default_icon_children": "fas fa-file-lines",
    "related_modal_active": True,

    "custom_js": """
        document.addEventListener('DOMContentLoaded', function() {
            // Enhanced table row hover effect
            document.querySelectorAll('tbody tr').forEach(function(row) {
                row.style.transition = 'background-color 0.2s';
            });

            // Auto-dismiss alerts
            setTimeout(function() {
                document.querySelectorAll('.alert').forEach(function(alert) {
                    alert.style.transition = 'opacity 0.5s';
                    alert.style.opacity = '0';
                    setTimeout(function() { alert.remove(); }, 500);
                });
            }, 5000);
        });
    """,

    "show_ui_builder": False,

    "changeform_format": "vertical_tabs",
    "changeform_format_overrides": {
        "auth.user": "collapsible",
        "auth.group": "accordion",
        "api.Post": "horizontal_tabs",
        "api.Comment": "inline",
        "api.Category": "accordion",
    },

    "actions_sticky_top": True,
    "table_row_actions_on_top": True,
    "enable_themes": True,
    "theme": "minty",
    "dark_mode_theme": "cyborg",
    "use_google_fonts": True,
    "google_font": "Poppins",
}

# Jazzmin Tweaks - Enhanced UI
JAZZMIN_UI_TWEAKS = {
    "navbar_small_text": False,
    "footer_small_text": True,
    "body_small_text": False,
    "brand_small_text": False,
    "brand_colour": "navbar-teal",
    "accent": "accent-teal",
    "navbar": "navbar-dark navbar-expand elevation-2",
    "navbar_fixed": True,
    "layout_boxed": False,
    "footer_fixed": False,
    "sidebar_fixed": True,
    "sidebar": "sidebar-dark-teal elevation-3",
    "sidebar_nav_small_text": False,
    "sidebar_disable_expand": False,
    "sidebar_nav_child_indent": True,
    "sidebar_nav_compact_style": False,
    "sidebar_nav_legacy_style": False,
    "sidebar_nav_flat_style": True,
    "theme": "minty",
    "default_theme_mode": "system",
    "button_classes": {
        "primary": "btn-teal",
        "secondary": "btn-outline-teal",
        "info": "btn-info",
        "warning": "btn-warning",
        "danger": "btn-danger",
        "success": "btn-success"
    }
}

# Custom Admin CSS
JAZZMIN_CUSTOM_CSS = """
/* Modern Card Styling */
.card {
    border: none;
    border-radius: 12px;
    box-shadow: 0 2px 8px rgba(0,0,0,0.08);
    transition: transform 0.2s, box-shadow 0.2s;
}

.card:hover {
    transform: translateY(-2px);
    box-shadow: 0 4px 16px rgba(0,0,0,0.12);
}

.card-header {
    border-radius: 12px 12px 0 0 !important;
    font-weight: 600;
    padding: 12px 20px;
}

/* Sidebar Enhancement */
.main-sidebar {
    box-shadow: 2px 0 10px rgba(0,0,0,0.1);
}

.sidebar {
    transition: all 0.3s;
}

.nav-sidebar .nav-item > .nav-link {
    border-radius: 8px;
    margin: 4px 8px;
    transition: all 0.2s;
    padding: 10px 12px;
}

.nav-sidebar .nav-item > .nav-link:hover {
    background: rgba(255,255,255,0.15);
    transform: translateX(4px);
}

.nav-sidebar .nav-item > .nav-link.active {
    background: rgba(255,255,255,0.2);
    border-left: 3px solid #fff;
}

/* Table Improvements */
.table {
    border-radius: 8px;
    overflow: hidden;
}

.table thead th {
    border-bottom: 2px solid #20c997;
    font-weight: 600;
    text-transform: uppercase;
    font-size: 0.8rem;
    letter-spacing: 0.5px;
    background: #f8f9fa;
}

.table-hover tbody tr:hover {
    background-color: rgba(32, 201, 151, 0.08);
}

/* Button Enhancements */
.btn {
    border-radius: 8px;
    font-weight: 500;
    padding: 0.5rem 1.2rem;
    transition: all 0.2s;
    border: none;
}

.btn:hover {
    transform: translateY(-2px);
    box-shadow: 0 4px 12px rgba(0,0,0,0.15);
}

.btn-primary {
    background: linear-gradient(135deg, #20c997 0%, #199d76 100%);
}

.btn-primary:hover {
    background: linear-gradient(135deg, #199d76 0%, #167a5c 100%);
}

/* Form Improvements */
.form-control, .select2-container--default .select2-selection {
    border-radius: 8px;
    border: 1px solid #e0e0e0;
    transition: border-color 0.2s, box-shadow 0.2s;
    padding: 0.5rem 0.75rem;
}

.form-control:focus, .select2-container--default.select2-container--focus .select2-selection {
    border-color: #20c997;
    box-shadow: 0 0 0 3px rgba(32,201,151,0.15);
}

/* Navbar Enhancement */
.main-header {
    box-shadow: 0 2px 10px rgba(0,0,0,0.08);
}

.navbar {
    transition: all 0.3s;
}

/* Welcome Card Styling */
.welcome-card {
    background: linear-gradient(135deg, #20c997 0%, #20a8d8 100%);
    color: white;
    border-radius: 12px;
    padding: 20px;
    box-shadow: 0 4px 15px rgba(32, 201, 151, 0.3);
}

/* Action Buttons */
.action-buttons .btn {
    padding: 0.25rem 0.5rem;
    font-size: 0.875rem;
    margin: 0 2px;
}

/* Smooth Transitions */
a, button, input, select, .nav-link {
    transition: all 0.2s ease;
}

/* Filter Select Styling */
select.form-control {
    border-radius: 6px;
}

/* Search Input Enhancement */
.input-group input.form-control {
    border-radius: 8px 0 0 8px;
}

.input-group button {
    border-radius: 0 8px 8px 0;
}

/* Pagination Styling */
.pagination {
    margin: 0;
}

.page-item .page-link {
    border-radius: 6px;
    margin: 0 2px;
    color: #20c997;
}

.page-item.active .page-link {
    background: linear-gradient(135deg, #20c997 0%, #199d76 100%);
    border-color: #20c997;
}

/* Badge Styling */
.badge {
    padding: 5px 10px;
    border-radius: 6px;
    font-weight: 500;
}

/* Modal Enhancements */
.modal-content {
    border-radius: 12px;
    border: none;
    box-shadow: 0 10px 40px rgba(0,0,0,0.2);
}

/* Dropdown Menu */
.dropdown-menu {
    border-radius: 8px;
    border: none;
    box-shadow: 0 4px 12px rgba(0,0,0,0.1);
}

/* Toast Notifications */
.toast {
    border-radius: 8px;
}

/* Empty State */
.empty-form-placeholder {
    padding: 40px;
    text-align: center;
    color: #6c757d;
}

/* Fieldset Styling */
fieldset {
    border: 1px solid #e0e0e0;
    border-radius: 8px;
    padding: 15px;
    margin-bottom: 15px;
}

legend {
    font-size: 0.9rem;
    font-weight: 600;
    color: #20c997;
    padding: 0 10px;
}

/* Dark Mode Enhancements */
[data-theme="dark"] .card {
    background: #2d2d2d;
    color: #e0e0e0;
}

[data-theme="dark"] .table {
    color: #e0e0e0;
}

[data-theme="dark"] .form-control {
    background: #1f1f1f;
    border-color: #404040;
    color: #e0e0e0;
}

[data-theme="dark"] .table thead th {
    background: #252525;
    border-bottom-color: #20c997;
}

[data-theme="dark"] .nav-sidebar .nav-item > .nav-link:hover {
    background: rgba(255,255,255,0.1);
}

[data-theme="dark"] .form-control:focus {
    border-color: #20c997;
    background: #1f1f1f;
}

/* Custom Scrollbar */
::-webkit-scrollbar {
    width: 8px;
    height: 8px;
}

::-webkit-scrollbar-track {
    background: #f1f1f1;
}

::-webkit-scrollbar-thumb {
    background: #20c997;
    border-radius: 4px;
}

::-webkit-scrollbar-thumb:hover {
    background: #199d76;
}

/* Loading Spinner */
.spinner-border {
    color: #20c997;
}

/* Selection Color */
::selection {
    background: rgba(32, 201, 151, 0.3);
}
"""


CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "curiouschronicle-default",
        "TIMEOUT": 60,
    }
}
PUBLIC_API_CACHE_TTL = env.int("PUBLIC_API_CACHE_TTL", default=60)
